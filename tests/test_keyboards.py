from visible_reactions.keyboards import build_keyboard, who_reacted_text
from visible_reactions.models import Channel, Post
from visible_reactions.repository import ReactionSnapshot, Reactor


def _reactor(user_id: int, first_name: str) -> Reactor:
    return Reactor(
        telegram_user_id=user_id,
        first_name=first_name,
        last_name=None,
        username=None,
    )


def test_names_mode_is_publicly_attributable() -> None:
    channel = Channel(
        id=1,
        telegram_chat_id=-1001,
        title="Test",
        reactions=["❤️", "😂"],
        display_mode="names",
    )
    post = Post(id=7, channel_id=1, telegram_message_id=10, reaction_options=["❤️", "😂"])
    snapshot = ReactionSnapshot(
        by_emoji={"❤️": [_reactor(1, "Alice"), _reactor(2, "Bob")], "😂": []}
    )

    keyboard = build_keyboard(
        post=post,
        channel=channel,
        snapshot=snapshot,
        discussion=None,
        max_visible_names=3,
    )

    assert keyboard.inline_keyboard[0][0].text == "❤️ Alice, Bob"
    assert keyboard.inline_keyboard[1][0].text == "😂 0"
    assert keyboard.inline_keyboard[-1][0].text == "👥 Who reacted"


def test_who_reacted_text() -> None:
    post = Post(id=7, channel_id=1, telegram_message_id=10, reaction_options=["❤️", "😂"])
    snapshot = ReactionSnapshot(
        by_emoji={"❤️": [_reactor(1, "Alice")], "😂": [_reactor(2, "Bob")]}
    )
    assert who_reacted_text(post, snapshot) == "❤️ Alice\n😂 Bob"


def test_names_mode_button_text_stays_within_telegram_limit() -> None:
    channel = Channel(
        id=1,
        telegram_chat_id=-1001,
        title="Test",
        reactions=["❤️"],
        display_mode="names",
    )
    post = Post(id=7, channel_id=1, telegram_message_id=10, reaction_options=["❤️"])
    snapshot = ReactionSnapshot(
        by_emoji={"❤️": [_reactor(i, "A" * 40) for i in range(1, 5)]}
    )

    keyboard = build_keyboard(
        post=post,
        channel=channel,
        snapshot=snapshot,
        discussion=None,
        max_visible_names=3,
    )

    assert len(keyboard.inline_keyboard[0][0].text) <= 64
