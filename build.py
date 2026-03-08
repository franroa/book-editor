"""build.py — main orchestration script for book-editor.

Usage:
    python build.py --mode draft
    python build.py --mode final
"""

from __future__ import annotations
import argparse
import copy
import os
import re
import sys
from typing import Any, Dict, List

import yaml
from PIL import Image

from color import convert_image_to_cmyk, convert_image_to_srgb
from composer import Composer, PageConfig
from pdf_builder import build_pdf


# ---------------------------------------------------------------------------
# Error type
# ---------------------------------------------------------------------------


class BuildError(Exception):
    pass


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_VALID_TYPES = {
    "cover",
    "image_with_text",
    "image_only",
    "text_only",
    "spread",
    "chapter",
}
_IMAGE_FIELDS = {
    "cover": "image",
    "image_with_text": "image",
    "image_only": "image",
    "spread": "image",
}


def apply_global_defaults(book: Dict[str, Any]) -> Dict[str, Any]:
    """Return a new book dict with global defaults merged into each page.

    Keys in ``book["global"]`` are page types (hyphens and underscores are
    treated as equivalent).  For each page the matching global entry supplies
    default values; explicit page-level properties always take precedence.
    The original *book* dict is never mutated.
    """
    book = copy.deepcopy(book)
    globals_ = book.get("global", {})
    if not globals_:
        return book

    # Normalise global keys once: "text-only" → "text_only"
    normalised_globals: Dict[str, Dict[str, Any]] = {
        k.replace("-", "_"): v for k, v in globals_.items()
    }

    new_pages = []
    for page in book.get("pages", []):
        page_type = page.get("type", "").replace("-", "_")
        defaults = normalised_globals.get(page_type, {})
        merged = {**defaults, **page}
        new_pages.append(merged)

    book["pages"] = new_pages
    return book


_SPACE_PATTERN = re.compile(r"(?<!\.) (?=\w)")


def apply_space_between_words(text: str, n: int) -> str:
    """Replace single spaces between words with *n* spaces.

    Spaces that follow a sentence-ending period are left untouched so that
    inter-sentence gaps are not affected.  All other single spaces immediately
    before a word character are expanded to *n* spaces.
    """
    return _SPACE_PATTERN.sub(" " * n, text)


def apply_space_between_words_to_book(book: Dict[str, Any]) -> Dict[str, Any]:
    """Return a new book dict with ``space_between_words`` applied to all text fields.

    The transformation is applied at two levels:

    - **Page level**: if a page carries ``space_between_words``, its top-level
      ``text`` field is expanded and ``preserve_spaces`` is set.
    - **Paragraph level**: each paragraph may carry its own ``space_between_words``
      which overrides the page-level value.  If neither the paragraph nor the page
      defines the key the paragraph is left untouched.

    The original *book* dict is never mutated.
    """
    book = copy.deepcopy(book)
    for page in book.get("pages", []):
        page_n = page.get("space_between_words")
        if page_n is not None:
            if "text" in page:
                page["text"] = apply_space_between_words(page["text"], page_n)
            page["preserve_spaces"] = True
        for para in page.get("paragraphs", []):
            para_n = para.get("space_between_words", page_n)
            if para_n is not None:
                if "text" in para:
                    para["text"] = apply_space_between_words(para["text"], para_n)
                para["preserve_spaces"] = True
    return book


def validate_book(book: Dict[str, Any], check_files: bool = True) -> None:
    pages = book.get("pages", [])

    # Must have exactly one front cover
    front_covers = [
        p for p in pages if p.get("type") == "cover" and p.get("side") == "front"
    ]
    if len(front_covers) != 1:
        raise BuildError(
            f"Book must have exactly one front cover (found {len(front_covers)})"
        )

    for i, page in enumerate(pages):
        label = f"Page {i + 1} (type={page.get('type')!r})"
        t = page.get("type")

        # Valid type
        if t not in _VALID_TYPES:
            raise BuildError(f"{label}: Unknown page type {t!r}. Valid: {_VALID_TYPES}")

        # Image file exists
        if check_files and t in _IMAGE_FIELDS:
            img_path = page.get("image")
            if not img_path:
                raise BuildError(f"{label}: Missing 'image' field")
            if not os.path.exists(img_path):
                raise BuildError(f"{label}: Image file not found: {img_path!r}")

        # Font files exist
        for font_field in ("font", "font_title", "font_subtitle"):
            if check_files and page.get(font_field):
                fp = page[font_field]
                if not os.path.exists(fp):
                    raise BuildError(f"{label}: Font file not found: {fp!r}")

        # Opacity range
        if "text_opacity" in page:
            v = page["text_opacity"]
            if not (0.0 <= v <= 1.0):
                raise BuildError(f"{label}: text_opacity must be 0.0–1.0, got {v}")

        # Color range
        for color_field in ("text_color", "background_color"):
            if color_field in page:
                for component in page[color_field]:
                    if not (0 <= component <= 255):
                        raise BuildError(
                            f"{label}: {color_field} component out of range [0, 255]: {page[color_field]}"
                        )

        # text_align / vertical_align valid values
        VALID_TEXT_ALIGN = {"left", "center", "right", "justify"}
        VALID_VERTICAL_ALIGN = {"top", "center", "bottom"}

        ta = page.get("text_align")
        if ta is not None and ta not in VALID_TEXT_ALIGN:
            raise BuildError(
                f"{label}: invalid text_align={ta!r}. Must be one of: {sorted(VALID_TEXT_ALIGN)}"
            )
        va = page.get("vertical_align")
        if va is not None and va not in VALID_VERTICAL_ALIGN:
            raise BuildError(
                f"{label}: invalid vertical_align={va!r}. Must be one of: {sorted(VALID_VERTICAL_ALIGN)}"
            )
        for j, para in enumerate(page.get("paragraphs", [])):
            pta = para.get("text_align")
            if pta is not None and pta not in VALID_TEXT_ALIGN:
                raise BuildError(
                    f"{label}, paragraph {j + 1}: invalid text_align={pta!r}. Must be one of: {sorted(VALID_TEXT_ALIGN)}"
                )

        # Spread aspect ratio
        if check_files and t == "spread" and page.get("image"):
            try:
                with Image.open(page["image"]) as img:
                    w, h = img.size
                    ratio = w / h
                    if not (1.8 <= ratio <= 2.2):
                        raise BuildError(
                            f"{label}: Spread image aspect ratio should be ~2:1, got {ratio:.2f} ({w}×{h})"
                        )
            except FileNotFoundError:
                pass  # Already caught above


# ---------------------------------------------------------------------------
# Build pipeline
# ---------------------------------------------------------------------------


def load_config(path: str = "config.yaml") -> Dict[str, Any]:
    with open(path) as f:
        return yaml.safe_load(f)


def load_book(path: str = "book.yaml") -> Dict[str, Any]:
    with open(path) as f:
        return yaml.safe_load(f)


def make_page_config(cfg: Dict[str, Any], mode: str) -> PageConfig:
    """Build a PageConfig from the loaded config dict and a mode ('draft'/'final')."""
    mode_cfg = cfg[mode]
    bleed = mode == "final"
    icc = cfg["final"].get("icc_profile") if mode == "final" else None
    page_section = cfg.get("page", {})
    try:
        width_pt = float(page_section.get("width_pt", 612.0))
        height_pt = float(page_section.get("height_pt", 612.0))
    except (ValueError, TypeError) as exc:
        raise BuildError(
            f"config.yaml page.width_pt/height_pt must be numeric: {exc}"
        ) from exc
    return PageConfig(
        dpi=mode_cfg["dpi"],
        bleed=bleed,
        colorspace=mode_cfg["colorspace"],
        icc_profile=icc,
        font_default=cfg["defaults"]["font"],
        width_pt=width_pt,
        height_pt=height_pt,
    )


def build(
    mode: str,
    book_path: str = "book.yaml",
    config_path: str = "config.yaml",
    output_path: str | None = None,
) -> str:
    cfg = load_config(config_path)
    book = load_book(book_path)

    print(f"[book-editor] Validating {book_path}...")
    book = apply_global_defaults(book)
    book = apply_space_between_words_to_book(book)
    validate_book(book, check_files=True)
    print("[book-editor] Validation passed.")

    page_cfg = make_page_config(cfg, mode)
    composer = Composer(page_cfg)
    dpi = page_cfg.dpi
    bleed = page_cfg.bleed
    icc = page_cfg.icc_profile

    rendered: List[Image.Image] = []
    pages = book.get("pages", [])
    total = len(pages)

    for i, page in enumerate(pages):
        print(f"[book-editor] Rendering page {i + 1}/{total} ({page['type']})...")
        result = composer.render_page(page)

        if isinstance(result, tuple):
            # spread → two pages
            left, right = result
            rendered.extend([left, right])
        else:
            rendered.append(result)

    # Color conversion for final mode
    if mode == "final":
        print("[book-editor] Converting to CMYK...")
        converted = []
        for img in rendered:
            converted.append(convert_image_to_cmyk(img, icc_profile=icc))
        rendered = converted

    if output_path is None:
        output_path = f"output/{mode}/book_{mode}.pdf"
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    print(f"[book-editor] Assembling PDF → {output_path}")
    build_pdf(
        rendered,
        output_path,
        mode=mode,
        dpi=dpi,
        bleed=bleed,
        width_pt=page_cfg.width_pt,
        height_pt=page_cfg.height_pt,
    )
    print(f"[book-editor] Done! Output: {output_path}")
    return output_path


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="Book Editor — PDF builder")
    parser.add_argument(
        "source_folder",
        nargs="?",
        default=None,
        help="Book source folder (e.g. books/rafa). When given, book.yaml and "
        "output paths are derived automatically.",
    )
    parser.add_argument("--mode", choices=["draft", "final"], required=True)
    parser.add_argument(
        "--book",
        default=None,
        help="Path to book.yaml (overrides source_folder default).",
    )
    parser.add_argument("--config", default="config.yaml")
    args = parser.parse_args()

    # Derive book path and output path from source_folder when provided
    if args.source_folder is not None:
        import pathlib

        src = pathlib.Path(args.source_folder)
        book_path = str(args.book or src / "book.yaml")
        output_path = str(src / args.mode / f"book_{args.mode}.pdf")
    else:
        book_path = args.book or "book.yaml"
        output_path = None  # build() will use legacy default

    try:
        build(
            args.mode,
            book_path=book_path,
            config_path=args.config,
            output_path=output_path,
        )
    except BuildError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
