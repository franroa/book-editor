import re
import os
import pytest
from PIL import Image
from pdf_builder import build_pdf


def _parse_mediabox(pdf_path: str):
    """Return (width_pt, height_pt) by scanning MediaBox in raw PDF bytes."""
    with open(pdf_path, "rb") as f:
        data = f.read()
    # MediaBox looks like: /MediaBox [ 0 0 628.504 628.504 ]
    match = re.search(
        rb"/MediaBox\s*\[\s*[\d.]+\s+[\d.]+\s+([\d.]+)\s+([\d.]+)\s*\]", data
    )
    if not match:
        raise ValueError("MediaBox not found in PDF")
    return float(match.group(1)), float(match.group(2))


def test_build_pdf_draft_creates_file(tmp_path):
    pages = [Image.new("RGB", (1275, 1275), (200, 100, 50)) for _ in range(3)]
    out = tmp_path / "draft.pdf"
    build_pdf(pages, str(out), mode="draft", dpi=150, bleed=False)
    assert out.exists()
    assert out.stat().st_size > 1000  # non-empty PDF


def test_build_pdf_final_with_bleed_creates_file(tmp_path):
    pages = [Image.new("CMYK", (2620, 2620), (0, 0, 0, 0)) for _ in range(2)]
    out = tmp_path / "final.pdf"
    build_pdf(pages, str(out), mode="final", dpi=300, bleed=True)
    assert out.exists()
    assert out.stat().st_size > 1000


# ---------------------------------------------------------------------------
# New tests for Task 3: width_pt / height_pt support
# ---------------------------------------------------------------------------

_BLEED_MM = 3.0
_BLEED_PT = _BLEED_MM / 25.4 * 72  # ≈ 8.504

# Use non-square dimensions that differ from the default 612pt square so tests
# only pass because the code reads what we pass in, not hardcoded constants.
_TEST_W = 400.0
_TEST_H = 500.0


def test_build_pdf_uses_width_height_from_config(tmp_path):
    """build_pdf() with custom dimensions produces a PDF whose MediaBox matches those dimensions."""
    width_pt = _TEST_W
    height_pt = _TEST_H
    pages = [Image.new("RGB", (round(_TEST_W), round(_TEST_H)), (200, 200, 200))]
    out = tmp_path / "custom.pdf"

    build_pdf(
        pages,
        str(out),
        mode="draft",
        dpi=72,
        bleed=False,
        width_pt=width_pt,
        height_pt=height_pt,
    )

    assert out.exists()
    w, h = _parse_mediabox(str(out))
    assert abs(w - width_pt) < 1.0, f"Expected width ≈ {width_pt}, got {w}"
    assert abs(h - height_pt) < 1.0, f"Expected height ≈ {height_pt}, got {h}"


def test_build_pdf_non_square_produces_correct_mediabox(tmp_path):
    """Non-square page produces a non-square MediaBox (width ≠ height)."""
    width_pt = _TEST_W
    height_pt = _TEST_H
    pages = [Image.new("RGB", (round(_TEST_W), round(_TEST_H)), (100, 150, 200))]
    out = tmp_path / "nonsquare.pdf"

    build_pdf(
        pages,
        str(out),
        mode="draft",
        dpi=72,
        bleed=False,
        width_pt=width_pt,
        height_pt=height_pt,
    )

    w, h = _parse_mediabox(str(out))
    assert w != h, f"Expected non-square MediaBox but got {w} × {h}"


def test_build_pdf_with_bleed_adds_bleed_to_dimensions(tmp_path):
    """With bleed=True the MediaBox should be larger than the page by 2 * bleed_pt on each axis."""
    width_pt = _TEST_W
    height_pt = _TEST_H
    expected_w = width_pt + 2 * _BLEED_PT
    expected_h = height_pt + 2 * _BLEED_PT

    # Image sized to canvas (page + bleed) at 72 dpi
    img_w = round(expected_w)
    img_h = round(expected_h)
    pages = [Image.new("RGB", (img_w, img_h), (200, 200, 200))]
    out = tmp_path / "bleed.pdf"

    build_pdf(
        pages,
        str(out),
        mode="final",
        dpi=72,
        bleed=True,
        width_pt=width_pt,
        height_pt=height_pt,
    )

    w, h = _parse_mediabox(str(out))
    assert abs(w - expected_w) < 1.0, f"Expected canvas width ≈ {expected_w}, got {w}"
    assert abs(h - expected_h) < 1.0, f"Expected canvas height ≈ {expected_h}, got {h}"
