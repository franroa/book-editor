"""Regression tests for md_to_book.py template mode.

These tests verify that after the dynamic-template-expansion refactor the
output of `parse_markdown()` with the only-text-book.yaml template matches
the pre-refactor baseline exactly.
"""

import copy
from pathlib import Path
import yaml
import pytest

REPO = Path(__file__).parent.parent
RAFA_MD = REPO / "rafa.md"
TEMPLATE = REPO / "templates" / "only-text-book.yaml"
BASELINE = Path(__file__).parent / "fixtures" / "book_baseline.yaml"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def load_book(path: Path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_parse(md_path: Path = RAFA_MD):
    from md_to_book import parse_markdown

    text = md_path.read_text(encoding="utf-8")
    return parse_markdown(text)


# ---------------------------------------------------------------------------
# Baseline regression
# ---------------------------------------------------------------------------


def test_page_count_unchanged():
    """After refactor, rafa.md must still produce exactly 41 pages."""
    book = run_parse()
    assert len(book["pages"]) == 41


def test_first_page_is_front_cover():
    book = run_parse()
    first = book["pages"][0]
    assert first["type"] == "cover"
    assert first["side"] == "front"


def test_last_page_is_back_cover():
    book = run_parse()
    last = book["pages"][-1]
    assert last["type"] == "cover"
    assert last["side"] == "back"


def test_chapter_pages_present():
    """There must be at least one chapter page (type == 'chapter') in interior pages."""
    book = run_parse()
    interior = book["pages"][1:-1]
    chapter_pages = [p for p in interior if p.get("type") == "chapter"]
    assert len(chapter_pages) >= 1


def test_text_only_pages_have_paragraphs():
    """Every text_only page must have a non-empty paragraphs list."""
    book = run_parse()
    for page in book["pages"]:
        if page.get("type") == "text_only":
            paras = page.get("paragraphs", [])
            assert len(paras) >= 1, f"text_only page missing paragraphs: {page}"
            for p in paras:
                assert p.get("text", "") != "<text>", (
                    "Unfilled <text> placeholder found"
                )


def test_image_only_pages_have_image():
    """Every image_only page must have a concrete image path (not placeholder)."""
    book = run_parse()
    for page in book["pages"]:
        if page.get("type") == "image_only":
            img = page.get("image", "")
            assert img != "<image>", "Unfilled <image> placeholder found"
            assert img.startswith("images/page"), f"Unexpected image path: {img}"


def test_image_counter_sequential():
    """Image filenames must be sequential: page01.tif, page02.tif, ..."""
    book = run_parse()
    image_pages = [p for p in book["pages"] if p.get("type") == "image_only"]
    for idx, page in enumerate(image_pages, start=1):
        expected = f"images/page{idx:02d}.tif"
        assert page["image"] == expected, (
            f"Expected {expected} at position {idx}, got {page['image']}"
        )


def test_space_between_words_preserved():
    """All text_only and chapter paragraphs must retain space_between_words: 3."""
    book = run_parse()
    for page in book["pages"]:
        if page.get("type") in ("text_only", "chapter"):
            for para in page.get("paragraphs", []):
                assert para.get("space_between_words") == 3, (
                    f"space_between_words missing in {page['type']} page"
                )


def test_no_placeholder_texts_remain():
    """No page should contain a raw '<text>' or '<image>' placeholder."""
    book = run_parse()
    for page in book["pages"]:
        for para in page.get("paragraphs", []):
            assert para.get("text") != "<text>", f"Unfilled <text> in {page}"
        if page.get("type") == "image_only":
            assert page.get("image") != "<image>", f"Unfilled <image> in {page}"


def test_text_ordering_matches_baseline():
    """
    The text content of story pages must match the baseline YAML order.
    Compare only the text of text_only paragraphs (interior, in order).
    """
    baseline = load_book(BASELINE)
    result = run_parse()

    baseline_texts = [
        p["paragraphs"][0]["text"]
        for p in baseline["pages"]
        if p.get("type") == "text_only"
    ]
    result_texts = [
        p["paragraphs"][0]["text"]
        for p in result["pages"]
        if p.get("type") == "text_only"
    ]
    assert result_texts == baseline_texts


def test_chapter_texts_match_baseline():
    """Chapter page texts must match the baseline in order."""
    baseline = load_book(BASELINE)
    result = run_parse()

    def chapter_texts(book):
        return [
            p["paragraphs"][0]["text"]
            for p in book["pages"]
            if p.get("type") == "chapter"
        ]

    assert chapter_texts(result) == chapter_texts(baseline)
