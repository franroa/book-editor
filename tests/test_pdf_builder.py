import os
import pytest
from PIL import Image
from pdf_builder import build_pdf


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
