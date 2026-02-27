import pytest
import yaml
from pathlib import Path
from build import validate_book, BuildError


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
