import pytest
from PIL import Image
from composer import Composer, PageConfig


@pytest.fixture
def cfg_draft():
    return PageConfig(dpi=150, bleed=False, colorspace="sRGB")


@pytest.fixture
def cfg_final():
    return PageConfig(
        dpi=300, bleed=True, colorspace="sRGB"
    )  # sRGB for test; CMYK needs ICC


def test_page_size_draft_no_bleed(cfg_draft):
    c = Composer(cfg_draft)
    assert c.page_px == (1275, 1275)


def test_page_size_final_with_bleed(cfg_final):
    c = Composer(cfg_final)
    # 8.5" + 2 * 3mm bleed at 300dpi
    # 3mm = 3/25.4 * 300 ≈ 35.43 px → round to int
    w, h = c.canvas_px
    assert w > 2550 and h > 2550


def test_image_only_returns_pil_image(tmp_path, cfg_draft):
    img_path = tmp_path / "test.png"
    Image.new("RGB", (1275, 1275), (200, 100, 50)).save(img_path)
    c = Composer(cfg_draft)
    result = c.render_image_only({"image": str(img_path)})
    assert isinstance(result, Image.Image)
    assert result.size == (1275, 1275)


def test_text_only_returns_pil_image(cfg_draft):
    c = Composer(cfg_draft)
    page = {
        "text": "Hello",
        "font_size": 24,
        "text_color": [40, 30, 20],
        "background_color": [245, 240, 230],
        "text_align": "center",
        "vertical_align": "center",
        "margin": 60,
    }
    result = c.render_text_only(page)
    assert isinstance(result, Image.Image)
    assert result.size == (1275, 1275)


def test_image_with_text_returns_pil_image(tmp_path, cfg_draft):
    img_path = tmp_path / "test.png"
    Image.new("RGB", (1275, 1275), (100, 150, 200)).save(img_path)
    c = Composer(cfg_draft)
    page = {
        "image": str(img_path),
        "text": "Test text",
        "font_size": 24,
        "text_color": [255, 255, 255],
        "text_opacity": 0.85,
        "text_position": "bottom_center",
        "text_margin": 40,
        "text_box_width": 0.75,
        "text_background": None,
    }
    result = c.render_image_with_text(page)
    assert isinstance(result, Image.Image)
    assert result.size == (1275, 1275)
