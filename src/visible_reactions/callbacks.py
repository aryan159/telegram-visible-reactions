from aiogram.filters.callback_data import CallbackData


class ReactionCallback(CallbackData, prefix="r"):
    post_id: int
    reaction_index: int


class WhoReactedCallback(CallbackData, prefix="w"):
    post_id: int
