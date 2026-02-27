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


def test_text_align_left_differs_from_right_in_paragraphs(cfg_draft):
    """text_align must actually shift lines: left-aligned text occupies
    different pixels than right-aligned text."""
    c = Composer(cfg_draft)

    def make_page(align):
        return {
            "background_color": [255, 255, 255],
            "vertical_align": "center",
            "margin": 60,
            "paragraphs": [
                {
                    "text": "Hello world",
                    "font_size": 40,
                    "text_color": [0, 0, 0],
                    "text_align": align,
                    "text_box_width": 0.80,
                }
            ],
        }

    left_img = c.render_text_only(make_page("left"))
    right_img = c.render_text_only(make_page("right"))

    # The images must differ — alignment has a visible effect
    assert left_img.tobytes() != right_img.tobytes(), (
        "text_align='left' and text_align='right' produced identical images; "
        "text_align is not being applied"
    )


def test_render_text_overlay_center_short_line_is_centred(cfg_draft):
    """Short line in a center-aligned overlay must be centred in the box (max_text_w),
    not offset to the right by (max_text_w - total_text_w) // 2.

    Approach: render the short line alone (centered) and verify that the rendered
    pixel column is symmetric around the page/box centre.
    """
    import numpy as np
    from composer import _render_text_overlay

    page_w = 1275
    box_fraction = 0.75
    box_center_x = page_w // 2  # page center = box center when ax=0.5

    canvas = Image.new("RGB", (page_w, page_w), (0, 0, 0))
    _render_text_overlay(
        canvas=canvas,
        text="Hi",
        font_path=None,
        font_size=40,
        text_color=(255, 255, 255),
        text_opacity=1.0,
        text_position="center",
        text_margin=0,
        text_box_width=box_fraction,
        text_background=None,
        page_size=(page_w, page_w),
        offset=0,
        font_default="fonts/Escolar_G.TTF",
    )

    arr = np.array(canvas)
    mask = arr[:, :, 0] > 128
    cols = np.where(mask.any(axis=0))[0]
    assert len(cols) > 0, "No text pixels found"
    text_center = (int(cols[0]) + int(cols[-1])) // 2

    tolerance = 20  # pixels
    assert abs(text_center - box_center_x) <= tolerance, (
        f"Text centre at x={text_center}, expected near x={box_center_x} "
        f"(tolerance ±{tolerance}px). "
        f"_render_text_overlay is using total_text_w instead of max_text_w."
    )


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


def test_render_text_at_y_center_block_anchored_to_box(cfg_draft):
    """text_align='center' in a paragraph must centre text in max_text_w (the box),
    not in total_text_w (the widest line).

    When a single short word is rendered centred, the pixel columns should be
    symmetric around the declared box centre.
    """
    import numpy as np
    from composer import _render_text_at_y

    page_w = 1275
    box_fraction = 0.80
    box_w = int(page_w * box_fraction)
    # box is centred: left = (pw - box_w)//2, right = left + box_w
    # box centre = pw // 2
    box_center_x = page_w // 2

    canvas = Image.new("RGB", (page_w, page_w), (0, 0, 0))
    _render_text_at_y(
        canvas=canvas,
        text="Hi",
        font_path=None,
        font_size=40,
        text_color=(255, 255, 255),
        text_position="center",
        text_margin=0,
        text_box_width=box_fraction,
        page_size=(page_w, page_w),
        offset=0,
        font_default="fonts/Escolar_G.TTF",
        start_y=page_w // 2,
        text_align="center",
    )

    arr = np.array(canvas)
    mask = arr[:, :, 0] > 128
    cols = np.where(mask.any(axis=0))[0]
    assert len(cols) > 0, "No text pixels found"
    text_center = (int(cols[0]) + int(cols[-1])) // 2

    tolerance = 20
    assert abs(text_center - box_center_x) <= tolerance, (
        f"Text centre at x={text_center}, expected near x={box_center_x} "
        f"(tolerance ±{tolerance}px). "
        f"_render_text_at_y box_x uses total_text_w instead of max_text_w."
    )
