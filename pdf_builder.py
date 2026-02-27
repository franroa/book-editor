"""pdf_builder.py — ReportLab PDF assembly for book-editor."""

from __future__ import annotations
import io
import os
from typing import List

from PIL import Image
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas


_PAGE_PT = 612.0  # 8.5" in points
_BLEED_MM = 3.0
_BLEED_PT = _BLEED_MM / 25.4 * 72  # ≈ 8.504 pt
_CANVAS_PT = _PAGE_PT + 2 * _BLEED_PT  # ≈ 629 pt


def _draw_crop_marks(c: rl_canvas.Canvas, bleed_pt: float, page_pt: float) -> None:
    """Draw 4 corner crop marks on the current page."""
    mark_len = 10  # pt
    gap = 2  # pt between trim edge and mark start
    b = bleed_pt
    p = page_pt

    c.setStrokeColorRGB(0, 0, 0)
    c.setLineWidth(0.25)

    corners = [
        # (trim_x, trim_y) for each corner in ReportLab coords (bottom-left origin)
        (b, b),  # bottom-left
        (b + p, b),  # bottom-right
        (b, b + p),  # top-left
        (b + p, b + p),  # top-right
    ]
    for tx, ty in corners:
        # horizontal mark
        hx0 = tx - b - gap - mark_len if tx == b else tx + b + gap
        hx1 = hx0 + mark_len if tx == b else tx + b + gap + mark_len
        # simpler: just draw outward from trim
        dx = -1 if tx == b else 1
        dy = -1 if ty == b else 1
        # horizontal
        c.line(tx + dx * (gap), ty, tx + dx * (gap + mark_len), ty)
        # vertical
        c.line(tx, ty + dy * (gap), tx, ty + dy * (gap + mark_len))


def build_pdf(
    pages: List[Image.Image],
    output_path: str,
    mode: str,
    dpi: int,
    bleed: bool,
) -> None:
    """Write a PDF from a list of PIL images.

    Args:
        pages: Rendered page images (RGB for draft, CMYK for final).
        output_path: Destination file path.
        mode: "draft" or "final".
        dpi: Resolution used to render the images.
        bleed: Whether images include bleed area.
    """
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    bleed_pt = _BLEED_PT if bleed else 0.0
    page_pt = _PAGE_PT
    canvas_pt = page_pt + 2 * bleed_pt

    c = rl_canvas.Canvas(output_path, pagesize=(canvas_pt, canvas_pt))
    c.setAuthor("book-editor")
    c.setTitle("Book")

    for img in pages:
        # Save image to in-memory buffer as JPEG (RGB) or TIFF (CMYK)
        buf = io.BytesIO()
        if img.mode == "CMYK":
            img.save(buf, format="TIFF", compression="tiff_lzw")
            buf.seek(0)
            c.drawInlineImage(Image.open(buf), 0, 0, width=canvas_pt, height=canvas_pt)
        else:
            img_rgb = img.convert("RGB")
            img_rgb.save(buf, format="JPEG", quality=92, dpi=(dpi, dpi))
            buf.seek(0)
            c.drawInlineImage(Image.open(buf), 0, 0, width=canvas_pt, height=canvas_pt)

        if mode == "final" and bleed:
            _draw_crop_marks(c, bleed_pt, page_pt)

        c.showPage()

    c.save()
