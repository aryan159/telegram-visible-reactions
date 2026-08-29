from __future__ import annotations

import logging

from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery

from ..callbacks import ReactionCallback, WhoReactedCallback
from ..keyboards import who_reacted_text
from ..repository import get_post, reaction_snapshot, toggle_reaction
from ..render import refresh_post_keyboard
from ..runtime import Runtime

logger = logging.getLogger(__name__)


def build_callback_router(runtime: Runtime) -> Router:
    router = Router(name="callbacks")

    @router.callback_query(ReactionCallback.filter())
    async def on_reaction(
        callback: CallbackQuery,
        callback_data: ReactionCallback,
        bot: Bot,
    ) -> None:
        user = callback.from_user
        post_id = callback_data.post_id

        async with runtime.lock_for_post(post_id):
            async with runtime.db.session() as session:
                post = await get_post(session, post_id)
                if post is None:
                    await callback.answer("This post is no longer available.", show_alert=True)
                    return
                if callback_data.reaction_index >= len(post.reaction_options):
                    await callback.answer("That reaction is no longer enabled.", show_alert=True)
                    return
                emoji = post.reaction_options[callback_data.reaction_index]
                action = await toggle_reaction(session, post_id=post_id, user=user, emoji=emoji)
                await session.commit()

        labels = {
            "added": f"Reacted {emoji}",
            "removed": f"Removed {emoji}",
            "changed": f"Changed to {emoji}",
        }
        await callback.answer(labels[action])
        await refresh_post_keyboard(bot, runtime, post_id)

    @router.callback_query(WhoReactedCallback.filter())
    async def on_who_reacted(
        callback: CallbackQuery,
        callback_data: WhoReactedCallback,
    ) -> None:
        async with runtime.db.session() as session:
            post = await get_post(session, callback_data.post_id)
            if post is None:
                await callback.answer("This post is no longer available.", show_alert=True)
                return
            snapshot = await reaction_snapshot(session, post.id)
            text = who_reacted_text(post, snapshot)
        try:
            await callback.answer(text, show_alert=True, cache_time=0)
        except TelegramBadRequest:
            logger.exception("Failed to show reactor list")
            await callback.answer("Couldn't load reactions.", show_alert=True)

    return router
