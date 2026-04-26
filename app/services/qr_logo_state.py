"""In-memory temporary state for QR logo interactive flow."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from time import monotonic


@dataclass(slots=True)
class PendingLogoRequest:
    """Temporary state for a single user's in-progress QR request."""

    text: str
    waiting_logo: bool
    created_at: float


class LogoFlowStateStore:
    """Thread-safe in-memory store for user_id -> pending QR text state."""

    def __init__(self) -> None:
        self._items: dict[int, PendingLogoRequest] = {}
        self._lock = asyncio.Lock()

    async def set_text(self, user_id: int, text: str) -> None:
        async with self._lock:
            self._items[user_id] = PendingLogoRequest(
                text=text,
                waiting_logo=False,
                created_at=monotonic(),
            )

    async def mark_waiting_logo(self, user_id: int) -> PendingLogoRequest | None:
        async with self._lock:
            item = self._items.get(user_id)
            if item is None:
                return None
            item.waiting_logo = True
            return item

    async def get(self, user_id: int) -> PendingLogoRequest | None:
        async with self._lock:
            return self._items.get(user_id)

    async def clear(self, user_id: int) -> None:
        async with self._lock:
            self._items.pop(user_id, None)


logo_flow_state_store = LogoFlowStateStore()
