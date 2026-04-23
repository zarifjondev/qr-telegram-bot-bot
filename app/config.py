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

    return Settings(
        bot_token=bot_token,
        database_url=database_url,
        max_qr_content_length=max_qr_content_length,
        redis_url=redis_url,
        qr_png_cache_ttl_seconds=qr_png_cache_ttl_seconds,
        qr_record_cache_ttl_seconds=qr_record_cache_ttl_seconds,
        qr_generation_lock_ttl_seconds=qr_generation_lock_ttl_seconds,
    )