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


def test_font_size_occupies_same_fraction_of_page_at_draft_and_final_dpi():
    """Font size from book.yaml must occupy the same visual fraction of the page
    at both draft DPI (150) and final DPI (300).

    The bug: font_size values (in logical points calibrated to 150 DPI) are passed
    raw to ImageFont.truetype(), so at 300 DPI the font is half the visual size.

    Strategy: render a text_only page at both DPIs with the same font_size.
    Measure the height of the rendered text in pixels, divide by canvas height to
    get a fraction. The fractions must be equal (within tolerance).
    """
    import numpy as np

    font_size = 80  # logical size calibrated to draft DPI

    def render_and_measure(dpi):
        cfg = PageConfig(dpi=dpi, bleed=False, colorspace="sRGB")
        c = Composer(cfg)
        page = {
            "text": "ABC",
            "font_size": font_size,
            "text_color": [0, 0, 0],
            "background_color": [255, 255, 255],
            "text_align": "center",
            "vertical_align": "center",
            "margin": 0,
        }
        img = c.render_text_only(page)
        arr = np.array(img)
        # find rows with dark (text) pixels
        dark_mask = arr[:, :, 0] < 128
        text_rows = np.where(dark_mask.any(axis=1))[0]
        assert len(text_rows) > 0, f"No text pixels found at DPI={dpi}"
        text_height_px = int(text_rows[-1]) - int(text_rows[0]) + 1
        canvas_height = img.size[1]
        return text_height_px / canvas_height

    fraction_draft = render_and_measure(150)
    fraction_final = render_and_measure(300)

    tolerance = 0.02  # 2 percentage points
    assert abs(fraction_draft - fraction_final) <= tolerance, (
        f"Font occupies {fraction_draft:.3f} of page height at 150 DPI "
        f"but {fraction_final:.3f} at 300 DPI (diff={abs(fraction_draft - fraction_final):.3f}, "
        f"tolerance={tolerance}). "
        f"font_size is not being scaled by DPI in Composer."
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


# ---------------------------------------------------------------------------
# chapter page type
# ---------------------------------------------------------------------------


def test_render_chapter_returns_pil_image(cfg_draft):
    """render_chapter() must return a PIL Image of the correct canvas size."""
    c = Composer(cfg_draft)
    page = {
        "type": "chapter",
        "paragraphs": [{"text": "1. El Comienzo de la Aventura"}],
    }
    result = c.render_chapter(page)
    assert isinstance(result, Image.Image)
    assert result.size == (1275, 1275)


def test_render_chapter_uses_large_font_by_default(cfg_draft):
    """Chapter pages should use a larger default font (36pt) than text_only (24pt),
    producing visibly larger text pixels."""
    c = Composer(cfg_draft)

    chapter_page = {
        "type": "chapter",
        "paragraphs": [{"text": "Chapter Title", "text_color": [0, 0, 0]}],
        "background_color": [255, 255, 255],
    }
    text_only_page = {
        "type": "text_only",
        "paragraphs": [{"text": "Chapter Title", "text_color": [0, 0, 0]}],
        "background_color": [255, 255, 255],
    }

    chapter_img = c.render_chapter(chapter_page)
    text_only_img = c.render_text_only(text_only_page)

    # Larger font → more dark pixels on white background
    import numpy as np

    chapter_arr = np.array(chapter_img)
    text_arr = np.array(text_only_img)
    chapter_dark = (chapter_arr.mean(axis=2) < 128).sum()
    text_dark = (text_arr.mean(axis=2) < 128).sum()

    assert chapter_dark > text_dark, (
        f"render_chapter dark pixels ({chapter_dark}) should exceed "
        f"render_text_only dark pixels ({text_dark}) — default font size too small"
    )


def test_render_page_dispatches_chapter_type(cfg_draft):
    """render_page() with type='chapter' must not raise and must return a PIL Image."""
    c = Composer(cfg_draft)
    page = {
        "type": "chapter",
        "paragraphs": [{"text": "Capítulo 1"}],
    }
    result = c.render_page(page)
    assert isinstance(result, Image.Image)


def test_chapter_type_accepted_by_build_validation():
    """build.py must accept 'chapter' as a valid page type without raising BuildError."""
    from build import validate_book, BuildError

    book = {
        "pages": [
            {"type": "chapter", "paragraphs": [{"text": "Capítulo 1"}]},
        ]
    }
    # Should not raise
    try:
        validate_book(book)
    except BuildError as e:
        # Only fail if the error is about unknown type — missing images are OK
        if "Unknown page type" in str(e) or "chapter" in str(e):
            raise AssertionError(f"validate_book rejected 'chapter' type: {e}") from e


# ---------------------------------------------------------------------------
# render_guides feature
# ---------------------------------------------------------------------------


def test_render_guides_draws_dark_horizontal_lines(cfg_draft):
    """render_guides=True must draw dark horizontal lines spanning the full
    page width using ImageDraw (Séyès-style grid), not a font layer.

    We render a single-line paragraph on a white background using Lora-Regular
    (a standard TTF visible in Pillow).  The guides image must contain at least
    one row where the darkest pixel across the full page width is below the dark
    threshold — i.e. a continuous dark horizontal line — whereas the base image
    (same paragraph, no guides) must have no such full-width dark row.

    This tests that _render_guides_lines() draws real ImageDraw lines in B&W,
    not that a pink font layer was applied.
    """
    import numpy as np

    c = Composer(cfg_draft)
    font_size = 60
    page_w_px = c.page_px[0]

    def make_page(render_guides: bool) -> dict:
        para = {
            "text": "abc",
            "font": "fonts/Lora-Regular.ttf",
            "font_size": font_size,
            "text_color": [0, 0, 0],
            "text_position": "center",
            "text_box_width": 0.8,
        }
        if render_guides:
            para["render_guides"] = True
        return {
            "type": "text_only",
            "background_color": [255, 255, 255],
            "paragraphs": [para],
        }

    img_base = c.render_text_only(make_page(render_guides=False))
    img_guides = c.render_text_only(make_page(render_guides=True))

    arr_base = np.array(img_base.convert("L"))  # greyscale: white=255, dark=0
    arr_guides = np.array(img_guides.convert("L"))

    # A "full-width dark row" = a row where at least 80% of columns are dark (<64)
    dark_threshold = 64
    coverage_threshold = 0.80

    def count_full_width_dark_rows(arr):
        dark_cols_per_row = (arr < dark_threshold).sum(axis=1)
        return int((dark_cols_per_row > page_w_px * coverage_threshold).sum())

    base_rows = count_full_width_dark_rows(arr_base)
    guides_rows = count_full_width_dark_rows(arr_guides)

    assert guides_rows > base_rows, (
        f"render_guides=True should add full-width dark horizontal guide lines "
        f"(base full-width-dark-rows={base_rows}, guides={guides_rows}). "
        f"Expected ImageDraw lines, not a font layer."
    )


def test_render_guides_uses_double_line_spacing(cfg_draft):
    """Paragraphs with render_guides=True must use 2× line spacing (font_size * 2)
    so the BorelGuides grid aligns correctly between text lines.

    We render a two-line paragraph once with render_guides=True and once without,
    both on a white background with dark text, using Lora-Regular (a standard TTF
    that renders visible ink in Pillow — unlike Borel which is a COLR font and
    renders as invisible outlines).  We find the start of each text band using
    per-row minimum pixel value (< 128) and verify the gap between line 1 and
    line 2 is larger when render_guides=True (double spacing).
    """
    import numpy as np

    font_size = 60  # 2× = 120 vs normal 60+10=70 → clearly detectable difference

    def make_page(render_guides: bool) -> dict:
        para = {
            "text": "abc\ndef",
            # Use Lora (standard TTF) so Pillow renders visible dark pixels.
            # Borel-Regular is a COLR colour font that Pillow cannot rasterise.
            "font": "fonts/Lora-Regular.ttf",
            "font_size": font_size,
            "text_color": [0, 0, 0],
            "text_position": "center",
            "text_box_width": 0.9,
        }
        if render_guides:
            para["render_guides"] = True
        return {
            "type": "text_only",
            "background_color": [255, 255, 255],
            "paragraphs": [para],
        }

    c = Composer(cfg_draft)
    img_normal = c.render_text_only(make_page(render_guides=False))
    img_guides = c.render_text_only(make_page(render_guides=True))

    def line_spacing_px(img: Image.Image) -> int:
        """Return the pixel distance between the start of line 1 and start of line 2.

        Uses the per-row minimum pixel value (< 128) to detect ink bands — this
        works even when ink is sparse because any dark pixel in a row flags it.

        Guide lines (drawn by _render_guides_lines) are full-width horizontal
        rules; they appear as rows where nearly ALL columns are dark.  We exclude
        those rows so the band detector only sees actual text ink.
        """
        arr = np.array(img.convert("L"))  # greyscale, white=255 black=0
        row_min = arr.min(axis=1)  # darkest pixel in each row
        page_w = arr.shape[1]

        # A "guide line row" has >= 80 % of its columns dark (< 128).
        # Text rows have ink only under glyph strokes — far fewer columns.
        dark_cols_per_row = (arr < 128).sum(axis=1)
        is_guide_row = dark_cols_per_row > page_w * 0.80

        bands = []
        in_band = False
        for y, (m, guide) in enumerate(zip(row_min, is_guide_row)):
            if guide:
                # Reset band state so guide lines don't glue text bands together
                in_band = False
                continue
            if m < 128 and not in_band:
                in_band = True
                bands.append(y)
            elif m >= 128 and in_band:
                in_band = False

        assert len(bands) >= 2, (
            f"Expected at least 2 lines of dark pixels, found {len(bands)}. "
            f"row_min range: {row_min.min()}–{row_min.max()}"
        )
        return bands[1] - bands[0]

    spacing_normal = line_spacing_px(img_normal)
    spacing_guides = line_spacing_px(img_guides)

    # With double spacing the gap must be meaningfully larger.
    # font_size * 2 = 120 vs font_size + max(4, 10) = 70 → expect at least 1.3×
    assert spacing_guides > spacing_normal * 1.3, (
        f"render_guides=True should use double line spacing "
        f"(normal={spacing_normal}px, guides={spacing_guides}px at font_size={font_size})"
    )


# ---------------------------------------------------------------------------
# Tests for width_pt / height_pt in PageConfig
# ---------------------------------------------------------------------------

from composer import _page_px, _canvas_px

_TEST_W = 400.0  # Deliberately non-magic: not 612, 595, or 842
_TEST_H = 500.0  # Deliberately non-magic: not 612, 595, or 842


def test_page_px_uses_config_width_height():
    """Non-square dimensions are reflected in _page_px output."""
    cfg = PageConfig(dpi=150, bleed=False, width_pt=_TEST_W, height_pt=_TEST_H)
    w, h = _page_px(cfg)
    assert w == round(_TEST_W / 72 * 150)
    assert h == round(_TEST_H / 72 * 150)


def test_page_px_square_default():
    """Default width_pt=height_pt=612.0 (8.5" square) gives 1275×1275 at 150 dpi.

    612.0 here is intentional: this test verifies the PageConfig default value.
    """
    cfg = PageConfig(dpi=150, bleed=False)
    assert _page_px(cfg) == (
        1275,
        1275,
    )  # 612.0 is the PageConfig default — testing the default


def test_canvas_px_adds_bleed():
    """canvas_px is larger than page_px by exactly 2*bleed_px on each axis."""
    cfg = PageConfig(dpi=150, bleed=True, width_pt=_TEST_W, height_pt=_TEST_H)
    pw, ph = _page_px(cfg)
    cw, ch = _canvas_px(cfg)
    bleed_px = round(3.0 / 25.4 * 150)
    assert cw == pw + 2 * bleed_px
    assert ch == ph + 2 * bleed_px
