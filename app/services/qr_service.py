"""QR rendering helpers for image and SVG export formats."""

from __future__ import annotations

from io import BytesIO

import qrcode
from PIL import Image
import segno


def _choose_error_correction(content_length: int) -> int:
    """Use stronger correction for shorter payloads, lower for very long payloads."""

    if content_length <= 120:
        return qrcode.constants.ERROR_CORRECT_H
    if content_length <= 280:
        return qrcode.constants.ERROR_CORRECT_M
    return qrcode.constants.ERROR_CORRECT_L


def _compute_box_size(modules_count: int, border: int, target_px: int = 920) -> int:
    """Fit QR into a predictable pixel size to avoid oversized dense output."""

    total_modules = modules_count + (2 * border)
    if total_modules <= 0:
        return 8
    return max(6, min(12, target_px // total_modules))


def build_qr_image(content: str, box_size: int | None = None, border: int = 4) -> Image.Image:
    """Render a QR code as a Pillow image."""

    qr = qrcode.QRCode(
        version=None,
        error_correction=_choose_error_correction(len(content)),
        box_size=8,
        border=border,
    )
    qr.add_data(content)
    qr.make(fit=True)

    qr.box_size = box_size if box_size is not None else _compute_box_size(qr.modules_count, border)

    image = qr.make_image(fill_color="black", back_color="white")
    pil_image = image.get_image() if hasattr(image, "get_image") else image
    return pil_image.convert("RGB")


def build_png_bytes(content: str) -> bytes:
    """Render a QR code and return PNG bytes."""

    image = build_qr_image(content)
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def build_jpg_bytes(content: str) -> bytes:
    """Render a QR code and return JPG bytes."""

    image = build_qr_image(content)
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=95, optimize=True)
    return buffer.getvalue()


def build_svg_bytes(content: str) -> bytes:
    """Render a QR code and return SVG bytes using segno."""

    qr = segno.make(content, error="h")
    buffer = BytesIO()
    qr.save(buffer, kind="svg", xmldecl=True)
    return buffer.getvalue()