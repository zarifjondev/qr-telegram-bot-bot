"""Text and URL message handler for QR generation."""

from __future__ import annotations

import logging
from io import BytesIO

from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery, Message, User
from PIL import UnidentifiedImageError

from app.config import load_settings
from app.database.crud import get_or_create_short_payload, get_or_create_user
from app.database.db import session_scope
from app.services.qr_generation_service import get_or_build_png_bytes, get_or_create_qrcode_record
from app.services.qr_logo_state import logo_flow_state_store
from app.services.qr_service import build_logo_qr_png_bytes
from app.services.short_link_service import build_short_link
from app.utils.keyboards import (
    START_MENU_HELP,
    START_MENU_MY_QR,
    START_MENU_QR_CREATE,
    build_export_keyboard,
    build_logo_choice_keyboard,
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


async def _prepare_qr_payload(content: str) -> tuple[str, str | None]:
    """Convert very long payloads into short links for better QR readability."""

    if len(content) < settings.qr_short_content_threshold:
        return content, None

    async with session_scope() as session:
        short_payload = await get_or_create_short_payload(session, content)
    short_link = build_short_link(short_payload.short_id)
    return short_link, short_link


async def _persist_qrcode(
    telegram_user: User,
    content: str,
    logo_bytes: bytes | None = None,
) -> tuple[int, bool]:
    """Create or reuse QR record row for current user and content."""

    async with session_scope() as session:
        user = await get_or_create_user(session, telegram_user)
        qr_code, created = await get_or_create_qrcode_record(
            session=session,
            user=user,
            telegram_id=telegram_user.id,
            content=content,
            logo_bytes=logo_bytes,
        )
    return qr_code.id, created


@router.message(F.text & ~F.text.startswith("/"))
async def qr_generate_handler(message: Message) -> None:
    """Start interactive QR flow and ask whether logo should be embedded."""

    if message.text is None:
        return

    if message.from_user is not None:
        pending = await logo_flow_state_store.get(message.from_user.id)
        if pending is not None and pending.waiting_logo:
            await message.answer(
                "Siz logo yuborish bosqichidasiz. Iltimos, logo rasmini photo sifatida yuboring "
                "(PNG tavsiya qilinadi, 2MB gacha)."
            )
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
        await logo_flow_state_store.set_text(message.from_user.id, content)
        await message.answer(
            "QR kodingizga logo qo‘shishni xohlaysizmi?",
            reply_markup=build_logo_choice_keyboard(),
        )
    except Exception:
        logger.exception("QR generation failed for telegram_id=%s", message.from_user.id)
        await message.answer("Xatolik yuz berdi. Iltimos, birozdan keyin yana urinib ko‘ring.")
        return


@router.callback_query(F.data == "qr_logo:no")
async def qr_logo_no_callback(callback: CallbackQuery) -> None:
    """Generate standard QR immediately when user declines logo."""

    if callback.from_user is None:
        await callback.answer("Foydalanuvchi aniqlanmadi", show_alert=True)
        return
    if callback.message is None:
        await callback.answer("Xabar topilmadi", show_alert=True)
        return

    pending = await logo_flow_state_store.get(callback.from_user.id)
    if pending is None:
        await callback.answer("So‘rov muddati tugagan. Matnni qayta yuboring.", show_alert=True)
        return

    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)

    try:
        async with processing_message(callback.message):
            qr_payload, short_link = await _prepare_qr_payload(pending.text)
            qr_id, created = await _persist_qrcode(callback.from_user, pending.text, logo_bytes=None)
            png_bytes, cache_hit = await get_or_build_png_bytes(qr_payload)

            preview = BufferedInputFile(png_bytes, filename=f"qr_{qr_id}.png")
            source = "cache" if cache_hit else "generated"
            status = "mavjud" if not created else "yangi"
            caption = f"QR tayyor ({status}, {source}). ID: {qr_id}\nMatn: {pending.text[:120]}"
            if short_link is not None:
                caption += f"\nQisqa havola: {short_link}"
            await callback.message.answer_photo(
                photo=preview,
                caption=caption,
                reply_markup=build_export_keyboard(qr_id),
            )
            await logo_flow_state_store.clear(callback.from_user.id)
    except Exception:
        logger.exception("QR generation without logo failed for telegram_id=%s", callback.from_user.id)
        await logo_flow_state_store.clear(callback.from_user.id)
        await callback.message.answer("Xatolik yuz berdi. Iltimos, matnni qayta yuboring.")


@router.callback_query(F.data == "qr_logo:yes")
async def qr_logo_yes_callback(callback: CallbackQuery) -> None:
    """Ask user for logo image when logo option is enabled."""

    if callback.from_user is None:
        await callback.answer("Foydalanuvchi aniqlanmadi", show_alert=True)
        return
    if callback.message is None:
        await callback.answer("Xabar topilmadi", show_alert=True)
        return

    pending = await logo_flow_state_store.mark_waiting_logo(callback.from_user.id)
    if pending is None:
        await callback.answer("So‘rov muddati tugagan. Matnni qayta yuboring.", show_alert=True)
        return

    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "Logo rasmingizni yuboring (PNG tavsiya etiladi, kvadrat o‘lcham tavsiya etiladi, 2MB gacha)"
    )


@router.message(F.document)
async def qr_logo_document_reject(message: Message) -> None:
    """Reject documents while waiting for logo photo to keep UX explicit."""

    if message.from_user is None:
        return
    pending = await logo_flow_state_store.get(message.from_user.id)
    if pending is None or not pending.waiting_logo:
        return

    await message.answer("Logo uchun faqat rasm yuboring (Telegram photo).")


@router.message(F.photo)
async def qr_logo_photo_handler(message: Message) -> None:
    """Accept logo image, build QR with centered logo and clear temporary state."""

    if message.from_user is None:
        return

    pending = await logo_flow_state_store.get(message.from_user.id)
    if pending is None or not pending.waiting_logo:
        return

    logo_photo = message.photo[-1]
    if logo_photo.file_size is not None and logo_photo.file_size > 2 * 1024 * 1024:
        await message.answer("Rasm hajmi 2MB dan oshmasligi kerak. Yana kichikroq rasm yuboring.")
        return

    try:
        logo_buffer = BytesIO()
        await message.bot.download(logo_photo, destination=logo_buffer)
        logo_bytes = logo_buffer.getvalue()
        if not logo_bytes:
            await message.answer("Rasm yuklab bo‘lmadi. Qayta yuborib ko‘ring.")
            return

        async with processing_message(message):
            qr_payload, short_link = await _prepare_qr_payload(pending.text)
            qr_id, created = await _persist_qrcode(message.from_user, pending.text, logo_bytes=logo_bytes)
            png_bytes = build_logo_qr_png_bytes(qr_payload, logo_bytes)

            preview = BufferedInputFile(png_bytes, filename=f"qr_logo_{qr_id}.png")
            status = "mavjud" if not created else "yangi"
            caption = f"Logo bilan QR tayyor ({status}). ID: {qr_id}\nMatn: {pending.text[:120]}"
            if short_link is not None:
                caption += f"\nQisqa havola: {short_link}"
            await message.answer_photo(
                photo=preview,
                caption=caption,
                reply_markup=build_export_keyboard(qr_id),
            )
            await logo_flow_state_store.clear(message.from_user.id)
    except (UnidentifiedImageError, OSError):
        await message.answer("Rasm formati noto‘g‘ri. Iltimos oddiy photo yuboring.")
    except Exception:
        logger.exception("QR generation with logo failed for telegram_id=%s", message.from_user.id)
        await logo_flow_state_store.clear(message.from_user.id)
        await message.answer("Xatolik yuz berdi. Iltimos, matnni qayta yuboring.")