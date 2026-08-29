from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: SecretStr
    database_url: str = "sqlite+aiosqlite:///./data/visible_reactions.db"
    default_reactions: str = "❤️,😂,🔥,🥹"
    display_mode: Literal["counts", "names"] = "names"
    max_visible_names: int = Field(default=3, ge=1, le=8)
    album_debounce_seconds: float = Field(default=1.0, ge=0.2, le=5.0)
    discussion_wait_seconds: float = Field(default=3.0, ge=0.5, le=10.0)
    log_level: str = "INFO"

    @property
    def reaction_list(self) -> list[str]:
        reactions = [part.strip() for part in self.default_reactions.split(",") if part.strip()]
        if not reactions:
            raise ValueError("DEFAULT_REACTIONS must contain at least one reaction")
        if len(reactions) > 8:
            raise ValueError("DEFAULT_REACTIONS supports at most 8 reactions")
        return reactions


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
