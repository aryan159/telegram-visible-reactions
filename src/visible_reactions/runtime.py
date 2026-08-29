from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from .db import Database
from .settings import Settings


@dataclass
class Runtime:
    db: Database
    settings: Settings
    post_locks: dict[int, asyncio.Lock] = field(default_factory=dict)

    def lock_for_post(self, post_id: int) -> asyncio.Lock:
        lock = self.post_locks.get(post_id)
        if lock is None:
            lock = asyncio.Lock()
            self.post_locks[post_id] = lock
        return lock
