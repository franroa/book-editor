"""images_to_a4.py — Place each image in images/ onto a white DIN-A4 canvas.

Output: images/a4/<original_name>.<original_ext>
- A4 size: 210 × 297 mm = 2480 × 3508 px at 300 DPI
- Image is scaled to fit within the page (preserving aspect ratio, no stretching)
- Image is centered on the white background
- Original file format is preserved
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DPI = 300

# A4 at 300 DPI: 210mm × 297mm
A4_WIDTH_PX = int(round(210 / 25.4 * DPI))  # 2480 px
A4_HEIGHT_PX = int(round(297 / 25.4 * DPI))  # 3508 px

# Inner margin (pixels) — image will not exceed this padding from the edge
MARGIN_MM = 10
MARGIN_PX = int(round(MARGIN_MM / 25.4 * DPI))

# Supported input extensions
SUPPORTED_EXTS = {".tif", ".tiff", ".jpg", ".jpeg", ".png", ".bmp", ".webp"}


# ---------------------------------------------------------------------------
# Core function
# ---------------------------------------------------------------------------


def place_on_a4(src_path: Path, dst_path: Path) -> None:
    """Open *src_path*, fit it onto a white A4 canvas and save to *dst_path*."""
    with Image.open(src_path) as img:
        # Normalise to RGB so we can paste onto a white RGB canvas.
        # TIFF files may be CMYK or have an alpha channel.
        if img.mode in ("CMYK",):
            img = img.convert("RGB")
        elif img.mode in ("RGBA", "LA"):
            # Keep alpha — we will composite onto white below
            img = img.convert("RGBA")
        elif img.mode != "RGB":
            img = img.convert("RGB")

        # --- Compute scaled size preserving aspect ratio ---
        max_w = A4_WIDTH_PX - 2 * MARGIN_PX
        max_h = A4_HEIGHT_PX - 2 * MARGIN_PX

        orig_w, orig_h = img.size
        scale = min(max_w / orig_w, max_h / orig_h)

        new_w = int(round(orig_w * scale))
        new_h = int(round(orig_h * scale))

        img_resized = img.resize((new_w, new_h), Image.LANCZOS)

        # --- Create white A4 canvas ---
        canvas = Image.new("RGB", (A4_WIDTH_PX, A4_HEIGHT_PX), (255, 255, 255))

        # --- Center the image on the canvas ---
        offset_x = (A4_WIDTH_PX - new_w) // 2
        offset_y = (A4_HEIGHT_PX - new_h) // 2

        if img_resized.mode == "RGBA":
            canvas.paste(img_resized, (offset_x, offset_y), mask=img_resized.split()[3])
        else:
            canvas.paste(img_resized, (offset_x, offset_y))

        # --- Save — preserve original format ---
        suffix = src_path.suffix.lower()
        save_kwargs: dict = {"dpi": (DPI, DPI)}

        if suffix in (".tif", ".tiff"):
            save_kwargs["format"] = "TIFF"
            save_kwargs["compression"] = "tiff_lzw"
        elif suffix in (".jpg", ".jpeg"):
            save_kwargs["format"] = "JPEG"
            save_kwargs["quality"] = 95
        elif suffix == ".png":
            save_kwargs["format"] = "PNG"
        # fallback: Pillow infers format from extension

        dst_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(dst_path, **save_kwargs)

    print(f"  {src_path.name} → {dst_path.relative_to(dst_path.parent.parent)}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    images_dir = Path("images")
    output_dir = images_dir / "a4"

    if not images_dir.is_dir():
        print(f"ERROR: '{images_dir}' directory not found.", file=sys.stderr)
        sys.exit(1)

    # Collect all supported image files, sorted alphabetically, skip the a4/ subdir
    candidates = sorted(
        p
        for p in images_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS
    )

    if not candidates:
        print("No supported images found in images/.", file=sys.stderr)
        sys.exit(0)

    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"A4 canvas: {A4_WIDTH_PX} × {A4_HEIGHT_PX} px @ {DPI} DPI")
    print(f"Output   : {output_dir}/")
    print(f"Images   : {len(candidates)} files\n")

    for src in candidates:
        dst = output_dir / src.name
        place_on_a4(src, dst)

    print(f"\nDone. {len(candidates)} images saved to '{output_dir}/'.")


if __name__ == "__main__":
    main()
