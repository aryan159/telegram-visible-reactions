from visible_reactions.links import discussion_message_url


def test_public_discussion_url() -> None:
    assert discussion_message_url(
        discussion_chat_id=-1001234567890,
        discussion_message_id=42,
        discussion_username="my_group",
    ) == "https://t.me/my_group/42?thread=42"


def test_private_discussion_url() -> None:
    assert discussion_message_url(
        discussion_chat_id=-1001234567890,
        discussion_message_id=42,
        discussion_username=None,
    ) == "https://t.me/c/1234567890/42?thread=42"
