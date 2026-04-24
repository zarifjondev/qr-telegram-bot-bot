"""Text and URL message handler for QR generation."""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.types import BufferedInputFile, Message

from app.config import load_settings
from app.database.crud import get_or_create_short_payload, get_or_create_user
from app.database.db import session_scope
from app.services.qr_generation_service import get_or_build_png_bytes, get_or_create_qrcode_record
from app.services.short_link_service import build_short_link
from app.utils.keyboards import (
    START_MENU_HELP,
    START_MENU_MY_QR,
    START_MENU_QR_CREATE,
    build_export_keyboard,
    build_start_menu,
)
from app.utils.progress import processing_message


router = Router(name="qr_generate")
settings = load_settings()
logger = logging.getLogger(__name__)


def _is_valid_input(content: str) -> bool:
    """Reject control-heavy payloads that are likely malformed input."""

    if not content:
        return False
    control_count = sum(1 for char in content if ord(char) < 32 and char not in {"\n", "\r", "\t"})
    return control_count == 0


@router.message(F.text)
async def qr_generate_handler(message: Message) -> None:
    """Generate a QR code from arbitrary text content."""

    if message.text is None:
        return

    content = message.text.strip()
    if not content or content.startswith("/"):
        return

    if content in {
        START_MENU_QR_CREATE,
        START_MENU_MY_QR,
        START_MENU_HELP,
    }:
        return

    if len(content) > settings.max_qr_content_length:
        await message.answer(
            f"Matn juda uzun. Maksimum {settings.max_qr_content_length} belgigacha ruxsat beriladi.",
            reply_markup=build_start_menu(),
        )
        return

    if not _is_valid_input(content):
        await message.answer("Noto‘g‘ri ma'lumot yuborildi. Iltimos oddiy matn yoki URL yuboring.")
        return

    if message.from_user is None:
        await message.answer("Foydalanuvchi aniqlanmadi.")
        return

    try:
        async with processing_message(message):
            qr_payload = content
            short_link: str | None = None

            async with session_scope() as session:
                user = await get_or_create_user(session, message.from_user)
                if len(content) >= settings.qr_short_content_threshold:
                    short_payload = await get_or_create_short_payload(session, content)
                    short_link = build_short_link(short_payload.short_id)
                    qr_payload = short_link

                qr_code, created = await get_or_create_qrcode_record(
                    session=session,
                    user=user,
                    telegram_id=message.from_user.id,
                    content=content,
                )

            png_bytes, cache_hit = await get_or_build_png_bytes(qr_payload)

            preview = BufferedInputFile(png_bytes, filename=f"qr_{qr_code.id}.png")
            source = "cache" if cache_hit else "generated"
            status = "mavjud" if not created else "yangi"
            caption = f"QR tayyor ({status}, {source}). ID: {qr_code.id}\nMatn: {content[:120]}"
            if short_link is not None:
                caption += f"\nShort link: {short_link}"
            await message.answer_photo(
                photo=preview,
                caption=caption,
                reply_markup=build_export_keyboard(qr_code.id),
            )
    except Exception:
        logger.exception("QR generation failed for telegram_id=%s", message.from_user.id)
        await message.answer("Xatolik yuz berdi. Iltimos, birozdan keyin yana urinib ko‘ring.")
        return