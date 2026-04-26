"""Database access helpers for Telegram users and QR codes."""

from __future__ import annotations

from collections.abc import Sequence
import hashlib
import secrets

from aiogram.types import User as TelegramUser
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.database.models import QRCode, ShortPayload, User


def _compose_full_name(user: TelegramUser) -> str:
    """Build a readable user name from Telegram profile fields."""

    parts = [user.first_name or ""]
    if user.last_name:
        parts.append(user.last_name)
    full_name = " ".join(part for part in parts if part).strip()
    return full_name or user.username or f"user_{user.id}"


async def get_or_create_user(session: AsyncSession, telegram_user: TelegramUser) -> User:
    """Create a user row if needed and refresh the stored name when it changes."""

    result = await session.execute(select(User).where(User.telegram_id == telegram_user.id))
    user = result.scalar_one_or_none()
    full_name = _compose_full_name(telegram_user)

    if user is None:
        user = User(telegram_id=telegram_user.id, full_name=full_name)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user

    if user.full_name != full_name:
        user.full_name = full_name
        await session.commit()
        await session.refresh(user)

    return user


async def create_qrcode(
    session: AsyncSession,
    user: User,
    content: str,
    logo_hash: str | None = None,
    logo_bytes: bytes | None = None,
) -> QRCode:
    """Persist a generated QR code payload for the given user."""

    qr_code = QRCode(
        user_id=user.id,
        content=content,
        logo_hash=logo_hash,
        logo_bytes=logo_bytes,
    )
    session.add(qr_code)
    await session.commit()
    await session.refresh(qr_code)
    return qr_code


async def find_latest_qrcode_by_content(
    session: AsyncSession,
    user_id: int,
    content: str,
    logo_hash: str | None = None,
) -> QRCode | None:
    """Return the most recent QR record for an identical payload and owner."""

    if logo_hash is None:
        statement = (
            select(QRCode)
            .where(QRCode.user_id == user_id, QRCode.content == content, QRCode.logo_hash.is_(None))
            .order_by(QRCode.id.desc())
            .limit(1)
        )
    else:
        statement = (
            select(QRCode)
            .where(QRCode.user_id == user_id, QRCode.content == content, QRCode.logo_hash == logo_hash)
            .order_by(QRCode.id.desc())
            .limit(1)
        )
    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def get_qrcode_for_user(session: AsyncSession, telegram_id: int, qr_id: int) -> QRCode | None:
    """Fetch a QR code only when it belongs to the given Telegram user."""

    statement = (
        select(QRCode)
        .join(User)
        .where(User.telegram_id == telegram_id, QRCode.id == qr_id)
    )
    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def get_qrcode_by_id(session: AsyncSession, qr_id: int) -> QRCode | None:
    """Fetch a QR code by primary key without ownership checks."""

    result = await session.execute(select(QRCode).where(QRCode.id == qr_id))
    return result.scalar_one_or_none()


async def get_user_by_telegram_id(session: AsyncSession, telegram_id: int) -> User | None:
    """Fetch a user row by Telegram ID."""

    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    return result.scalar_one_or_none()


async def list_user_telegram_ids_after(
    session: AsyncSession,
    after_user_pk: int,
    limit: int,
) -> list[tuple[int, int]]:
    """Return (user_pk, telegram_id) page after a given PK for batch processing."""

    statement = (
        select(User.id, User.telegram_id)
        .where(User.id > after_user_pk)
        .order_by(User.id.asc())
        .limit(limit)
    )
    result = await session.execute(statement)
    return [(row[0], row[1]) for row in result.all()]


async def list_recent_qrcodes(
    session: AsyncSession, telegram_id: int, limit: int = 10
) -> Sequence[QRCode]:
    """Return the latest QR codes created by the specified user."""

    statement = (
        select(QRCode)
        .join(User)
        .where(User.telegram_id == telegram_id)
        .order_by(QRCode.created_at.desc(), QRCode.id.desc())
        .limit(limit)
    )
    result = await session.execute(statement)
    return result.scalars().all()


def _short_payload_hash(content: str) -> str:
    """Return a stable digest used to deduplicate identical long content."""

    return hashlib.sha256(content.encode("utf-8")).hexdigest()


async def get_or_create_short_payload(session: AsyncSession, content: str) -> ShortPayload:
    """Store long payload once and return reusable short ID mapping."""

    content_hash = _short_payload_hash(content)
    existing_result = await session.execute(
        select(ShortPayload).where(ShortPayload.content_hash == content_hash)
    )
    existing = existing_result.scalar_one_or_none()
    if existing is not None:
        return existing

    for _ in range(6):
        candidate_short_id = secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:8]
        if len(candidate_short_id) < 6:
            continue
        payload = ShortPayload(
            short_id=candidate_short_id,
            content_hash=content_hash,
            content=content,
        )
        session.add(payload)
        try:
            await session.commit()
            await session.refresh(payload)
            return payload
        except IntegrityError:
            await session.rollback()

            conflict_result = await session.execute(
                select(ShortPayload).where(ShortPayload.content_hash == content_hash)
            )
            conflict_payload = conflict_result.scalar_one_or_none()
            if conflict_payload is not None:
                return conflict_payload

    raise RuntimeError("Short ID yaratib bo‘lmadi")


async def get_short_payload_by_short_id(session: AsyncSession, short_id: str) -> ShortPayload | None:
    """Resolve original content by short ID."""

    result = await session.execute(select(ShortPayload).where(ShortPayload.short_id == short_id))
    return result.scalar_one_or_none()