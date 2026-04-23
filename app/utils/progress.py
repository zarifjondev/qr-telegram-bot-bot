"""Progress message helpers for long-running Telegram actions."""

from __future__ import annotations

from contextlib import asynccontextmanager

from aiogram.types import Message


@asynccontextmanager
async def processing_message(message: Message, text: str = "⏳ Tayyorlanayapti..."):
    """Show a temporary status message and delete it after work completes."""

    progress: Message | None = None
    try:
        progress = await message.answer(text)
        yield
    finally:
        if progress is None:
            return
        try:
            await progress.delete()
        except Exception:
            # Ignore deletion failures (message already removed or permissions).
            return
