"""High-level QR generation orchestration with Redis-backed deduplication."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import load_settings
from app.database.crud import create_qrcode, find_latest_qrcode_by_content, get_qrcode_for_user
from app.database.models import QRCode, User
from app.services import cache
from app.services.qr_service import build_png_bytes


logger = logging.getLogger(__name__)
settings = load_settings()


def build_content_hash(content: str) -> str:
    """Build a stable hash for cache keys and deduplication locks."""

    normalized = content.strip().encode("utf-8", errors="replace")
    return hashlib.sha256(normalized).hexdigest()


def build_logo_hash(logo_bytes: bytes | None) -> str | None:
    """Build a stable hash for logo-aware deduplication."""

    if logo_bytes is None:
        return None
    return hashlib.sha256(logo_bytes).hexdigest()


def _png_cache_key(content_hash: str) -> str:
    return f"qr:png:{content_hash}"


def _png_lock_key(content_hash: str) -> str:
    return f"lock:qr:png:{content_hash}"


def _record_cache_key(telegram_id: int, content_hash: str, logo_hash: str | None) -> str:
    suffix = logo_hash or "no-logo"
    return f"qr:record:{telegram_id}:{content_hash}:{suffix}"


def _record_lock_key(telegram_id: int, content_hash: str, logo_hash: str | None) -> str:
    suffix = logo_hash or "no-logo"
    return f"lock:qr:record:{telegram_id}:{content_hash}:{suffix}"


async def get_or_build_png_bytes(content: str) -> tuple[bytes, bool]:
    """Return cached PNG bytes, or build once with a distributed lock."""

    content_hash = build_content_hash(content)
    png_key = _png_cache_key(content_hash)

    cached = await cache.get_bytes(png_key)
    if cached is not None:
        return cached, True

    token = uuid4().hex
    lock_name = _png_lock_key(content_hash)
    lock_acquired = await cache.acquire_lock(
        lock_name,
        token,
        ttl_seconds=settings.qr_generation_lock_ttl_seconds,
    )

    if lock_acquired:
        try:
            cached = await cache.get_bytes(png_key)
            if cached is not None:
                return cached, True

            png_bytes = await asyncio.to_thread(build_png_bytes, content)
            await cache.set_bytes(png_key, png_bytes, ttl_seconds=settings.qr_png_cache_ttl_seconds)
            return png_bytes, False
        finally:
            await cache.release_lock(lock_name, token)

    waited = await cache.wait_for_bytes(png_key, timeout_seconds=1.0)
    if waited is not None:
        return waited, True

    # If lock owner failed or Redis is unavailable, avoid user-facing delay.
    png_bytes = await asyncio.to_thread(build_png_bytes, content)
    return png_bytes, False


async def get_or_create_qrcode_record(
    session: AsyncSession,
    user: User,
    telegram_id: int,
    content: str,
    logo_bytes: bytes | None = None,
) -> tuple[QRCode, bool]:
    """Return existing QR record for same payload or create a new one once."""

    content_hash = build_content_hash(content)
    logo_hash = build_logo_hash(logo_bytes)
    cache_key = _record_cache_key(telegram_id, content_hash, logo_hash)

    cached_qr_id = await cache.get_int(cache_key)
    if cached_qr_id is not None:
        cached_record = await get_qrcode_for_user(session, telegram_id, cached_qr_id)
        if cached_record is not None:
            return cached_record, False

    lock_name = _record_lock_key(telegram_id, content_hash, logo_hash)
    token = uuid4().hex
    lock_acquired = await cache.acquire_lock(
        lock_name,
        token,
        ttl_seconds=settings.qr_generation_lock_ttl_seconds,
    )

    if lock_acquired:
        try:
            cached_qr_id = await cache.get_int(cache_key)
            if cached_qr_id is not None:
                cached_record = await get_qrcode_for_user(session, telegram_id, cached_qr_id)
                if cached_record is not None:
                    return cached_record, False

            existing = await find_latest_qrcode_by_content(session, user.id, content, logo_hash=logo_hash)
            if existing is not None:
                await cache.set_int(cache_key, existing.id, ttl_seconds=settings.qr_record_cache_ttl_seconds)
                return existing, False

            created = await create_qrcode(
                session,
                user,
                content,
                logo_hash=logo_hash,
                logo_bytes=logo_bytes,
            )
            await cache.set_int(cache_key, created.id, ttl_seconds=settings.qr_record_cache_ttl_seconds)
            return created, True
        finally:
            await cache.release_lock(lock_name, token)

    waited_qr_id = await cache.get_int(cache_key)
    if waited_qr_id is not None:
        waited_record = await get_qrcode_for_user(session, telegram_id, waited_qr_id)
        if waited_record is not None:
            return waited_record, False

    if settings.redis_url is None:
        logger.debug("Record fallback without Redis for telegram_id=%s", telegram_id)
    else:
        logger.warning("Record lock contention fallback for telegram_id=%s", telegram_id)
    existing = await find_latest_qrcode_by_content(session, user.id, content, logo_hash=logo_hash)
    if existing is not None:
        return existing, False

    created = await create_qrcode(
        session,
        user,
        content,
        logo_hash=logo_hash,
        logo_bytes=logo_bytes,
    )
    return created, True
