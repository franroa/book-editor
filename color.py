"""color.py — sRGB ↔ CMYK conversion for book-editor.

ICC profile path is optional. When None, uses a simple arithmetic
conversion (good enough for draft; not suitable for print).
"""

from __future__ import annotations
import os
from typing import Tuple
from PIL import Image, ImageCms


def rgb_to_cmyk_tuple(rgb: Tuple[int, int, int]) -> Tuple[float, float, float, float]:
    """Convert an (R, G, B) tuple (0–255 each) to (C, M, Y, K) percentages 0–100."""
    r, g, b = (x / 255.0 for x in rgb)
    k = 1.0 - max(r, g, b)
    if k == 1.0:
        return (0.0, 0.0, 0.0, 100.0)
    c = (1.0 - r - k) / (1.0 - k)
    m = (1.0 - g - k) / (1.0 - k)
    y = (1.0 - b - k) / (1.0 - k)
    return (round(c * 100, 2), round(m * 100, 2), round(y * 100, 2), round(k * 100, 2))


def convert_image_to_srgb(img: Image.Image) -> Image.Image:
    """Ensure image is in RGB mode (for draft output)."""
    if img.mode == "RGBA":
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        return bg
    return img.convert("RGB")


def convert_image_to_cmyk(img: Image.Image, icc_profile: str | None) -> Image.Image:
    """Convert image to CMYK.

    If icc_profile path is given and exists, uses ImageCms for proper
    ICC-based conversion (sRGB → CMYK FOGRA39).
    Otherwise falls back to Pillow's built-in conversion.
    """
    rgb_img = convert_image_to_srgb(img)

    if icc_profile and os.path.exists(icc_profile):
        srgb_profile = ImageCms.createProfile("sRGB")
        cmyk_profile = ImageCms.getOpenProfile(icc_profile)
        transform = ImageCms.buildTransform(srgb_profile, cmyk_profile, "RGB", "CMYK")
        return ImageCms.applyTransform(rgb_img, transform)

    # Fallback: Pillow built-in (no ICC, acceptable for draft/testing)
    return rgb_img.convert("CMYK")
