"""Callback handlers for QR export and printable sticker generation."""

from __future__ import annotations

import asyncio
import logging

from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery

from app.database.crud import get_qrcode_for_user
from app.database.db import session_scope
from app.services.pdf_service import build_single_qr_pdf_bytes, build_sticker_sheet_pdf_bytes
from app.services.qr_service import build_jpg_bytes, build_png_bytes, build_svg_bytes
from app.utils.keyboards import build_export_keyboard
from app.utils.progress import processing_message


router = Router(name="export")
logger = logging.getLogger(__name__)
_ALLOWED_STICKER_COPIES = {1, 4, 9, 16, 20}


def _parse_export_callback_data(data: str) -> tuple[int, str] | None:
    """Parse callback payloads in the form qr_export:qr_id:format."""

    try:
        action, qr_id_value, export_value = data.split(":", maxsplit=2)
        if action != "qr_export":
            return None
        return int(qr_id_value), export_value
    except (TypeError, ValueError):
        return None


def _parse_sticker_callback_data(data: str) -> tuple[int, int] | None:
    """Parse callback payloads in the form qr_sticker:qr_id:copies."""

    try:
        action, qr_id_value, copies_value = data.split(":", maxsplit=2)
        if action != "qr_sticker":
            return None
        qr_id = int(qr_id_value)
        copies = int(copies_value)
    except (TypeError, ValueError):
        return None

    if copies not in _ALLOWED_STICKER_COPIES:
        return None

    return qr_id, copies


@router.callback_query(F.data.startswith("qr_export:"))
async def qr_export_callback(query: CallbackQuery) -> None:
    """Send the selected QR in the requested export format."""

    if query.from_user is None or query.data is None:
        return

    await query.answer()
    if query.message is None:
        return

    parsed = _parse_export_callback_data(query.data)
    if parsed is None:
        await query.message.answer("Noto‘g‘ri so‘rov. Qayta urinib ko‘ring.")
        return

    qr_id, export_format = parsed
    try:
        async with processing_message(query.message):
            async with session_scope() as session:
                qr_code = await get_qrcode_for_user(session, query.from_user.id, qr_id)

            if qr_code is None:
                await query.message.answer("QR topilmadi.")
                return

            if export_format == "png":
                data = await asyncio.to_thread(build_png_bytes, qr_code.content)
                file_name = f"qr_{qr_code.id}.png"
            elif export_format == "jpg":
                data = await asyncio.to_thread(build_jpg_bytes, qr_code.content)
                file_name = f"qr_{qr_code.id}.jpg"
            elif export_format == "svg":
                data = await asyncio.to_thread(build_svg_bytes, qr_code.content)
                file_name = f"qr_{qr_code.id}.svg"
            elif export_format == "pdf":
                data = await asyncio.to_thread(build_single_qr_pdf_bytes, qr_code.content)
                file_name = f"qr_{qr_code.id}.pdf"
            else:
                await query.message.answer("Noto‘g‘ri yuklab olish formati.")
                return

            await query.message.answer_document(
                document=BufferedInputFile(data, filename=file_name),
                caption=f"Format: {export_format.upper()}",
                reply_markup=build_export_keyboard(qr_code.id),
            )
    except Exception:
        logger.exception("Export callback failed for user_id=%s", query.from_user.id)
        await query.message.answer("Xatolik yuz berdi. Iltimos, qayta urinib ko‘ring.")


@router.callback_query(F.data.startswith("qr_sticker:"))
async def qr_sticker_callback(query: CallbackQuery) -> None:
    """Generate and send a printable A4 sticker sheet for the selected QR."""

    if query.from_user is None or query.data is None:
        return

    await query.answer()
    if query.message is None:
        return

    parsed = _parse_sticker_callback_data(query.data)
    if parsed is None:
        await query.message.answer("Noto‘g‘ri stiker parametri yuborildi.")
        return

    qr_id, copies = parsed

    try:
        async with processing_message(query.message):
            async with session_scope() as session:
                qr_code = await get_qrcode_for_user(session, query.from_user.id, qr_id)

            if qr_code is None:
                await query.message.answer("QR topilmadi.")
                return

            sheet_bytes = await asyncio.to_thread(build_sticker_sheet_pdf_bytes, qr_code.content, copies)
            await query.message.answer_document(
                document=BufferedInputFile(sheet_bytes, filename=f"qr_{qr_code.id}_sheet_{copies}x.pdf"),
                caption=f"Chop etish varaqasi: {copies}x",
                reply_markup=build_export_keyboard(qr_code.id),
            )
    except Exception:
        logger.exception("Sticker callback failed for user_id=%s", query.from_user.id)
        await query.message.answer("Xatolik yuz berdi. Iltimos, qayta urinib ko‘ring.")