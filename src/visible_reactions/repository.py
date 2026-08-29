from __future__ import annotations

from dataclasses import dataclass

from aiogram.types import Chat, User
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from .models import Channel, DiscussionForward, Post, Reaction, TelegramUser


@dataclass(frozen=True)
class Reactor:
    telegram_user_id: int
    first_name: str
    last_name: str | None
    username: str | None

    @property
    def display_name(self) -> str:
        full = " ".join(part for part in (self.first_name, self.last_name) if part).strip()
        return full or self.username or str(self.telegram_user_id)


@dataclass(frozen=True)
class ReactionSnapshot:
    by_emoji: dict[str, list[Reactor]]

    def count(self, emoji: str) -> int:
        return len(self.by_emoji.get(emoji, []))


async def upsert_channel(
    session: AsyncSession,
    *,
    chat: Chat,
    reactions: list[str],
    display_mode: str,
    linked_chat_id: int | None,
) -> Channel:
    result = await session.execute(select(Channel).where(Channel.telegram_chat_id == chat.id))
    channel = result.scalar_one_or_none()
    if channel is None:
        channel = Channel(
            telegram_chat_id=chat.id,
            title=chat.title,
            username=chat.username,
            linked_chat_id=linked_chat_id,
            reactions=reactions,
            display_mode=display_mode,
        )
        session.add(channel)
    else:
        channel.title = chat.title
        channel.username = chat.username
        channel.linked_chat_id = linked_chat_id
        if not channel.reactions:
            channel.reactions = reactions
        if not channel.display_mode:
            channel.display_mode = display_mode
    await session.flush()
    return channel


async def get_channel_by_telegram_id(session: AsyncSession, telegram_chat_id: int) -> Channel | None:
    result = await session.execute(select(Channel).where(Channel.telegram_chat_id == telegram_chat_id))
    return result.scalar_one_or_none()


async def ensure_post(
    session: AsyncSession,
    *,
    channel_id: int,
    telegram_message_id: int,
    media_group_id: str | None,
    reactions: list[str],
) -> Post:
    result = await session.execute(
        select(Post).where(
            Post.channel_id == channel_id,
            Post.telegram_message_id == telegram_message_id,
        )
    )
    post = result.scalar_one_or_none()
    if post is None:
        post = Post(
            channel_id=channel_id,
            telegram_message_id=telegram_message_id,
            media_group_id=media_group_id,
            reaction_options=reactions,
        )
        session.add(post)
        await session.flush()
    return post


async def get_post(session: AsyncSession, post_id: int) -> Post | None:
    result = await session.execute(
        select(Post).options(joinedload(Post.channel)).where(Post.id == post_id)
    )
    return result.scalar_one_or_none()


async def get_post_by_channel_message(
    session: AsyncSession, *, telegram_chat_id: int, telegram_message_id: int
) -> Post | None:
    result = await session.execute(
        select(Post)
        .join(Channel)
        .options(joinedload(Post.channel))
        .where(
            Channel.telegram_chat_id == telegram_chat_id,
            Post.telegram_message_id == telegram_message_id,
        )
    )
    return result.scalar_one_or_none()


async def upsert_discussion_forward(
    session: AsyncSession,
    *,
    telegram_channel_chat_id: int,
    telegram_channel_message_id: int,
    discussion_chat_id: int,
    discussion_message_id: int,
    discussion_username: str | None,
) -> DiscussionForward:
    result = await session.execute(
        select(DiscussionForward).where(
            DiscussionForward.telegram_channel_chat_id == telegram_channel_chat_id,
            DiscussionForward.telegram_channel_message_id == telegram_channel_message_id,
        )
    )
    forward = result.scalar_one_or_none()
    if forward is None:
        forward = DiscussionForward(
            telegram_channel_chat_id=telegram_channel_chat_id,
            telegram_channel_message_id=telegram_channel_message_id,
            discussion_chat_id=discussion_chat_id,
            discussion_message_id=discussion_message_id,
            discussion_username=discussion_username,
        )
        session.add(forward)
    else:
        forward.discussion_chat_id = discussion_chat_id
        forward.discussion_message_id = discussion_message_id
        forward.discussion_username = discussion_username
    await session.flush()
    return forward


async def get_discussion_forward(
    session: AsyncSession, *, telegram_channel_chat_id: int, telegram_channel_message_id: int
) -> DiscussionForward | None:
    result = await session.execute(
        select(DiscussionForward).where(
            DiscussionForward.telegram_channel_chat_id == telegram_channel_chat_id,
            DiscussionForward.telegram_channel_message_id == telegram_channel_message_id,
        )
    )
    return result.scalar_one_or_none()


async def toggle_reaction(
    session: AsyncSession,
    *,
    post_id: int,
    user: User,
    emoji: str,
) -> str:
    db_user = await session.get(TelegramUser, user.id)
    if db_user is None:
        db_user = TelegramUser(
            telegram_user_id=user.id,
            first_name=user.first_name,
            last_name=user.last_name,
            username=user.username,
        )
        session.add(db_user)
        await session.flush()
    else:
        db_user.first_name = user.first_name
        db_user.last_name = user.last_name
        db_user.username = user.username

    result = await session.execute(
        select(Reaction).where(
            Reaction.post_id == post_id,
            Reaction.user_telegram_id == user.id,
        )
    )
    existing = result.scalar_one_or_none()

    if existing is None:
        session.add(Reaction(post_id=post_id, user_telegram_id=user.id, emoji=emoji))
        action = "added"
    elif existing.emoji == emoji:
        await session.delete(existing)
        action = "removed"
    else:
        existing.emoji = emoji
        action = "changed"

    await session.flush()
    return action


async def reaction_snapshot(session: AsyncSession, post_id: int) -> ReactionSnapshot:
    result = await session.execute(
        select(Reaction, TelegramUser)
        .join(TelegramUser, TelegramUser.telegram_user_id == Reaction.user_telegram_id)
        .where(Reaction.post_id == post_id)
        .order_by(Reaction.created_at.asc())
    )
    by_emoji: dict[str, list[Reactor]] = {}
    for reaction, user in result.all():
        by_emoji.setdefault(reaction.emoji, []).append(
            Reactor(
                telegram_user_id=user.telegram_user_id,
                first_name=user.first_name,
                last_name=user.last_name,
                username=user.username,
            )
        )
    return ReactionSnapshot(by_emoji=by_emoji)


async def clear_post_reactions(session: AsyncSession, post_id: int) -> None:
    await session.execute(delete(Reaction).where(Reaction.post_id == post_id))


async def update_channel_reactions(
    session: AsyncSession, *, telegram_chat_id: int, reactions: list[str]
) -> Channel | None:
    channel = await get_channel_by_telegram_id(session, telegram_chat_id)
    if channel is None:
        return None
    channel.reactions = reactions
    await session.flush()
    return channel


async def update_channel_display_mode(
    session: AsyncSession, *, telegram_chat_id: int, display_mode: str
) -> Channel | None:
    channel = await get_channel_by_telegram_id(session, telegram_chat_id)
    if channel is None:
        return None
    channel.display_mode = display_mode
    await session.flush()
    return channel
