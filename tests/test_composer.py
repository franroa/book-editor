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


def test_justify_last_line_is_left_aligned(cfg_draft):
    """The last line of justify-aligned text must be left-aligned (flush left),
    not centred or right-aligned.

    Render two lines with text_align='justify'. The second (last) line should
    start at the left edge of the text box, not shifted right via ax-centering.

    Strategy: place text at start_y=50 so line 1 occupies ~rows 50-100 and
    line 2 ("Short") occupies ~rows 100-150 — well above the halfway mark.
    We scan rows 100-200 to isolate the last line only.
    """
    import numpy as np
    from composer import _render_text_at_y

    page_w = 1275
    box_fraction = 0.80
    margin = 60
    font_size = 40
    line_height = font_size + max(4, font_size // 6)  # ~47 px

    # Row where last line ("Short") starts: start_y + 1 * line_height
    start_y = 50
    last_line_y = start_y + line_height  # ~97
    scan_top = last_line_y - 5  # a few px above last line
    scan_bottom = last_line_y + font_size + 20  # well below last line

    canvas = Image.new("RGB", (page_w, page_w), (0, 0, 0))
    text = "Alpha Beta Gamma Delta Epsilon Zeta\nShort"
    _render_text_at_y(
        canvas=canvas,
        text=text,
        font_path=None,
        font_size=font_size,
        text_color=(255, 255, 255),
        text_position="center",
        text_margin=margin,
        text_box_width=box_fraction,
        page_size=(page_w, page_w),
        offset=0,
        font_default="fonts/Escolar_G.TTF",
        start_y=start_y,
        text_align="justify",
    )

    # Reference: left-aligned "Short" alone at same position
    canvas_left = Image.new("RGB", (page_w, page_w), (0, 0, 0))
    _render_text_at_y(
        canvas=canvas_left,
        text="Short",
        font_path=None,
        font_size=font_size,
        text_color=(255, 255, 255),
        text_position="center",
        text_margin=margin,
        text_box_width=box_fraction,
        page_size=(page_w, page_w),
        offset=0,
        font_default="fonts/Escolar_G.TTF",
        start_y=last_line_y,
        text_align="left",
    )

    arr = np.array(canvas)
    arr_left = np.array(canvas_left)

    # Scan only the last-line band
    band_justify = arr[scan_top:scan_bottom, :, 0] > 128
    band_left = arr_left[scan_top:scan_bottom, :, 0] > 128

    justify_cols = np.where(band_justify.any(axis=0))[0]
    left_cols = np.where(band_left.any(axis=0))[0]

    assert len(justify_cols) > 0, "No text pixels found in justify last-line band"
    assert len(left_cols) > 0, "No text pixels found in left-align band"

    justify_leftmost = int(justify_cols[0])
    left_leftmost = int(left_cols[0])

    tolerance = 5  # pixels
    assert abs(justify_leftmost - left_leftmost) <= tolerance, (
        f"justify last line starts at x={justify_leftmost}, "
        f"expected near left-align start x={left_leftmost} (±{tolerance}px). "
        f"Last line of justified text is not left-aligned (ax-centering bug)."
    )


def test_render_spread_bleed_offset_applied(tmp_path, cfg_final):
    """In final (bleed) mode, render_spread must apply self.offset when
    positioning text, not hard-coded offset=0.

    Strategy: render a spread in final (bleed) mode with text_position='top_left'.
    After fix, the text should start at row >= self.offset (bleed offset).
    With the bug (offset=0), text starts at row 0.
    """
    import numpy as np
    from composer import Composer, PageConfig

    cfg_final_local = PageConfig(dpi=300, bleed=True, colorspace="sRGB")
    c_final = Composer(cfg_final_local)

    final_w = c_final.canvas_px[0] * 2
    final_img_path = tmp_path / "spread_final.png"
    Image.new("RGB", (final_w, c_final.canvas_px[1]), (200, 200, 200)).save(
        final_img_path
    )

    page = {
        "image": str(final_img_path),
        "text": "Spread text",
        "font_size": 30,
        "text_color": [0, 0, 0],
        "text_opacity": 1.0,
        "text_position": "top_left",
        "text_margin": 0,
    }

    left_final, _ = c_final.render_spread(page)

    assert c_final.offset > 0, "Final mode must have non-zero bleed offset"

    arr_final = np.array(left_final.convert("L"))
    dark_rows_final = np.where((arr_final < 100).any(axis=1))[0]

    if len(dark_rows_final) == 0:
        pytest.skip("No dark pixels found — image/font combination not rendering text")

    top_final = int(dark_rows_final[0])

    assert top_final >= c_final.offset - 5, (
        f"Spread text in final mode starts at row {top_final}, "
        f"expected >= {c_final.offset - 5} (bleed offset ~{c_final.offset}px). "
        f"offset=0 bug not fixed."
    )


def test_blank_spacer_paragraph_adds_vertical_space(cfg_draft):
    """A paragraph with text='' must add vertical space, not be silently skipped.

    Render two versions:
    - Version A: [para1, blank_spacer, para2]
    - Version B: [para1, para2]  (no spacer)
    Version A must produce more space between para1 and para2.
    """
    c = Composer(cfg_draft)

    def make_page(include_spacer):
        paragraphs = [
            {"text": "First paragraph", "font_size": 30, "text_color": [0, 0, 0]},
        ]
        if include_spacer:
            paragraphs.append({"text": "", "font_size": 30})
        paragraphs.append(
            {"text": "Second paragraph", "font_size": 30, "text_color": [0, 0, 0]}
        )
        return {
            "background_color": [255, 255, 255],
            "vertical_align": "top",
            "margin": 60,
            "paragraphs": paragraphs,
        }

    img_with_spacer = c.render_text_only(make_page(True))
    img_without_spacer = c.render_text_only(make_page(False))

    # The images must differ — spacer adds vertical spacing
    assert img_with_spacer.tobytes() != img_without_spacer.tobytes(), (
        "Blank spacer paragraph made no visual difference — it was silently skipped. "
        "render_text_only() must preserve blank spacers as vertical space."
    )


def test_render_cover_title_and_author_do_not_overlap(tmp_path, cfg_draft):
    """Title and author on the cover must not occupy the same pixel rows.

    With typical values (text_margin=60, font_size_title=48, font_size_subtitle=24),
    the current formula produces author_margin=max(10, 60-48-10)=10, same as
    a small clamped value, causing near-overlap.
    After the fix, the author baseline must be clearly below the title baseline.
    """
    import numpy as np

    img_path = tmp_path / "cover.png"
    Image.new("RGB", (1275, 1275), (100, 100, 200)).save(img_path)

    c = Composer(cfg_draft)
    page = {
        "type": "cover",
        "side": "front",
        "image": str(img_path),
        "title": "My Book Title",
        "author": "Author Name",
        "font_size_title": 48,
        "font_size_subtitle": 24,
        "text_margin": 60,
        "text_color": [255, 255, 255],
        "text_opacity": 1.0,
        "text_position": "bottom_center",
    }

    result = c.render_cover(page)
    arr = np.array(result)

    # Find rows that contain white pixels (text)
    white_mask = (arr[:, :, 0] > 200) & (arr[:, :, 1] > 200) & (arr[:, :, 2] > 200)
    text_rows = np.where(white_mask.any(axis=1))[0]

    assert len(text_rows) > 0, "No white text pixels found on cover"

    # Find distinct text clusters (title row range and author row range)
    # There should be a gap between title and author rows
    row_diffs = np.diff(text_rows)
    gaps = np.where(row_diffs > 5)[0]  # gap > 5px between text clusters

    assert len(gaps) >= 1, (
        "Title and author text rows have no gap between them — they are overlapping. "
        "render_cover() author_margin calculation is wrong."
    )

    # Additionally: both text regions must be in the bottom half of the page
    assert text_rows[0] > 1275 // 2, "Text should be in the bottom half of the cover"


def test_text_only_page_level_text_align_justify_is_applied(cfg_draft):
    """page-level text_align must be passed down to paragraphs in render_text_only.

    When text_align='justify' is set at the page level (not inside a paragraph),
    justified text must produce different pixel output than left-aligned text.
    The bug: para.get("text_align") ignores the page-level key, always returning
    None, so justify is never applied.
    """
    import numpy as np

    c = Composer(cfg_draft)

    # text_box_width=0.55 forces the sentence onto 2 lines at font_size=30 on a
    # 1275 px canvas, so the first (non-last) line is spread by justify but not
    # by left — making the two renders pixel-distinct.
    long_line = "The quick brown fox jumps over the lazy dog and runs away fast"

    def make_page(align):
        return {
            "background_color": [255, 255, 255],
            "vertical_align": "top",
            "margin": 60,
            "text_align": align,  # page-level — NOT inside paragraphs
            "paragraphs": [
                {
                    "text": long_line,
                    "font_size": 30,
                    "text_color": [0, 0, 0],
                    "text_box_width": 0.55,
                    # deliberately NO text_align key here
                }
            ],
        }

    justify_img = c.render_text_only(make_page("justify"))
    left_img = c.render_text_only(make_page("left"))

    # Justified text must differ visibly from left-aligned text.
    # (For a single short line that fits on one line they'd be identical,
    # so the long_line above is chosen to wrap and produce intermediate lines
    # that justify spreads out.)
    assert justify_img.tobytes() != left_img.tobytes(), (
        "page-level text_align='justify' produced the same image as 'left'; "
        "the page-level text_align is not being passed to _render_text_at_y."
    )


# ---------------------------------------------------------------------------
# preserve_spaces propagation through render methods
# ---------------------------------------------------------------------------


def test_render_image_with_text_respects_preserve_spaces(tmp_path, cfg_draft):
    """render_image_with_text must pass preserve_spaces=True to _render_text_overlay
    when the page dict has preserve_spaces=True.

    Text with multiple spaces between words (e.g. 'word   word') must render
    differently with preserve_spaces=True than without it, because _wrap_text
    collapses multi-spaces when preserve_spaces=False.
    """
    img_path = tmp_path / "bg.png"
    Image.new("RGB", (1275, 1275), (50, 50, 50)).save(img_path)
    c = Composer(cfg_draft)

    text_with_spaces = "word   word   word   word   word   word"

    page_without = {
        "image": str(img_path),
        "text": text_with_spaces,
        "font_size": 36,
        "text_color": [255, 255, 255],
        "text_opacity": 1.0,
        "text_position": "center",
        "text_margin": 40,
        "text_box_width": 0.75,
    }
    page_with = {**page_without, "preserve_spaces": True}

    img_without = c.render_image_with_text(page_without)
    img_with = c.render_image_with_text(page_with)

    assert img_without.tobytes() != img_with.tobytes(), (
        "render_image_with_text produced identical output with and without "
        "preserve_spaces=True; the flag is not being passed to _render_text_overlay."
    )


def test_render_text_only_plain_text_respects_preserve_spaces(cfg_draft):
    """render_text_only (plain 'text' branch, no paragraphs) must pass
    preserve_spaces=True to _render_text_overlay when preserve_spaces is set on
    the page dict.
    """
    c = Composer(cfg_draft)

    text_with_spaces = "word   word   word   word   word   word"

    page_without = {
        "text": text_with_spaces,
        "font_size": 36,
        "text_color": [40, 30, 20],
        "background_color": [245, 240, 230],
        "vertical_align": "center",
        "margin": 60,
    }
    page_with = {**page_without, "preserve_spaces": True}

    img_without = c.render_text_only(page_without)
    img_with = c.render_text_only(page_with)

    assert img_without.tobytes() != img_with.tobytes(), (
        "render_text_only (plain text branch) produced identical output with and "
        "without preserve_spaces=True; the flag is not being passed to _render_text_overlay."
    )


def test_render_spread_respects_preserve_spaces(tmp_path, cfg_draft):
    """render_spread must pass preserve_spaces=True to _render_text_overlay
    when the page dict has preserve_spaces=True.
    """
    # spread image: double-wide
    img_path = tmp_path / "spread.png"
    Image.new("RGB", (2550, 1275), (30, 30, 30)).save(img_path)
    c = Composer(cfg_draft)

    text_with_spaces = "word   word   word   word   word   word"

    page_without = {
        "image": str(img_path),
        "text": text_with_spaces,
        "font_size": 36,
        "text_color": [255, 255, 255],
        "text_opacity": 1.0,
        "text_position": "center",
        "text_margin": 40,
    }
    page_with = {**page_without, "preserve_spaces": True}

    left_without, right_without = c.render_spread(page_without)
    left_with, right_with = c.render_spread(page_with)

    combined_without = left_without.tobytes() + right_without.tobytes()
    combined_with = left_with.tobytes() + right_with.tobytes()

    assert combined_without != combined_with, (
        "render_spread produced identical output with and without "
        "preserve_spaces=True; the flag is not being passed to _render_text_overlay."
    )
