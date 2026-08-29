from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from .callbacks import ReactionCallback, WhoReactedCallback
from .links import discussion_message_url
from .models import Channel, DiscussionForward, Post
from .repository import ReactionSnapshot, Reactor


MAX_BUTTON_TEXT_CHARS = 64


def _fit_button_text(text: str) -> str:
    if len(text) <= MAX_BUTTON_TEXT_CHARS:
        return text
    return text[: MAX_BUTTON_TEXT_CHARS - 1].rstrip() + "…"


def _compact_name(reactor: Reactor, max_chars: int = 18) -> str:
    name = reactor.display_name.replace("\n", " ").strip()
    if len(name) <= max_chars:
        return name
    return name[: max_chars - 1].rstrip() + "…"


def _names_label(emoji: str, reactors: list[Reactor], max_visible_names: int) -> str:
    if not reactors:
        return f"{emoji} 0"
    visible = [_compact_name(r) for r in reactors[:max_visible_names]]
    remaining = len(reactors) - len(visible)
    suffix = f" +{remaining}" if remaining else ""
    return _fit_button_text(f"{emoji} {', '.join(visible)}{suffix}")


def build_keyboard(
    *,
    post: Post,
    channel: Channel,
    snapshot: ReactionSnapshot,
    discussion: DiscussionForward | None,
    max_visible_names: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if channel.display_mode == "names":
        for index, emoji in enumerate(post.reaction_options):
            rows.append(
                [
                    InlineKeyboardButton(
                        text=_names_label(
                            emoji, snapshot.by_emoji.get(emoji, []), max_visible_names
                        ),
                        callback_data=ReactionCallback(
                            post_id=post.id, reaction_index=index
                        ).pack(),
                    )
                ]
            )
    else:
        reaction_buttons = [
            InlineKeyboardButton(
                text=_fit_button_text(f"{emoji} {snapshot.count(emoji)}"),
                callback_data=ReactionCallback(post_id=post.id, reaction_index=index).pack(),
            )
            for index, emoji in enumerate(post.reaction_options)
        ]
        for start in range(0, len(reaction_buttons), 4):
            rows.append(reaction_buttons[start : start + 4])

    utility_row = [
        InlineKeyboardButton(
            text="👥 Who reacted",
            callback_data=WhoReactedCallback(post_id=post.id).pack(),
        )
    ]
    if discussion is not None:
        utility_row.append(
            InlineKeyboardButton(
                text="💬 Comments",
                url=discussion_message_url(
                    discussion_chat_id=discussion.discussion_chat_id,
                    discussion_message_id=discussion.discussion_message_id,
                    discussion_username=discussion.discussion_username,
                ),
            )
        )
    rows.append(utility_row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def who_reacted_text(post: Post, snapshot: ReactionSnapshot, max_chars: int = 190) -> str:
    sections: list[str] = []
    for emoji in post.reaction_options:
        reactors = snapshot.by_emoji.get(emoji, [])
        if not reactors:
            continue
        names = ", ".join(_compact_name(r, max_chars=24) for r in reactors)
        sections.append(f"{emoji} {names}")

    text = "\n".join(sections) if sections else "No reactions yet."
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"
