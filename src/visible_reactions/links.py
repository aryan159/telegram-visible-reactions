def discussion_message_url(
    *, discussion_chat_id: int, discussion_message_id: int, discussion_username: str | None
) -> str:
    if discussion_username:
        username = discussion_username.lstrip("@")
        return (
            f"https://t.me/{username}/{discussion_message_id}"
            f"?thread={discussion_message_id}"
        )

    raw = str(discussion_chat_id)
    if not raw.startswith("-100"):
        raise ValueError("Private discussion group must be a supergroup with a -100... chat id")
    internal_id = raw[4:]
    return f"https://t.me/c/{internal_id}/{discussion_message_id}?thread={discussion_message_id}"
