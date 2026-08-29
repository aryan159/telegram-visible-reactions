from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from .keyboards import build_keyboard
from .repository import get_discussion_forward, get_post, reaction_snapshot
from .runtime import Runtime

logger = logging.getLogger(__name__)


async def refresh_post_keyboard(bot: Bot, runtime: Runtime, post_id: int) -> None:
    async with runtime.lock_for_post(post_id):
        async with runtime.db.session() as session:
            post = await get_post(session, post_id)
            if post is None:
                return
            channel = post.channel
            snapshot = await reaction_snapshot(session, post.id)
            discussion = await get_discussion_forward(
                session,
                telegram_channel_chat_id=channel.telegram_chat_id,
                telegram_channel_message_id=post.telegram_message_id,
            )
            keyboard = build_keyboard(
                post=post,
                channel=channel,
                snapshot=snapshot,
                discussion=discussion,
                max_visible_names=runtime.settings.max_visible_names,
            )

        try:
            await bot.edit_message_reply_markup(
                chat_id=channel.telegram_chat_id,
                message_id=post.telegram_message_id,
                reply_markup=keyboard,
            )
        except TelegramBadRequest as exc:
            if "message is not modified" not in str(exc).lower():
                logger.warning(
                    "Could not refresh keyboard for %s/%s: %s",
                    channel.telegram_chat_id,
                    post.telegram_message_id,
                    exc,
                )
        except TelegramForbiddenError as exc:
            logger.warning(
                "Lost permission to edit channel %s: %s", channel.telegram_chat_id, exc
            )
