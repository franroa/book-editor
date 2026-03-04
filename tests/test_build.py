import copy
import pytest
import yaml
from pathlib import Path
from build import (
    validate_book,
    BuildError,
    apply_global_defaults,
    apply_space_between_words,
    apply_space_between_words_to_book,
    make_page_config,
)


def test_validate_missing_front_cover():
    book = {"pages": [{"type": "image_only", "image": "images/p.tif"}]}
    with pytest.raises(BuildError, match="front cover"):
        validate_book(book, check_files=False)


def test_validate_invalid_page_type():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {"type": "unicorn", "image": "images/p.tif"},
        ]
    }
    with pytest.raises(BuildError, match="Unknown page type"):
        validate_book(book, check_files=False)


def test_validate_opacity_out_of_range():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {
                "type": "image_with_text",
                "image": "images/p.tif",
                "text": "hi",
                "text_opacity": 1.5,
            },
        ]
    }
    with pytest.raises(BuildError, match="text_opacity"):
        validate_book(book, check_files=False)


def test_validate_color_out_of_range():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {
                "type": "image_with_text",
                "image": "images/p.tif",
                "text": "hi",
                "text_color": [300, 0, 0],
            },
        ]
    }
    with pytest.raises(BuildError, match="text_color"):
        validate_book(book, check_files=False)


def test_validate_valid_book_passes():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {"type": "image_only", "image": "images/p.tif"},
        ]
    }
    # Should not raise
    validate_book(book, check_files=False)


def test_validate_book_accepts_valid_text_align():
    for align in ("left", "center", "right", "justify"):
        book = {
            "pages": [
                {"type": "cover", "side": "front", "image": "images/c.tif"},
                {"type": "text_only", "text": "Hello", "text_align": align},
            ]
        }
        # Should not raise
        validate_book(book, check_files=False)


def test_validate_book_rejects_invalid_text_align():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {
                "type": "text_only",
                "text": "Hello",
                "text_align": "justified",  # typo — should be "justify"
            },
        ]
    }
    with pytest.raises(BuildError, match="text_align"):
        validate_book(book, check_files=False)


def test_validate_book_accepts_valid_vertical_align():
    for align in ("top", "center", "bottom"):
        book = {
            "pages": [
                {"type": "cover", "side": "front", "image": "images/c.tif"},
                {"type": "text_only", "text": "Hello", "vertical_align": align},
            ]
        }
        # Should not raise
        validate_book(book, check_files=False)


def test_validate_book_rejects_invalid_vertical_align():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {
                "type": "text_only",
                "text": "Hello",
                "vertical_align": "middle",  # invalid — should be "center"
            },
        ]
    }
    with pytest.raises(BuildError, match="vertical_align"):
        validate_book(book, check_files=False)


# ---------------------------------------------------------------------------
# apply_global_defaults tests
# ---------------------------------------------------------------------------


def test_global_defaults_applied_to_matching_page_type():
    book = {
        "global": {"text_only": {"font": "fonts/Lora-Regular.ttf", "font_size": 20}},
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {"type": "text_only", "text": "Hello"},
        ],
    }
    result = apply_global_defaults(book)
    text_page = result["pages"][1]
    assert text_page["font"] == "fonts/Lora-Regular.ttf"
    assert text_page["font_size"] == 20


def test_page_properties_override_global_defaults():
    book = {
        "global": {"text_only": {"font": "fonts/Lora-Regular.ttf", "font_size": 20}},
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {"type": "text_only", "text": "Hello", "font_size": 36},
        ],
    }
    result = apply_global_defaults(book)
    text_page = result["pages"][1]
    assert text_page["font_size"] == 36
    assert text_page["font"] == "fonts/Lora-Regular.ttf"


def test_page_with_no_matching_global_type_is_unchanged():
    book = {
        "global": {"text_only": {"font": "fonts/Lora-Regular.ttf"}},
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {"type": "image_only", "image": "images/p.tif"},
        ],
    }
    result = apply_global_defaults(book)
    image_page = result["pages"][1]
    assert "font" not in image_page
    assert image_page == {"type": "image_only", "image": "images/p.tif"}


def test_global_key_with_hyphen_matches_page_type_with_underscore():
    book = {
        "global": {"text-only": {"font": "fonts/Lora-Bold.ttf"}},
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {"type": "text_only", "text": "Hello"},
        ],
    }
    result = apply_global_defaults(book)
    text_page = result["pages"][1]
    assert text_page["font"] == "fonts/Lora-Bold.ttf"


def test_apply_global_defaults_does_not_mutate_original_book():
    book = {
        "global": {"text_only": {"font": "fonts/Lora-Regular.ttf"}},
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {"type": "text_only", "text": "Hello"},
        ],
    }
    original = copy.deepcopy(book)
    apply_global_defaults(book)
    assert book == original


def test_apply_global_defaults_with_no_global_section_is_noop():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "images/c.tif"},
            {"type": "text_only", "text": "Hello"},
        ]
    }
    result = apply_global_defaults(book)
    assert result["pages"][1] == {"type": "text_only", "text": "Hello"}


# ---------------------------------------------------------------------------
# apply_space_between_words tests
# ---------------------------------------------------------------------------


def test_space_between_words_replaces_single_spaces():
    assert apply_space_between_words("Hello world", 3) == "Hello   world"


def test_space_between_words_n1_is_noop():
    assert apply_space_between_words("Hello world", 1) == "Hello world"


def test_space_between_words_does_not_affect_space_after_comma():
    assert apply_space_between_words("Hello, world", 3) == "Hello,   world"


def test_space_between_words_does_not_affect_space_after_period():
    # period is not \w so the space after it is not matched
    assert apply_space_between_words("End. Start again", 3) == "End. Start   again"


def test_space_between_words_multiple_word_gaps():
    result = apply_space_between_words("one two three", 2)
    assert result == "one  two  three"


def test_space_between_words_empty_string():
    assert apply_space_between_words("", 3) == ""


# ---------------------------------------------------------------------------
# apply_space_between_words_to_book tests
# ---------------------------------------------------------------------------


def test_space_between_words_transforms_top_level_text():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {
                "type": "image_with_text",
                "image": "p.tif",
                "text": "Hello world",
                "space_between_words": 3,
            },
        ]
    }
    result = apply_space_between_words_to_book(book)
    assert result["pages"][1]["text"] == "Hello   world"


def test_space_between_words_transforms_paragraph_text():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {
                "type": "text_only",
                "space_between_words": 2,
                "paragraphs": [
                    {"text": "one two"},
                    {"text": "three four"},
                ],
            },
        ]
    }
    result = apply_space_between_words_to_book(book)
    paras = result["pages"][1]["paragraphs"]
    assert paras[0]["text"] == "one  two"
    assert paras[1]["text"] == "three  four"


def test_space_between_words_skips_pages_without_property():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {"type": "image_with_text", "image": "p.tif", "text": "Hello world"},
        ]
    }
    result = apply_space_between_words_to_book(book)
    assert result["pages"][1]["text"] == "Hello world"


def test_space_between_words_to_book_does_not_mutate_original():
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {
                "type": "image_with_text",
                "image": "p.tif",
                "text": "Hello world",
                "space_between_words": 3,
            },
        ]
    }
    original = copy.deepcopy(book)
    apply_space_between_words_to_book(book)
    assert book == original


# ---------------------------------------------------------------------------
# preserve_spaces propagation tests
# ---------------------------------------------------------------------------


def test_space_between_words_sets_preserve_spaces_on_page():
    """Pages with space_between_words must have preserve_spaces=True so the
    renderer does not collapse the expanded spaces back to one."""
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {
                "type": "image_with_text",
                "image": "p.tif",
                "text": "Hello world",
                "space_between_words": 3,
            },
        ]
    }
    result = apply_space_between_words_to_book(book)
    assert result["pages"][1]["preserve_spaces"] is True


def test_space_between_words_sets_preserve_spaces_on_each_paragraph():
    """Each paragraph dict inside a page with space_between_words must also
    have preserve_spaces=True."""
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {
                "type": "text_only",
                "space_between_words": 2,
                "paragraphs": [
                    {"text": "one two"},
                    {"text": "three four"},
                ],
            },
        ]
    }
    result = apply_space_between_words_to_book(book)
    paras = result["pages"][1]["paragraphs"]
    assert paras[0].get("preserve_spaces") is True
    assert paras[1].get("preserve_spaces") is True


def test_pages_without_space_between_words_do_not_get_preserve_spaces():
    """Pages that don't use space_between_words must NOT have preserve_spaces
    injected — that would change rendering behavior unintentionally."""
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {"type": "image_with_text", "image": "p.tif", "text": "Hello world"},
        ]
    }
    result = apply_space_between_words_to_book(book)
    assert "preserve_spaces" not in result["pages"][1]


# ---------------------------------------------------------------------------
# per-paragraph space_between_words tests
# ---------------------------------------------------------------------------


def test_per_paragraph_space_between_words_expands_text():
    """space_between_words on an individual paragraph dict must expand that
    paragraph's text, even when the page has no space_between_words key."""
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {
                "type": "text_only",
                "paragraphs": [
                    {"text": "Hello world", "space_between_words": 3},
                    {"text": "no change"},
                ],
            },
        ]
    }
    result = apply_space_between_words_to_book(book)
    paras = result["pages"][1]["paragraphs"]
    assert paras[0]["text"] == "Hello   world"
    assert paras[1]["text"] == "no change"


def test_per_paragraph_space_between_words_sets_preserve_spaces():
    """A paragraph with space_between_words must have preserve_spaces=True."""
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {
                "type": "text_only",
                "paragraphs": [
                    {"text": "Hello world", "space_between_words": 3},
                    {"text": "no change"},
                ],
            },
        ]
    }
    result = apply_space_between_words_to_book(book)
    paras = result["pages"][1]["paragraphs"]
    assert paras[0].get("preserve_spaces") is True
    assert "preserve_spaces" not in paras[1]


def test_per_paragraph_space_between_words_overrides_page_level():
    """A paragraph-level space_between_words must take precedence over the
    page-level value when both are present."""
    book = {
        "pages": [
            {"type": "cover", "side": "front", "image": "c.tif"},
            {
                "type": "text_only",
                "space_between_words": 2,
                "paragraphs": [
                    {"text": "Hello world", "space_between_words": 5},
                ],
            },
        ]
    }
    result = apply_space_between_words_to_book(book)
    para = result["pages"][1]["paragraphs"][0]
    assert para["text"] == "Hello     world"  # 5 spaces, not 2


# ---------------------------------------------------------------------------
# make_page_config tests
# ---------------------------------------------------------------------------


_TEST_W = 400  # Deliberately non-magic: not 612, 595, or 842
_TEST_H = 500  # Deliberately non-magic: not 612, 595, or 842


def test_config_passes_width_pt_to_page_config():
    cfg = {
        "page": {"width_pt": _TEST_W, "height_pt": _TEST_H},
        "draft": {"dpi": 150, "colorspace": "sRGB"},
        "final": {"dpi": 300, "colorspace": "CMYK", "icc_profile": None},
        "defaults": {"font": "fonts/Lora-Regular.ttf"},
    }
    pc = make_page_config(cfg, "draft")
    assert pc.width_pt == float(_TEST_W)
    assert pc.height_pt == float(_TEST_H)


def test_config_defaults_width_height_when_missing():
    cfg = {
        "page": {},
        "draft": {"dpi": 150, "colorspace": "sRGB"},
        "final": {"dpi": 300, "colorspace": "CMYK", "icc_profile": None},
        "defaults": {"font": "fonts/Lora-Regular.ttf"},
    }
    pc = make_page_config(cfg, "draft")
    # 612.0 is intentional: testing that PageConfig uses 612pt as its default
    # when width_pt/height_pt are absent from config (8.5" × 72 dpi/in = 612pt).
    assert pc.width_pt == 612.0
    assert pc.height_pt == 612.0


def test_config_defaults_when_page_section_missing():
    cfg = {
        "draft": {"dpi": 150, "colorspace": "sRGB"},
        "final": {"dpi": 300, "colorspace": "CMYK", "icc_profile": None},
        "defaults": {"font": "fonts/Lora-Regular.ttf"},
    }
    pc = make_page_config(cfg, "draft")
    # 612.0 is intentional: testing that PageConfig uses 612pt as its default
    # when the entire page section is absent from config.
    assert pc.width_pt == 612.0
    assert pc.height_pt == 612.0
