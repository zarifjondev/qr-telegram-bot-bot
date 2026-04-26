"""Configuration loading for the bot application."""

from __future__ import annotations

from dataclasses import dataclass
import os

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True, slots=True)
class Settings:
    """Application settings loaded from environment variables."""

    bot_token: str
    database_url: str
    max_qr_content_length: int = 500
    redis_url: str | None = None
    qr_png_cache_ttl_seconds: int = 3600
    qr_record_cache_ttl_seconds: int = 86400
    qr_generation_lock_ttl_seconds: int = 10
    qr_short_content_threshold: int = 180
    short_link_base_url: str = "https://example.com/r"
    admin_telegram_ids: tuple[int, ...] = ()


def load_settings() -> Settings:
    """Load and validate runtime settings from environment variables."""

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is not set")

    database_url = os.getenv(
        "DATABASE_URL",
        "sqlite+aiosqlite:///./data/qrbot.db",
    ).strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set")

    max_qr_content_length_raw = os.getenv("MAX_QR_CONTENT_LENGTH", "500").strip()
    try:
        max_qr_content_length = int(max_qr_content_length_raw)
    except ValueError as error:
        raise RuntimeError("MAX_QR_CONTENT_LENGTH butun son bo‘lishi kerak") from error

    if max_qr_content_length < 1:
        raise RuntimeError("MAX_QR_CONTENT_LENGTH 1 dan katta bo‘lishi kerak")

    redis_url_raw = os.getenv("REDIS_URL", "").strip()
    redis_url = redis_url_raw or None

    png_ttl_raw = os.getenv("QR_PNG_CACHE_TTL_SECONDS", "3600").strip()
    try:
        qr_png_cache_ttl_seconds = int(png_ttl_raw)
    except ValueError as error:
        raise RuntimeError("QR_PNG_CACHE_TTL_SECONDS butun son bo‘lishi kerak") from error
    if qr_png_cache_ttl_seconds < 1:
        raise RuntimeError("QR_PNG_CACHE_TTL_SECONDS 1 dan katta bo‘lishi kerak")

    record_ttl_raw = os.getenv("QR_RECORD_CACHE_TTL_SECONDS", "86400").strip()
    try:
        qr_record_cache_ttl_seconds = int(record_ttl_raw)
    except ValueError as error:
        raise RuntimeError("QR_RECORD_CACHE_TTL_SECONDS butun son bo‘lishi kerak") from error
    if qr_record_cache_ttl_seconds < 1:
        raise RuntimeError("QR_RECORD_CACHE_TTL_SECONDS 1 dan katta bo‘lishi kerak")

    lock_ttl_raw = os.getenv("QR_GENERATION_LOCK_TTL_SECONDS", "10").strip()
    try:
        qr_generation_lock_ttl_seconds = int(lock_ttl_raw)
    except ValueError as error:
        raise RuntimeError("QR_GENERATION_LOCK_TTL_SECONDS butun son bo‘lishi kerak") from error
    if qr_generation_lock_ttl_seconds < 1:
        raise RuntimeError("QR_GENERATION_LOCK_TTL_SECONDS 1 dan katta bo‘lishi kerak")

    short_threshold_raw = os.getenv("QR_SHORT_CONTENT_THRESHOLD", "180").strip()
    try:
        qr_short_content_threshold = int(short_threshold_raw)
    except ValueError as error:
        raise RuntimeError("QR_SHORT_CONTENT_THRESHOLD butun son bo‘lishi kerak") from error
    if qr_short_content_threshold < 50:
        raise RuntimeError("QR_SHORT_CONTENT_THRESHOLD 50 dan katta bo‘lishi kerak")

    short_link_base_url = os.getenv("SHORT_LINK_BASE_URL", "https://example.com/r").strip().rstrip("/")
    if not short_link_base_url:
        raise RuntimeError("SHORT_LINK_BASE_URL bo‘sh bo‘lmasligi kerak")

    admin_ids_raw = os.getenv("ADMIN_TELEGRAM_IDS", "").strip()
    admin_telegram_ids: list[int] = []
    if admin_ids_raw:
        for chunk in admin_ids_raw.split(","):
            value = chunk.strip()
            if not value:
                continue
            try:
                admin_telegram_ids.append(int(value))
            except ValueError as error:
                raise RuntimeError("ADMIN_TELEGRAM_IDS faqat butun son IDlardan iborat bo‘lishi kerak") from error

    return Settings(
        bot_token=bot_token,
        database_url=database_url,
        max_qr_content_length=max_qr_content_length,
        redis_url=redis_url,
        qr_png_cache_ttl_seconds=qr_png_cache_ttl_seconds,
        qr_record_cache_ttl_seconds=qr_record_cache_ttl_seconds,
        qr_generation_lock_ttl_seconds=qr_generation_lock_ttl_seconds,
        qr_short_content_threshold=qr_short_content_threshold,
        short_link_base_url=short_link_base_url,
        admin_telegram_ids=tuple(admin_telegram_ids),
    )