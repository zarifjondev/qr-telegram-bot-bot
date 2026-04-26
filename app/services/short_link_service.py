"""Short-link helpers used for long QR payload reduction."""

from __future__ import annotations

from app.config import load_settings


settings = load_settings()


def build_short_link(short_id: str) -> str:
    """Build a compact URL included inside QR for long text payloads."""

    return f"{settings.short_link_base_url}_{short_id}"


def extract_short_id_from_start_argument(argument: str) -> str | None:
    """Support Telegram deep-link format like /start s_<id>."""

    if not argument.startswith("s_"):
        return None
    short_id = argument[2:].strip()
    if not short_id or len(short_id) > 16:
        return None
    if not short_id.replace("-", "").replace("_", "").isalnum():
        return None
    return short_id
