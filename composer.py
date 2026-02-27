"""composer.py — Pillow-based page rasterization for book-editor.

All rendering happens in sRGB. Color conversion to CMYK is applied
later by build.py before handing off to pdf_builder.py.
"""

from __future__ import annotations
import math
import os
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont


# ---------------------------------------------------------------------------
# Configuration dataclass
# ---------------------------------------------------------------------------


@dataclass
class PageConfig:
    dpi: int  # 150 (draft) or 300 (final)
    bleed: bool  # False for draft, True for final
    colorspace: str = "sRGB"  # "sRGB" or "CMYK"
    icc_profile: Optional[str] = None
    font_default: str = "fonts/Lora-Regular.ttf"


# ---------------------------------------------------------------------------
# Size helpers
# ---------------------------------------------------------------------------

_PAGE_INCHES = 8.5  # square book
_BLEED_MM = 3.0


def _page_px(dpi: int) -> Tuple[int, int]:
    px = round(_PAGE_INCHES * dpi)
    return (px, px)


def _canvas_px(dpi: int, bleed: bool) -> Tuple[int, int]:
    bleed_px = round(_BLEED_MM / 25.4 * dpi) if bleed else 0
    base = round(_PAGE_INCHES * dpi)
    total = base + 2 * bleed_px
    return (total, total)


def _bleed_offset(dpi: int, bleed: bool) -> int:
    """Pixel offset from canvas edge to page edge."""
    if not bleed:
        return 0
    return round(_BLEED_MM / 25.4 * dpi)


# ---------------------------------------------------------------------------
# Text layout helpers
# ---------------------------------------------------------------------------

_POSITION_MAP = {
    "top_left": (0.0, 0.0),
    "top_center": (0.5, 0.0),
    "top_right": (1.0, 0.0),
    "center_left": (0.0, 0.5),
    "center": (0.5, 0.5),
    "center_right": (1.0, 0.5),
    "bottom_left": (0.0, 1.0),
    "bottom_center": (0.5, 1.0),
    "bottom_right": (1.0, 1.0),
}


def _load_font(
    font_path: Optional[str], size: int, fallback: str
) -> ImageFont.FreeTypeFont:
    path = font_path or fallback
    if path and os.path.exists(path):
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Word-wrap text to fit within max_width pixels."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        current = ""
        for word in words:
            test = (current + " " + word).strip()
            bbox = font.getbbox(test)
            if bbox[2] - bbox[0] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def _render_text_overlay(
    canvas: Image.Image,
    text: str,
    font_path: Optional[str],
    font_size: int,
    text_color: Tuple[int, int, int],
    text_opacity: float,
    text_position: str,
    text_margin: int,
    text_box_width: float,
    text_background: Optional[list],
    page_size: Tuple[int, int],
    offset: int,
    font_default: str,
) -> None:
    """Composite text onto canvas in-place."""
    pw, ph = page_size
    font = _load_font(font_path, font_size, font_default)
    max_text_w = int(pw * text_box_width)
    lines = _wrap_text(text, font, max_text_w)

    line_height = font_size + max(4, font_size // 6)
    total_text_h = len(lines) * line_height
    total_text_w = max(
        (font.getbbox(l)[2] - font.getbbox(l)[0] for l in lines),
        default=0,
    )

    ax, ay = _POSITION_MAP.get(text_position, (0.5, 1.0))

    # Anchor x/y in page coordinates
    if ax == 0.0:
        box_x = text_margin
    elif ax == 1.0:
        box_x = pw - text_margin - total_text_w
    else:
        box_x = (pw - total_text_w) // 2

    if ay == 0.0:
        box_y = text_margin
    elif ay == 1.0:
        box_y = ph - text_margin - total_text_h
    else:
        box_y = (ph - total_text_h) // 2

    # Shift to canvas coordinates
    cx = box_x + offset
    cy = box_y + offset

    # Optional text background
    if text_background:
        bg_color = tuple(text_background[:3])
        bg_alpha = text_background[3] if len(text_background) > 3 else 180
        pad = font_size // 3
        bg_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        bg_draw = ImageDraw.Draw(bg_layer)
        bg_draw.rectangle(
            [cx - pad, cy - pad, cx + total_text_w + pad, cy + total_text_h + pad],
            fill=(*bg_color, bg_alpha),
        )
        canvas.paste(
            Image.alpha_composite(canvas.convert("RGBA"), bg_layer).convert("RGB")
        )

    # Text layer with opacity
    text_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(text_layer)
    alpha = int(text_opacity * 255)
    color_with_alpha = (*text_color, alpha)

    for i, line in enumerate(lines):
        lw = font.getbbox(line)[2] - font.getbbox(line)[0]
        if ax == 0.5:
            lx = cx + (total_text_w - lw) // 2
        elif ax == 1.0:
            lx = cx + (total_text_w - lw)
        else:
            lx = cx
        draw.text((lx, cy + i * line_height), line, font=font, fill=color_with_alpha)

    base = canvas.convert("RGBA")
    merged = Image.alpha_composite(base, text_layer)
    canvas.paste(merged.convert("RGB"))


# ---------------------------------------------------------------------------
# Composer class
# ---------------------------------------------------------------------------


class Composer:
    def __init__(self, cfg: PageConfig):
        self.cfg = cfg
        self.page_px = _page_px(cfg.dpi)
        self.canvas_px = _canvas_px(cfg.dpi, cfg.bleed)
        self.offset = _bleed_offset(cfg.dpi, cfg.bleed)

    def _load_and_scale_image(self, path: str, target: Tuple[int, int]) -> Image.Image:
        img = Image.open(path)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        return img.resize(target, Image.LANCZOS)

    def render_image_only(self, page: Dict[str, Any]) -> Image.Image:
        canvas = Image.new("RGB", self.canvas_px, (255, 255, 255))
        img = self._load_and_scale_image(page["image"], self.canvas_px)
        canvas.paste(img, (0, 0))
        return canvas

    def render_image_with_text(self, page: Dict[str, Any]) -> Image.Image:
        canvas = self.render_image_only(page)
        if page.get("text"):
            _render_text_overlay(
                canvas=canvas,
                text=page["text"],
                font_path=page.get("font"),
                font_size=page.get("font_size", 24),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.85),
                text_position=page.get("text_position", "bottom_center"),
                text_margin=page.get("text_margin", 40),
                text_box_width=page.get("text_box_width", 0.75),
                text_background=page.get("text_background"),
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
            )
        return canvas

    def render_cover(self, page: Dict[str, Any]) -> Image.Image:
        canvas = self.render_image_only(page)
        # Title
        if page.get("title"):
            _render_text_overlay(
                canvas=canvas,
                text=page["title"],
                font_path=page.get("font_title"),
                font_size=page.get("font_size_title", 48),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.95),
                text_position=page.get("text_position", "bottom_center"),
                text_margin=page.get("text_margin", 60),
                text_box_width=0.85,
                text_background=None,
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
            )
        # Author below title
        if page.get("author"):
            author_margin = (
                page.get("text_margin", 60) - page.get("font_size_title", 48) - 10
            )
            _render_text_overlay(
                canvas=canvas,
                text=page["author"],
                font_path=page.get("font_subtitle", page.get("font_title")),
                font_size=page.get("font_size_subtitle", 24),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.95),
                text_position="bottom_center",
                text_margin=max(10, author_margin),
                text_box_width=0.85,
                text_background=None,
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
            )
        return canvas

    def render_text_only(self, page: Dict[str, Any]) -> Image.Image:
        bg = tuple(page.get("background_color", [245, 240, 230]))
        canvas = Image.new("RGB", self.canvas_px, bg)
        if page.get("text"):
            _render_text_overlay(
                canvas=canvas,
                text=page["text"],
                font_path=page.get("font"),
                font_size=page.get("font_size", 24),
                text_color=tuple(page.get("text_color", [40, 30, 20])),
                text_opacity=1.0,
                text_position={
                    "top": "top_center",
                    "center": "center",
                    "bottom": "bottom_center",
                }.get(page.get("vertical_align", "center"), "center"),
                text_margin=page.get("margin", 60),
                text_box_width=0.80,
                text_background=None,
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
            )
        return canvas

    def render_spread(self, page: Dict[str, Any]) -> Tuple[Image.Image, Image.Image]:
        """Render a spread: returns (left_page, right_page)."""
        img = Image.open(page["image"])
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        # Scale to double-wide canvas
        double_w = self.canvas_px[0] * 2
        target = (double_w, self.canvas_px[1])
        img = img.resize(target, Image.LANCZOS)

        # Apply text overlay on full spread before splitting
        if page.get("text"):
            _render_text_overlay(
                canvas=img,
                text=page["text"],
                font_path=page.get("font"),
                font_size=page.get("font_size", 24),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.85),
                text_position=page.get("text_position", "bottom_center"),
                text_margin=page.get("text_margin", 50),
                text_box_width=0.75,
                text_background=None,
                page_size=(double_w, self.canvas_px[1]),
                offset=0,
                font_default=self.cfg.font_default,
            )

        left = img.crop((0, 0, self.canvas_px[0], self.canvas_px[1]))
        right = img.crop((self.canvas_px[0], 0, double_w, self.canvas_px[1]))
        return left, right

    def render_page(
        self, page: Dict[str, Any]
    ) -> Image.Image | Tuple[Image.Image, Image.Image]:
        t = page["type"]
        if t == "image_only":
            return self.render_image_only(page)
        elif t == "image_with_text":
            return self.render_image_with_text(page)
        elif t == "cover":
            return self.render_cover(page)
        elif t == "text_only":
            return self.render_text_only(page)
        elif t == "spread":
            return self.render_spread(page)
        else:
            raise ValueError(f"Unknown page type: {t!r}")
