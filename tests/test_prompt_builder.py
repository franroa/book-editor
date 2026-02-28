import pytest
from prompt_builder import build_prompt, PromptError


BASE_CONFIG = {
    "image_style": "soft watercolor children book illustration",
    "negative_prompt": "text, watermark",
    "characters": {
        "juan-jose": {"trigger_word": "juanjose_boy", "description": "A boy"},
        "sonic": {"trigger_word": "sonic_hedgehog", "description": "A hedgehog"},
    },
}


def test_build_prompt_includes_image_style():
    page = {"type": "image_only", "image_prompt": "A forest at dawn"}
    result = build_prompt(page, BASE_CONFIG)
    assert "soft watercolor children book illustration" in result


def test_build_prompt_includes_page_prompt():
    page = {"type": "image_only", "image_prompt": "A forest at dawn"}
    result = build_prompt(page, BASE_CONFIG)
    assert "A forest at dawn" in result


def test_build_prompt_includes_trigger_words_for_referenced_characters():
    page = {
        "type": "image_only",
        "image_prompt": "Two friends running",
        "characters": ["juan-jose", "sonic"],
    }
    result = build_prompt(page, BASE_CONFIG)
    assert "juanjose_boy" in result
    assert "sonic_hedgehog" in result


def test_build_prompt_no_trigger_word_when_no_characters():
    page = {"type": "image_only", "image_prompt": "A landscape"}
    result = build_prompt(page, BASE_CONFIG)
    assert "juanjose_boy" not in result
    assert "sonic_hedgehog" not in result


def test_build_prompt_raises_for_unknown_character():
    page = {
        "type": "image_only",
        "image_prompt": "A scene",
        "characters": ["unknown-char"],
    }
    with pytest.raises(PromptError, match="unknown-char"):
        build_prompt(page, BASE_CONFIG)


def test_build_prompt_raises_when_no_image_prompt():
    page = {"type": "image_only"}
    with pytest.raises(PromptError, match="image_prompt"):
        build_prompt(page, BASE_CONFIG)


def test_build_prompt_style_comes_before_page_prompt():
    page = {"type": "image_only", "image_prompt": "A river"}
    result = build_prompt(page, BASE_CONFIG)
    style_pos = result.index("soft watercolor")
    page_pos = result.index("A river")
    assert style_pos < page_pos
