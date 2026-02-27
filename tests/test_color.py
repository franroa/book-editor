import pytest
from PIL import Image
from color import rgb_to_cmyk_tuple, convert_image_to_cmyk, convert_image_to_srgb


def test_rgb_to_cmyk_pure_white():
    c, m, y, k = rgb_to_cmyk_tuple((255, 255, 255))
    assert c == pytest.approx(0, abs=5)
    assert m == pytest.approx(0, abs=5)
    assert y == pytest.approx(0, abs=5)
    assert k == pytest.approx(0, abs=5)


def test_rgb_to_cmyk_pure_black():
    c, m, y, k = rgb_to_cmyk_tuple((0, 0, 0))
    assert k == pytest.approx(100, abs=5)


def test_convert_image_to_srgb_returns_rgb_image():
    img = Image.new("RGB", (10, 10), (100, 150, 200))
    result = convert_image_to_srgb(img)
    assert result.mode == "RGB"


def test_convert_image_to_cmyk_returns_cmyk_image():
    img = Image.new("RGB", (10, 10), (100, 150, 200))
    result = convert_image_to_cmyk(img, icc_profile=None)
    assert result.mode == "CMYK"
