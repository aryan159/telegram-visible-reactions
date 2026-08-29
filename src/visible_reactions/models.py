from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Channel(Base):
    __tablename__ = "channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_chat_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    linked_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reactions: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    display_mode: Mapped[str] = mapped_column(String(20), default="names", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    posts: Mapped[list[Post]] = relationship(back_populates="channel", cascade="all, delete-orphan")


class Post(Base):
    __tablename__ = "posts"
    __table_args__ = (
        UniqueConstraint("channel_id", "telegram_message_id", name="uq_posts_channel_message"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel_id: Mapped[int] = mapped_column(ForeignKey("channels.id", ondelete="CASCADE"), index=True)
    telegram_message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    media_group_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    reaction_options: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    channel: Mapped[Channel] = relationship(back_populates="posts")
    reaction_records: Mapped[list[Reaction]] = relationship(
        back_populates="post", cascade="all, delete-orphan"
    )


class TelegramUser(Base):
    __tablename__ = "telegram_users"

    telegram_user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    first_name: Mapped[str] = mapped_column(String(255), nullable=False)
    last_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    reactions: Mapped[list[Reaction]] = relationship(back_populates="user")


class Reaction(Base):
    __tablename__ = "reactions"
    __table_args__ = (
        UniqueConstraint("post_id", "user_telegram_id", name="uq_reactions_one_per_user_post"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True)
    user_telegram_id: Mapped[int] = mapped_column(
        ForeignKey("telegram_users.telegram_user_id", ondelete="CASCADE"), index=True
    )
    emoji: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    post: Mapped[Post] = relationship(back_populates="reaction_records")
    user: Mapped[TelegramUser] = relationship(back_populates="reactions")


class DiscussionForward(Base):
    __tablename__ = "discussion_forwards"
    __table_args__ = (
        UniqueConstraint(
            "telegram_channel_chat_id",
            "telegram_channel_message_id",
            name="uq_discussion_forward_origin",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_channel_chat_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    telegram_channel_message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    discussion_chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    discussion_message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    discussion_username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
