from __future__ import annotations

from aiogram import Bot, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from ..repository import (
    get_channel_by_telegram_id,
    update_channel_display_mode,
    update_channel_reactions,
    upsert_channel,
)
from ..runtime import Runtime

ADMIN_STATUSES = {ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR}


async def _caller_is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    member = await bot.get_chat_member(chat_id, user_id)
    return member.status in ADMIN_STATUSES


async def _ensure_known_channel(bot: Bot, runtime: Runtime, channel_ref: str):
    chat = await bot.get_chat(channel_ref)
    if chat.type != ChatType.CHANNEL:
        raise ValueError("That isn't a channel.")
    async with runtime.db.session() as session:
        channel = await get_channel_by_telegram_id(session, chat.id)
        if channel is None:
            channel = await upsert_channel(
                session,
                chat=chat,
                reactions=runtime.settings.reaction_list,
                display_mode=runtime.settings.display_mode,
                linked_chat_id=chat.linked_chat_id,
            )
            await session.commit()
        return channel, chat


def build_command_router(runtime: Runtime) -> Router:
    router = Router(name="commands")

    @router.message(Command("start"))
    async def start(message: Message) -> None:
        if message.chat.type != ChatType.PRIVATE:
            return
        await message.answer(
            "Visible Reactions adds identifiable one-tap reactions to channel posts.\n\n"
            "Setup:\n"
            "1. Add me as a channel admin with Edit Messages permission.\n"
            "2. If the channel has comments, add me as an admin in the linked discussion group too.\n"
            "3. Post normally. I attach reactions automatically.\n\n"
            "Commands:\n"
            "/status @channel\n"
            "/setreactions @channel ❤️ 😂 🔥 🥹\n"
            "/setmode @channel names|counts"
        )

    @router.message(Command("status"))
    async def status(message: Message, command: CommandObject, bot: Bot) -> None:
        if message.chat.type != ChatType.PRIVATE or message.from_user is None:
            return
        if not command.args:
            await message.answer("Usage: /status @channel")
            return
        channel_ref = command.args.strip().split()[0]
        try:
            channel, chat = await _ensure_known_channel(bot, runtime, channel_ref)
            if not await _caller_is_admin(bot, chat.id, message.from_user.id):
                await message.answer("You need to be an admin of that channel.")
                return
            me = await bot.get_me()
            bot_member = await bot.get_chat_member(chat.id, me.id)
            can_edit = bool(getattr(bot_member, "can_edit_messages", False))

            discussion_line = "No linked discussion group."
            if chat.linked_chat_id is not None:
                try:
                    discussion_member = await bot.get_chat_member(chat.linked_chat_id, me.id)
                    has_access = discussion_member.status in ADMIN_STATUSES
                except Exception:
                    has_access = False
                discussion_line = (
                    "Discussion group access: ✅" if has_access else "Discussion group access: ❌"
                )

            await message.answer(
                f"{chat.title or channel_ref}\n"
                f"Edit channel posts: {'✅' if can_edit else '❌'}\n"
                f"{discussion_line}\n"
                f"Reactions: {' '.join(channel.reactions)}\n"
                f"Display: {channel.display_mode}"
            )
        except Exception as exc:
            await message.answer(f"Couldn't check that channel: {exc}")

    @router.message(Command("setreactions"))
    async def set_reactions(message: Message, command: CommandObject, bot: Bot) -> None:
        if message.chat.type != ChatType.PRIVATE or message.from_user is None:
            return
        parts = command.args.split() if command.args else []
        if len(parts) < 2:
            await message.answer("Usage: /setreactions @channel ❤️ 😂 🔥")
            return
        channel_ref, reactions = parts[0], parts[1:]
        if len(reactions) > 8:
            await message.answer("Use at most 8 reactions.")
            return
        try:
            _, chat = await _ensure_known_channel(bot, runtime, channel_ref)
            if not await _caller_is_admin(bot, chat.id, message.from_user.id):
                await message.answer("You need to be an admin of that channel.")
                return
            async with runtime.db.session() as session:
                await update_channel_reactions(
                    session, telegram_chat_id=chat.id, reactions=reactions
                )
                await session.commit()
            await message.answer(f"Updated reactions for {chat.title}: {' '.join(reactions)}")
        except Exception as exc:
            await message.answer(f"Couldn't update that channel: {exc}")

    @router.message(Command("setmode"))
    async def set_mode(message: Message, command: CommandObject, bot: Bot) -> None:
        if message.chat.type != ChatType.PRIVATE or message.from_user is None:
            return
        parts = command.args.split() if command.args else []
        if len(parts) != 2 or parts[1] not in {"names", "counts"}:
            await message.answer("Usage: /setmode @channel names|counts")
            return
        channel_ref, mode = parts
        try:
            _, chat = await _ensure_known_channel(bot, runtime, channel_ref)
            if not await _caller_is_admin(bot, chat.id, message.from_user.id):
                await message.answer("You need to be an admin of that channel.")
                return
            async with runtime.db.session() as session:
                await update_channel_display_mode(
                    session, telegram_chat_id=chat.id, display_mode=mode
                )
                await session.commit()
            await message.answer(f"Display mode for {chat.title} is now {mode}.")
        except Exception as exc:
            await message.answer(f"Couldn't update that channel: {exc}")

    return router
