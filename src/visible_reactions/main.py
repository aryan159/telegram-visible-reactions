from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties

from .db import Database
from .handlers.callbacks import build_callback_router
from .handlers.channel import build_channel_router
from .handlers.commands import build_command_router
from .runtime import Runtime
from .settings import get_settings


async def run() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if settings.database_url.startswith("sqlite"):
        Path("data").mkdir(parents=True, exist_ok=True)

    db = Database(settings.database_url)
    runtime = Runtime(db=db, settings=settings)
    bot = Bot(token=settings.bot_token.get_secret_value(), default=DefaultBotProperties())
    dispatcher = Dispatcher()

    dispatcher.include_router(build_command_router(runtime))
    dispatcher.include_router(build_channel_router(runtime))
    dispatcher.include_router(build_callback_router(runtime))

    try:
        await dispatcher.start_polling(
            bot,
            allowed_updates=dispatcher.resolve_used_update_types(),
        )
    finally:
        await bot.session.close()
        await db.dispose()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
