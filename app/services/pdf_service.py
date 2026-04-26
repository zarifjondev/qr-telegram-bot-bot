"""PDF generation for single QR exports and printable sticker sheets."""

from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.services.qr_service import build_logo_qr_image, build_qr_image


_BOT_USERNAME = "@qr_cod_generator_bot"
_BOT_LINK = "https://t.me/qr_cod_generator_bot"
_STICKER_LAYOUTS: dict[int, tuple[int, int]] = {
    1: (1, 1),
    4: (2, 2),
    9: (3, 3),
    16: (4, 4),
    20: (4, 5),
}


def _draw_centered_title(pdf: canvas.Canvas, title: str, page_width: float, page_height: float) -> None:
    """Draw a simple title at the top of the page."""

    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawCentredString(page_width / 2, page_height - 42, title)


def _draw_separator_line(pdf: canvas.Canvas, left_x: float, right_x: float, y: float) -> None:
    """Draw a subtle horizontal separator line."""

    pdf.setStrokeColor(colors.HexColor("#D0D0D0"))
    pdf.setLineWidth(1)
    pdf.line(left_x, y, right_x, y)


def _draw_header(pdf: canvas.Canvas, page_width: float, page_height: float, margin: float, copies: int) -> float:
    """Draw title and subtitle, then return separator Y below the header."""

    top_y = page_height - margin
    pdf.setFillColor(colors.black)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(page_width / 2, top_y, f"Chop Etish Uchun QR Varaq - {copies}x")

    subtitle_y = top_y - 16
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(page_width / 2, subtitle_y, "A4 formatda chop etish uchun")

    separator_y = subtitle_y - 10
    _draw_separator_line(pdf, margin, page_width - margin, separator_y)
    return separator_y


def _generate_grid_layout(copies: int) -> tuple[int, int]:
    """Map copy count to printable row/column layout."""

    return _STICKER_LAYOUTS.get(copies, (2, 2))


def _draw_qr_grid(
    pdf: canvas.Canvas,
    qr_image_reader: ImageReader,
    rows: int,
    cols: int,
    left: float,
    bottom: float,
    width: float,
    height: float,
) -> None:
    """Draw centered QR cells in the available grid area."""

    # We compute one shared square cell size from both axes so all QRs keep
    # equal size and spacing regardless of 1x/4x/9x/16x/20x layouts.
    gap = max(6.0, min(12.0, min(width / (cols * 8), height / (rows * 8))))
    cell_size = min(
        (width - gap * (cols - 1)) / cols,
        (height - gap * (rows - 1)) / rows,
    )
    if cell_size <= 0:
        return

    used_width = cols * cell_size + (cols - 1) * gap
    used_height = rows * cell_size + (rows - 1) * gap

    start_x = left + (width - used_width) / 2
    top_y = bottom + (height - used_height) / 2 + used_height

    pdf.setStrokeColor(colors.HexColor("#CFCFCF"))
    pdf.setLineWidth(0.7)

    for row_index in range(rows):
        for column_index in range(cols):
            x_position = start_x + column_index * (cell_size + gap)
            y_position = top_y - (row_index + 1) * cell_size - row_index * gap

            pdf.roundRect(x_position, y_position, cell_size, cell_size, 8, stroke=1, fill=0)

            qr_padding = max(4.0, cell_size * 0.08)
            pdf.drawImage(
                qr_image_reader,
                x_position + qr_padding,
                y_position + qr_padding,
                width=cell_size - (2 * qr_padding),
                height=cell_size - (2 * qr_padding),
                preserveAspectRatio=True,
                mask="auto",
            )


def _draw_footer_with_qr(pdf: canvas.Canvas, page_width: float, margin: float) -> None:
    """Draw bottom-right branding text and bot link QR."""

    right_x = page_width - margin
    qr_size = 2.3 * cm
    qr_x = right_x - qr_size
    qr_y = margin

    footer_qr = build_qr_image(_BOT_LINK, box_size=6, border=2)
    pdf.drawImage(
        ImageReader(footer_qr),
        qr_x,
        qr_y,
        width=qr_size,
        height=qr_size,
        preserveAspectRatio=True,
        mask="auto",
    )

    pdf.setFillColor(colors.HexColor("#3A3A3A"))
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawRightString(right_x, qr_y + qr_size + 12, _BOT_USERNAME)
    pdf.setFont("Helvetica", 8)
    pdf.drawRightString(right_x, qr_y + qr_size + 2, _BOT_LINK)


def build_single_qr_pdf_bytes(content: str, logo_bytes: bytes | None = None) -> bytes:
    """Generate a one-page PDF that contains a single QR code."""

    page_width, page_height = A4
    qr_image = (
        build_logo_qr_image(content, logo_bytes)
        if logo_bytes is not None
        else build_qr_image(content, box_size=12)
    )
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    _draw_centered_title(pdf, "QR Kod Fayli", page_width, page_height)

    target_size = min(page_width, page_height) * 0.58
    x_position = (page_width - target_size) / 2
    y_position = (page_height - target_size) / 2 - 10
    pdf.drawImage(
        ImageReader(qr_image),
        x_position,
        y_position,
        width=target_size,
        height=target_size,
        preserveAspectRatio=True,
        mask="auto",
    )

    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(page_width / 2, 40, content[:120])
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def build_sticker_sheet_pdf_bytes(content: str, copies: int, logo_bytes: bytes | None = None) -> bytes:
    """Generate an A4 printable sheet with QR codes arranged in a grid."""

    rows, cols = _generate_grid_layout(copies)
    page_width, page_height = A4
    margin = 1.6 * cm

    qr_image = (
        build_logo_qr_image(content, logo_bytes)
        if logo_bytes is not None
        else build_qr_image(content, box_size=10)
    )
    qr_image_reader = ImageReader(qr_image)

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    header_separator_y = _draw_header(pdf, page_width, page_height, margin, copies)

    footer_separator_y = margin + (3.1 * cm)
    _draw_separator_line(pdf, margin, page_width - margin, footer_separator_y)

    grid_left = margin
    grid_bottom = footer_separator_y + 0.4 * cm
    grid_width = page_width - (2 * margin)
    grid_height = max(20.0, header_separator_y - (0.4 * cm) - grid_bottom)

    _draw_qr_grid(
        pdf=pdf,
        qr_image_reader=qr_image_reader,
        rows=rows,
        cols=cols,
        left=grid_left,
        bottom=grid_bottom,
        width=grid_width,
        height=grid_height,
    )

    _draw_footer_with_qr(pdf, page_width, margin)

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()