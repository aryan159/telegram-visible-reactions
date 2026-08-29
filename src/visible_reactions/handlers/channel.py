from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field

from aiogram import Bot, Router
from aiogram.enums import ChatType
from aiogram.types import Message, MessageOriginChannel

from ..repository import (
    ensure_post,
    get_discussion_forward,
    get_post_by_channel_message,
    upsert_channel,
    upsert_discussion_forward,
)
from ..render import refresh_post_keyboard
from ..runtime import Runtime

logger = logging.getLogger(__name__)


@dataclass
class PendingAlbum:
    messages: dict[int, Message] = field(default_factory=dict)
    task: asyncio.Task[None] | None = None


class PostScheduler:
    def __init__(self, runtime: Runtime) -> None:
        self.runtime = runtime
        self._albums: dict[tuple[int, str], PendingAlbum] = {}
        self._standalone_tasks: set[asyncio.Task[None]] = set()

    def schedule(self, bot: Bot, message: Message) -> None:
        if message.media_group_id:
            key = (message.chat.id, message.media_group_id)
            pending = self._albums.setdefault(key, PendingAlbum())
            pending.messages[message.message_id] = message
            if pending.task is not None:
                pending.task.cancel()
            pending.task = asyncio.create_task(self._finish_album(bot, key))
            return

        task = asyncio.create_task(self._instrument_after_delay(bot, message))
        self._standalone_tasks.add(task)
        task.add_done_callback(self._standalone_tasks.discard)

    async def _finish_album(self, bot: Bot, key: tuple[int, str]) -> None:
        try:
            delay = max(
                self.runtime.settings.album_debounce_seconds,
                self.runtime.settings.discussion_wait_seconds,
            )
            await asyncio.sleep(delay)
            pending = self._albums.get(key)
            if pending is None or not pending.messages:
                return
            # Telegram renders an album as one block. Attaching to the last item places
            # the keyboard at the bottom of the block in current clients.
            message = pending.messages[max(pending.messages)]
            await self._instrument(bot, message)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Failed to instrument media group %s", key)
        finally:
            current = self._albums.get(key)
            if current is not None and current.task is asyncio.current_task():
                self._albums.pop(key, None)

    async def _instrument_after_delay(self, bot: Bot, message: Message) -> None:
        try:
            await asyncio.sleep(self.runtime.settings.discussion_wait_seconds)
            await self._instrument(bot, message)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception(
                "Failed to instrument channel post %s/%s", message.chat.id, message.message_id
            )

    async def _instrument(self, bot: Bot, message: Message) -> None:
        # Never overwrite another bot/admin's explicit keyboard.
        if message.reply_markup is not None:
            logger.info(
                "Skipping %s/%s because it already has inline markup",
                message.chat.id,
                message.message_id,
            )
            return

        chat_full = await bot.get_chat(message.chat.id)
        linked_chat_id = chat_full.linked_chat_id

        async with self.runtime.db.session() as session:
            channel = await upsert_channel(
                session,
                chat=message.chat,
                reactions=self.runtime.settings.reaction_list,
                display_mode=self.runtime.settings.display_mode,
                linked_chat_id=linked_chat_id,
            )
            existing = await get_post_by_channel_message(
                session,
                telegram_chat_id=message.chat.id,
                telegram_message_id=message.message_id,
            )
            post = existing or await ensure_post(
                session,
                channel_id=channel.id,
                telegram_message_id=message.message_id,
                media_group_id=message.media_group_id,
                reactions=list(channel.reactions),
            )
            discussion = await get_discussion_forward(
                session,
                telegram_channel_chat_id=message.chat.id,
                telegram_channel_message_id=message.message_id,
            )

            # Adding an inline keyboard hides Telegram's native Comments button.
            # Keep a DB record of the post, but do not touch Telegram until we know
            # the exact discussion URL needed to restore comments. If the forwarded
            # discussion message arrives later, its handler will refresh this post.
            if linked_chat_id is not None and discussion is None:
                logger.warning(
                    "Waiting on %s/%s: linked discussion exists but its forwarded message "
                    "was not observed. Add this bot as an admin in the discussion group.",
                    message.chat.id,
                    message.message_id,
                )
                await session.commit()
                return

            await session.commit()

        await refresh_post_keyboard(bot, self.runtime, post.id)


def build_channel_router(runtime: Runtime) -> Router:
    router = Router(name="channel-posts")
    scheduler = PostScheduler(runtime)

    @router.channel_post()
    async def on_channel_post(message: Message, bot: Bot) -> None:
        scheduler.schedule(bot, message)

    @router.edited_channel_post()
    async def on_edited_channel_post(message: Message, bot: Bot) -> None:
        # Bot API also emits edited_channel_post when reply_markup changes. If markup
        # exists, this is either our own refresh or an intentional external keyboard.
        if message.reply_markup is not None:
            return
        async with runtime.db.session() as session:
            post = await get_post_by_channel_message(
                session,
                telegram_chat_id=message.chat.id,
                telegram_message_id=message.message_id,
            )
        if post is not None:
            await refresh_post_keyboard(bot, runtime, post.id)
        else:
            scheduler.schedule(bot, message)

    @router.message()
    async def on_group_message(message: Message, bot: Bot) -> None:
        if message.chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
            return
        if not message.is_automatic_forward:
            return
        origin = message.forward_origin
        if not isinstance(origin, MessageOriginChannel):
            return

        async with runtime.db.session() as session:
            await upsert_discussion_forward(
                session,
                telegram_channel_chat_id=origin.chat.id,
                telegram_channel_message_id=origin.message_id,
                discussion_chat_id=message.chat.id,
                discussion_message_id=message.message_id,
                discussion_username=message.chat.username,
            )
            post = await get_post_by_channel_message(
                session,
                telegram_chat_id=origin.chat.id,
                telegram_message_id=origin.message_id,
            )
            await session.commit()

        if post is not None:
            await refresh_post_keyboard(bot, runtime, post.id)

    return router
