"""QR rendering helpers for image and SVG export formats."""

from __future__ import annotations

import base64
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


def build_logo_qr_png_bytes(content: str, logo_bytes: bytes, border: int = 4) -> bytes:
    """Render QR with centered logo using ERROR_CORRECT_H and in-memory bytes only."""

    qr_image = build_logo_qr_image(content, logo_bytes, border=border)
    out = BytesIO()
    qr_image.save(out, format="PNG", optimize=True)
    return out.getvalue()


def build_logo_qr_image(content: str, logo_bytes: bytes, border: int = 4) -> Image.Image:
    """Render a Pillow image for QR with centered logo and white safe padding."""

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8,
        border=border,
    )
    qr.add_data(content)
    qr.make(fit=True)
    qr.box_size = _compute_box_size(qr.modules_count, border)

    image = qr.make_image(fill_color="black", back_color="white")
    base = image.get_image() if hasattr(image, "get_image") else image
    qr_image = base.convert("RGBA")

    logo = Image.open(BytesIO(logo_bytes)).convert("RGBA")
    logo_size = max(48, int(min(qr_image.size) * 0.25))
    logo.thumbnail((logo_size, logo_size), Image.Resampling.LANCZOS)

    padding = max(6, logo.width // 10)
    bg_width = logo.width + (padding * 2)
    bg_height = logo.height + (padding * 2)
    background = Image.new("RGBA", (bg_width, bg_height), (255, 255, 255, 255))

    bg_x = (qr_image.width - bg_width) // 2
    bg_y = (qr_image.height - bg_height) // 2
    qr_image.paste(background, (bg_x, bg_y), background)

    pos_x = bg_x + (bg_width - logo.width) // 2
    pos_y = bg_y + (bg_height - logo.height) // 2
    qr_image.paste(logo, (pos_x, pos_y), logo)

    return qr_image.convert("RGB")


def build_logo_qr_jpg_bytes(content: str, logo_bytes: bytes, border: int = 4) -> bytes:
    """Render QR with centered logo as JPG bytes."""

    out = BytesIO()
    image = build_logo_qr_image(content, logo_bytes, border=border)
    image.save(out, format="JPEG", quality=95, optimize=True)
    return out.getvalue()


def build_logo_qr_svg_bytes(content: str, logo_bytes: bytes, border: int = 4) -> bytes:
    """Render logo QR as SVG by embedding a PNG inside an SVG container."""

    image = build_logo_qr_image(content, logo_bytes, border=border)
    png_buffer = BytesIO()
    image.save(png_buffer, format="PNG", optimize=True)
    encoded = base64.b64encode(png_buffer.getvalue()).decode("ascii")

    width, height = image.size
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<image href="data:image/png;base64,{encoded}" width="{width}" height="{height}"/>'
        "</svg>"
    )
    return svg.encode("utf-8")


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