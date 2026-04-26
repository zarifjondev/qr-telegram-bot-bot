"""Start and help handlers for the Telegram QR bot."""

from __future__ import annotations

import logging
from html import escape
from urllib.parse import urlparse

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import load_settings
from app.database.crud import get_or_create_user, get_short_payload_by_short_id
from app.database.db import session_scope
from app.handlers.my_qrcodes import my_qrcodes_command
from app.services.qr_logo_state import logo_flow_state_store
from app.services.short_link_service import extract_short_id_from_start_argument
from app.utils.keyboards import (
    START_MENU_HELP,
    START_MENU_MY_QR,
    START_MENU_QR_CREATE,
    build_open_url_keyboard,
    build_start_menu,
)


router = Router(name="start")
settings = load_settings()
logger = logging.getLogger(__name__)


async def _ensure_user(message: Message) -> None:
    """Persist the Telegram user in the database."""

    if message.from_user is None:
        return

    async with session_scope() as session:
        await get_or_create_user(session, message.from_user)


def _is_http_url(value: str) -> bool:
    """Return True when value is a browser-openable HTTP(S) URL."""

    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


@router.message(Command("start"))
async def start_handler(message: Message) -> None:
    """Show the main menu and register the user."""

    try:
        # /start should always restart the user flow from scratch.
        if message.from_user is not None:
            await logo_flow_state_store.clear(message.from_user.id)

        await _ensure_user(message)

        start_argument = ""
        if message.text:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1:
                start_argument = parts[1].strip()

        short_id = extract_short_id_from_start_argument(start_argument) if start_argument else None
        if short_id:
            async with session_scope() as session:
                payload = await get_short_payload_by_short_id(session, short_id)
            if payload is not None:
                content = payload.content.strip()
                if _is_http_url(content):
                    await message.answer(
                        "Asl link topildi. Browserda ochish uchun tugmani bosing.",
                        reply_markup=build_open_url_keyboard(content),
                    )
                    await message.answer(content, reply_markup=build_start_menu())
                    return

                await message.answer(
                    "Uzun matn topildi:\n"
                    f"<code>{escape(content[:3500])}</code>",
                    reply_markup=build_start_menu(),
                )
                return

        await message.answer(
            "Salom! Men professional QR botman.\n\n"
            f"Matn yoki URL yuboring (maksimum {settings.max_qr_content_length} belgi), men QR yarataman.\n"
            "Yaratilgan QR kodlarni esa keyin eksport qilib olishingiz mumkin.",
            reply_markup=build_start_menu(),
        )
    except Exception:
        logger.exception("Failed to handle /start for user_id=%s", getattr(message.from_user, "id", None))
        await message.answer("Xatolik yuz berdi. Iltimos, qayta urinib ko‘ring.")


@router.message(Command("help"))
async def help_handler(message: Message) -> None:
    """Explain the bot capabilities in a short help message."""

    await message.answer(
        "Yordam va foydalanish:\n\n"
        "1. Avval matn yoki URL yuboring, men undan QR yarataman.\n"
        f"   - Maksimum uzunlik: {settings.max_qr_content_length} belgi\n"
        "2. Tayyor QR ni rasm sifatida olasiz.\n"
        "3. Kerak bo‘lsa export tugmalari orqali PNG, JPG, SVG, PDF yoki sticker varaqasini yuklab olasiz.\n"
        "4. Saqlangan QR larni Mening QRlarim bo‘limidan ko‘rasiz.\n\n"
        "Tugmalar:\n"
        f"- {START_MENU_QR_CREATE} - QR yaratish uchun matn yoki URL yuborish\n"
        f"- {START_MENU_MY_QR} - saqlangan QR larni ko‘rish\n"
        f"- {START_MENU_HELP} - ushbu yordam matni\n\n"
        "Buyruqlar:\n"
        "- /start - botni ochish\n"
        "- /help - yordam olish",
        reply_markup=build_start_menu(),
    )


@router.message(F.text == START_MENU_QR_CREATE)
async def qr_create_hint_handler(message: Message) -> None:
    """Prompt the user to send content for QR generation."""

    await message.answer(
        f"QR yaratish uchun matn yoki URL yuboring. Maksimum: {settings.max_qr_content_length} belgi.",
        reply_markup=build_start_menu(),
    )


@router.message(F.text == START_MENU_MY_QR)
async def my_qr_hint_handler(message: Message) -> None:
    """Show the stored QR list when the menu button is pressed."""

    await my_qrcodes_command(message)


@router.message(F.text == START_MENU_HELP)
async def help_menu_handler(message: Message) -> None:
    """Repeat the help text when the reply keyboard button is pressed."""

    await help_handler(message)