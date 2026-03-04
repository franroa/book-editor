"""composer.py — Pillow-based page rasterization for book-editor.

All rendering happens in sRGB. Color conversion to CMYK is applied
later by build.py before handing off to pdf_builder.py.
"""

from __future__ import annotations
import math
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Séyès guide line proportions derived from Borel documentation images.
# Within each line cell (height = font_size * 2) the four horizontal lines sit at:
#   Line A (top cap line) : 0.00 * line_height
#   Line B (x-height top) : 0.228 * line_height
#   Line B (x-height)    : 0.25 * line_height
#   Line C (midline)     : 0.50 * line_height
_SEYES_FRACTIONS: Tuple[float, ...] = (0.25, 0.50)
_GUIDES_BASELINE_COLOR: Tuple[int, int, int] = (
    180,
    180,
    180,
)  # both lines are light grey now


# ---------------------------------------------------------------------------
# Configuration dataclass
# ---------------------------------------------------------------------------


@dataclass
class PageConfig:
    dpi: int  # 150 (draft) or 300 (final)
    bleed: bool  # False for draft, True for final
    colorspace: str = "sRGB"  # "sRGB" or "CMYK"
    icc_profile: Optional[str] = None
    font_default: str = "fonts/Escolar_G.TTF"
    width_pt: float = 612.0  # 8.5" × 72 pt/in
    height_pt: float = 612.0  # 8.5" × 72 pt/in


# ---------------------------------------------------------------------------
# Size helpers
# ---------------------------------------------------------------------------

_BLEED_MM = 3.0


def _page_px(config: "PageConfig") -> Tuple[int, int]:
    w = round(config.width_pt / 72 * config.dpi)
    h = round(config.height_pt / 72 * config.dpi)
    return (w, h)


def _canvas_px(config: "PageConfig") -> Tuple[int, int]:
    bleed_px = round(_BLEED_MM / 25.4 * config.dpi) if config.bleed else 0
    w, h = _page_px(config)
    return (w + 2 * bleed_px, h + 2 * bleed_px)


def _bleed_offset(config: "PageConfig") -> int:
    """Pixel offset from canvas edge to page edge."""
    if not config.bleed:
        return 0
    return round(_BLEED_MM / 25.4 * config.dpi)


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


def _should_preserve_spaces(font_path: Optional[str]) -> bool:
    """Return True if the font requires space-preserving word-wrap.

    Defaults to True only for ColeCarreira.ttf, which is used for
    letter-practice rows where spacing is visually significant.
    """
    if not font_path:
        return False
    return os.path.basename(font_path).lower() == "colecarreira.ttf"


def _wrap_text(
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
    preserve_spaces: bool = False,
) -> list[str]:
    """Word-wrap text to fit within max_width pixels.

    Args:
        preserve_spaces: When True, all whitespace sequences are kept as
            individual tokens so runs of spaces are never collapsed.  Use
            this for fonts like ColeCarreira where spacing is meaningful.
            When False (default), text is split on whitespace and leading/
            trailing spaces on each line are discarded.
    """
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph:
            lines.append("")
            continue
        if preserve_spaces:
            tokens = re.findall(r"\S+|\s+", paragraph)
        else:
            tokens = paragraph.split()
        if not tokens:
            lines.append("")
            continue
        current = ""
        for token in tokens:
            test = (
                current + token
                if preserve_spaces
                else (current + " " + token if current else token)
            )
            bbox = font.getbbox(test)
            if bbox[2] - bbox[0] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = token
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
    preserve_spaces: Optional[bool] = None,
) -> None:
    """Composite text onto canvas in-place.

    Args:
        preserve_spaces: Override space-preservation behaviour.  When None
            (default) the value is auto-detected from font_path using
            _should_preserve_spaces().
    """
    pw, ph = page_size
    font = _load_font(font_path, font_size, font_default)
    max_text_w = int(pw * text_box_width)
    _preserve = (
        _should_preserve_spaces(font_path)
        if preserve_spaces is None
        else preserve_spaces
    )
    lines = _wrap_text(text, font, max_text_w, preserve_spaces=_preserve)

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
        box_x = pw - text_margin - max_text_w
    else:
        box_x = (pw - max_text_w) // 2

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
            lx = cx + (max_text_w - lw) // 2
        elif ax == 1.0:
            lx = cx + (max_text_w - lw)
        else:
            lx = cx
        draw.text((lx, cy + i * line_height), line, font=font, fill=color_with_alpha)

    base = canvas.convert("RGBA")
    merged = Image.alpha_composite(base, text_layer)
    canvas.paste(merged.convert("RGB"))


def _render_guides_lines(
    canvas: Image.Image,
    page_w: int,
    start_y: int,
    font_size: int,
    n_lines: int,
) -> None:
    """Draw Séyès-style horizontal guide lines directly onto *canvas*.

    For each of *n_lines* text lines (line cell height = font_size * 2) four
    horizontal rules are drawn spanning the full page width:

    - Line A (cap line) at cell top           — light grey
    - Line B (x-height) at 22.8 % of cell    — light grey
    - Line C (midline)  at 45.5 % of cell    — light grey
    - Line D (baseline) at 68.3 % of cell    — dark grey

    Args:
        canvas:   RGB image to draw on (modified in place).
        page_w:   Full pixel width of the page (lines span 0 → page_w).
        start_y:  Top Y-coordinate of the first text-line cell.
        font_size: Point size of the text font.  Cell height = font_size * 2.
        n_lines:  Number of text lines / cells to draw.
    """
    line_height = font_size * 2
    draw = ImageDraw.Draw(canvas)
    for i in range(n_lines):
        cell_top = start_y + i * line_height
        for frac in _SEYES_FRACTIONS:
            y = int(cell_top + frac * line_height)
            draw.line([(0, y), (page_w - 1, y)], fill=_GUIDES_BASELINE_COLOR, width=2)


def _render_text_at_y(
    canvas: Image.Image,
    text: str,
    font_path: Optional[str],
    font_size: int,
    text_color: Tuple[int, int, int],
    text_position: str,
    text_margin: int,
    text_box_width: float,
    page_size: Tuple[int, int],
    offset: int,
    font_default: str,
    start_y: int,
    preserve_spaces: Optional[bool] = None,
    text_align: Optional[str] = None,
    line_height_override: Optional[int] = None,
) -> None:
    """Render text at a specific Y position (for stacked paragraphs).

    Args:
        preserve_spaces: Override space-preservation behaviour.  When None
            (default) the value is auto-detected from font_path using
            _should_preserve_spaces().
        text_align: Horizontal alignment of lines within the text block.
            One of 'left', 'center', 'right', 'justify'.  When None
            (default) the alignment falls back to the ax value derived
            from text_position.
    """
    pw, ph = page_size
    font = _load_font(font_path, font_size, font_default)
    max_text_w = int(pw * text_box_width)
    _preserve = (
        _should_preserve_spaces(font_path)
        if preserve_spaces is None
        else preserve_spaces
    )
    lines = _wrap_text(text, font, max_text_w, preserve_spaces=_preserve)

    line_height = (
        line_height_override
        if line_height_override is not None
        else font_size + max(4, font_size // 6)
    )
    total_text_h = len(lines) * line_height
    total_text_w = max(
        (font.getbbox(l)[2] - font.getbbox(l)[0] for l in lines),
        default=0,
    )

    ax, ay = _POSITION_MAP.get(text_position, (0.5, 0.0))

    # Calculate X position based on alignment
    if ax == 0.0:
        box_x = text_margin
    elif ax == 1.0:
        box_x = pw - text_margin - max_text_w
    else:
        box_x = (pw - max_text_w) // 2

    # Shift to canvas coordinates
    cx = box_x + offset
    cy = start_y

    # Text layer (full opacity for text_only)
    text_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(text_layer)
    color_solid = (*text_color, 255)

    is_last_line = len(lines) - 1
    for i, line in enumerate(lines):
        lw = font.getbbox(line)[2] - font.getbbox(line)[0]
        if text_align == "left":
            lx = cx
        elif text_align == "right":
            lx = cx + (max_text_w - lw)
        elif text_align == "center":
            lx = cx + (max_text_w - lw) // 2
        elif text_align == "justify" and i < is_last_line:
            words = line.split(" ")
            if len(words) > 1:
                word_widths = [font.getbbox(w)[2] - font.getbbox(w)[0] for w in words]
                total_word_w = sum(word_widths)
                gap = (max_text_w - total_word_w) // (len(words) - 1)
                x = cx
                for j, (word, ww) in enumerate(zip(words, word_widths)):
                    draw.text(
                        (x, cy + i * line_height), word, font=font, fill=color_solid
                    )
                    x += ww + gap
                continue
            else:
                lx = cx
        elif text_align == "justify":
            # Last line of a justified paragraph must be left-aligned
            lx = cx
        else:
            # Fall back to ax-based positioning (original behaviour)
            if ax == 0.5:
                lx = cx + (total_text_w - lw) // 2
            elif ax == 1.0:
                lx = cx + (total_text_w - lw)
            else:
                lx = cx
        draw.text((lx, cy + i * line_height), line, font=font, fill=color_solid)

    base = canvas.convert("RGBA")
    merged = Image.alpha_composite(base, text_layer)
    canvas.paste(merged.convert("RGB"))


# ---------------------------------------------------------------------------
# Composer class
# ---------------------------------------------------------------------------


class Composer:
    # DPI baseline: all font_size and margin values in book.yaml are calibrated
    # to 150 DPI (draft mode). At higher DPIs the canvas is proportionally
    # larger, so these values must be scaled up to preserve visual proportions.
    _BASE_DPI = 150

    def __init__(self, cfg: PageConfig):
        self.cfg = cfg
        self.page_px = _page_px(cfg)
        self.canvas_px = _canvas_px(cfg)
        self.offset = _bleed_offset(cfg)
        self._dpi_scale = cfg.dpi / self._BASE_DPI

    def _sp(self, value: int | float) -> int:
        """Scale a point-like value (font size, margin) from base DPI to current DPI."""
        return round(value * self._dpi_scale)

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
                font_size=self._sp(page.get("font_size", 24)),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.85),
                text_position=page.get("text_position", "bottom_center"),
                text_margin=self._sp(page.get("text_margin", 40)),
                text_box_width=page.get("text_box_width", 0.75),
                text_background=page.get("text_background"),
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
                preserve_spaces=page.get("preserve_spaces"),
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
                font_size=self._sp(page.get("font_size_title", 48)),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.95),
                text_position=page.get("text_position", "bottom_center"),
                text_margin=self._sp(page.get("text_margin", 60)),
                text_box_width=0.85,
                text_background=None,
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
            )
        # Author: sits at a small fixed margin from the bottom, below the title.
        # Use font_size_subtitle as the natural line height, plus a small gap.
        if page.get("author"):
            font_size_subtitle = self._sp(page.get("font_size_subtitle", 24))
            # Author baseline margin: just enough room for its own text
            author_margin = max(self._sp(10), font_size_subtitle // 2)
            _render_text_overlay(
                canvas=canvas,
                text=page["author"],
                font_path=page.get("font_subtitle", page.get("font_title")),
                font_size=font_size_subtitle,
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.95),
                text_position="bottom_center",
                text_margin=author_margin,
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

        paragraphs = page.get("paragraphs")

        if paragraphs:
            default_margin = page.get("margin", 60)
            default_font_size = page.get("font_size", 24)
            default_font = page.get("font", self.cfg.font_default)

            # First pass: calculate total height needed
            # Fixed paragraphs are excluded — they render at absolute positions
            # and must not influence the flow block's vertical centering.
            para_heights = []
            total_height = 0
            for para in paragraphs:
                if para.get("fixed"):
                    para_heights.append(0)
                    continue
                text = para.get("text", "")
                font_size = self._sp(para.get("font_size", default_font_size))
                line_height = (
                    font_size * 2
                    if para.get("render_guides")
                    else font_size + max(4, font_size // 6)
                )
                if not text:
                    # Blank spacer: still contributes one line_height of vertical space
                    para_heights.append(line_height)
                    total_height += line_height
                    continue
                font_path = para.get("font", default_font)
                font = _load_font(font_path, font_size, self.cfg.font_default)
                max_text_w = int(self.page_px[0] * para.get("text_box_width", 0.80))
                _preserve = (
                    para["preserve_spaces"]
                    if "preserve_spaces" in para
                    else _should_preserve_spaces(font_path)
                )
                lines = _wrap_text(text, font, max_text_w, preserve_spaces=_preserve)
                para_h = len(lines) * line_height
                para_heights.append(para_h)
                total_height += para_h

            # Determine starting Y based on vertical_align
            vertical_align = page.get("vertical_align", "center")
            pw, ph = self.page_px

            if vertical_align == "top":
                start_y = self._sp(default_margin)
            elif vertical_align == "bottom":
                start_y = ph - total_height - self._sp(default_margin)
            else:  # center
                start_y = (ph - total_height) // 2

            # Second pass: render each paragraph at its Y position
            current_y = start_y
            for idx, para in enumerate(paragraphs):
                text = para.get("text", "")
                if not text:
                    # Blank spacer: advance Y without rendering
                    current_y += para_heights[idx]
                    continue

                # Handle fixed positioning - use fixed_y if specified, otherwise use current_y
                if para.get("fixed"):
                    para_y = self._sp(para.get("fixed_y", default_margin))
                else:
                    para_y = current_y

                font_path = para.get("font", default_font)
                font_size = self._sp(para.get("font_size", default_font_size))
                text_color = tuple(
                    para.get("text_color", page.get("text_color", [40, 30, 20]))
                )

                if para.get("render_guides"):
                    # Compute how many wrapped lines this paragraph will produce
                    # so we know how many Séyès cells to draw.
                    _guide_font = _load_font(
                        para.get("font", default_font),
                        font_size,
                        self.cfg.font_default,
                    )
                    _guide_max_w = int(
                        self.page_px[0] * para.get("text_box_width", 0.80)
                    )
                    _guide_lines = _wrap_text(text, _guide_font, _guide_max_w)
                    _render_guides_lines(
                        canvas=canvas,
                        page_w=self.page_px[0],
                        start_y=para_y,
                        font_size=font_size,
                        n_lines=max(1, len(_guide_lines)),
                    )

                _render_text_at_y(
                    canvas=canvas,
                    text=text,
                    font_path=font_path,
                    font_size=font_size,
                    text_color=text_color,
                    text_position=para.get("text_position", "center"),
                    text_margin=self._sp(para.get("text_margin", default_margin)),
                    text_box_width=para.get("text_box_width", 0.80),
                    page_size=self.page_px,
                    offset=self.offset,
                    font_default=self.cfg.font_default,
                    start_y=para_y,
                    preserve_spaces=(
                        para["preserve_spaces"] if "preserve_spaces" in para else None
                    ),
                    text_align=para.get("text_align", page.get("text_align")),
                    line_height_override=font_size * 2
                    if para.get("render_guides")
                    else None,
                )

                current_y += para_heights[idx]
        elif page.get("text"):
            _render_text_overlay(
                canvas=canvas,
                text=page["text"],
                font_path=page.get("font"),
                font_size=self._sp(page.get("font_size", 24)),
                text_color=tuple(page.get("text_color", [40, 30, 20])),
                text_opacity=1.0,
                text_position={
                    "top": "top_center",
                    "center": "center",
                    "bottom": "bottom_center",
                }.get(page.get("vertical_align", "center"), "center"),
                text_margin=self._sp(page.get("margin", 60)),
                text_box_width=0.80,
                text_background=None,
                page_size=self.page_px,
                offset=self.offset,
                font_default=self.cfg.font_default,
                preserve_spaces=page.get("preserve_spaces"),
            )
        return canvas

    def render_chapter(self, page: Dict[str, Any]) -> Image.Image:
        """Render a chapter title page.

        Delegates to ``render_text_only`` with a larger default font size (36 pt)
        and centered vertical alignment — both can be overridden in the page spec.
        """
        merged = dict(page)
        merged.setdefault("font_size", 36)
        merged.setdefault("vertical_align", "center")
        merged["type"] = "text_only"
        return self.render_text_only(merged)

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
                font_size=self._sp(page.get("font_size", 24)),
                text_color=tuple(page.get("text_color", [255, 255, 255])),
                text_opacity=page.get("text_opacity", 0.85),
                text_position=page.get("text_position", "bottom_center"),
                text_margin=self._sp(page.get("text_margin", 50)),
                text_box_width=0.75,
                text_background=None,
                page_size=(double_w, self.canvas_px[1]),
                offset=self.offset,
                font_default=self.cfg.font_default,
                preserve_spaces=page.get("preserve_spaces"),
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
        elif t == "chapter":
            return self.render_chapter(page)
        elif t == "spread":
            return self.render_spread(page)
        else:
            raise ValueError(f"Unknown page type: {t!r}")
