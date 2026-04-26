"""Admin-only handler for broadcasting messages to started users."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from app.config import load_settings
from app.database.crud import list_user_telegram_ids_after
from app.database.db import session_scope


router = Router(name="admin_notify")
settings = load_settings()
logger = logging.getLogger(__name__)

_DB_BATCH_SIZE = 500
_SEND_CHUNK_SIZE = 20
_CHUNK_PAUSE_SECONDS = 1.2


def _is_admin(telegram_id: int) -> bool:
    return telegram_id in settings.admin_telegram_ids


@router.message(Command("broadcast"))
async def admin_broadcast_handler(message: Message, command: CommandObject) -> None:
    """Broadcast admin message to all users who have started the bot."""

    if message.from_user is None:
        return

    if not settings.admin_telegram_ids:
        await message.answer("Admin ro‘yxati bo‘sh. .env faylda ADMIN_TELEGRAM_IDS ni sozlang.")
        return

    if not _is_admin(message.from_user.id):
        await message.answer("Sizda bu buyruq uchun ruxsat yo‘q.")
        return

    args = (command.args or "").strip()
    if not args:
        await message.answer("Foydalanish: /broadcast <xabar>")
        return

    await message.answer("Broadcast boshlandi. Jarayon yakunlangach hisobot yuboraman.")
    asyncio.create_task(_run_broadcast(message, args))


async def _run_broadcast(message: Message, text: str) -> None:
    """Send broadcast in throttled batches to avoid overloading the server."""

    last_user_pk = 0
    sent_count = 0
    failed_count = 0
    blocked_count = 0

    async def _send_one(target_user_id: int) -> None:
        nonlocal sent_count, failed_count, blocked_count

        try:
            await message.bot.send_message(chat_id=target_user_id, text=text)
            sent_count += 1
        except TelegramForbiddenError:
            blocked_count += 1
        except TelegramBadRequest as error:
            logger.warning("Broadcast send failed for user_id=%s: %s", target_user_id, error)
            failed_count += 1
        except Exception:
            logger.exception("Unexpected broadcast send failure for user_id=%s", target_user_id)
            failed_count += 1

    while True:
        async with session_scope() as session:
            page = await list_user_telegram_ids_after(
                session=session,
                after_user_pk=last_user_pk,
                limit=_DB_BATCH_SIZE,
            )

        if not page:
            break

        for index in range(0, len(page), _SEND_CHUNK_SIZE):
            chunk = page[index : index + _SEND_CHUNK_SIZE]
            await asyncio.gather(*(_send_one(telegram_id) for _, telegram_id in chunk))
            await asyncio.sleep(_CHUNK_PAUSE_SECONDS)

        last_user_pk = page[-1][0]

    await message.answer(
        "Broadcast tugadi. "
        f"Yuborildi: {sent_count}, bloklangan: {blocked_count}, xato: {failed_count}."
    )
