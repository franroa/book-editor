"""prompt_builder.py — assemble image generation prompts from book.yaml page dicts."""

from __future__ import annotations

from typing import Any, Dict, List


class PromptError(Exception):
    pass


def build_prompt(page: Dict[str, Any], config: Dict[str, Any]) -> str:
    """Build the full positive prompt for a page.

    Format: "<image_style>, <image_prompt>, <trigger_word1>, <trigger_word2>"

    Args:
        page: A single page dict from book.yaml (may have 'image_prompt' and 'characters').
        config: The loaded config dict (must have 'image_style' and 'characters').

    Returns:
        The assembled prompt string.

    Raises:
        PromptError: if 'image_prompt' is missing from the page, or a referenced
                     character is not defined in config.
    """
    if "image_prompt" not in page:
        raise PromptError(
            f"Page is missing 'image_prompt'. Add it to book.yaml for this page."
        )

    parts: List[str] = [config["image_style"].strip()]
    parts.append(page["image_prompt"].strip())

    char_names: List[str] = page.get("characters", [])
    known_chars = config.get("characters", {})

    for char_name in char_names:
        if char_name not in known_chars:
            raise PromptError(
                f"Character '{char_name}' referenced in page is not defined in config.yaml"
            )
        trigger = known_chars[char_name]["trigger_word"]
        parts.append(trigger)

    return ", ".join(parts)
