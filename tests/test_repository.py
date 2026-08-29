from aiogram.types import User
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from visible_reactions.models import Base, Channel
from visible_reactions.repository import ensure_post, reaction_snapshot, toggle_reaction


async def test_reaction_toggle_and_switch() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async with sessions() as session:
        channel = Channel(
            telegram_chat_id=-1001,
            title="Test",
            reactions=["❤️", "😂"],
            display_mode="names",
        )
        session.add(channel)
        await session.flush()
        post = await ensure_post(
            session,
            channel_id=channel.id,
            telegram_message_id=10,
            media_group_id=None,
            reactions=["❤️", "😂"],
        )
        user = User(id=123, is_bot=False, first_name="Alice")

        assert await toggle_reaction(session, post_id=post.id, user=user, emoji="❤️") == "added"
        assert (await reaction_snapshot(session, post.id)).count("❤️") == 1

        assert await toggle_reaction(session, post_id=post.id, user=user, emoji="😂") == "changed"
        snapshot = await reaction_snapshot(session, post.id)
        assert snapshot.count("❤️") == 0
        assert snapshot.count("😂") == 1

        assert await toggle_reaction(session, post_id=post.id, user=user, emoji="😂") == "removed"
        assert (await reaction_snapshot(session, post.id)).count("😂") == 0

    await engine.dispose()
