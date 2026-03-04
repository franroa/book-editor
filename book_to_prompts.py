"""book_to_prompts.py — Generate image prompts from book.yaml into image_gen.yaml.

Pipeline: book.yaml → book_to_prompts.py → image_gen.yaml

Usage:
    python book_to_prompts.py                   # regenerate all pages without manual_prompt
    python book_to_prompts.py --page=page01     # regenerate only page01 (ignores manual_prompt)
    python book_to_prompts.py --override        # regenerate ALL pages unconditionally
    python book_to_prompts.py --book other.yaml --image-gen other_gen.yaml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from config_loader import load_config
from prompt_generator import PromptGeneratorError, generate_image_prompt
from generate_images import get_trained_characters

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Sections in image_gen.yaml that are preserved unchanged
PRESERVED_SECTIONS = {
    "comfyui",
    "defaults",
    "style_prompt",
    "negative_prompt",
    "output",
    "models",
}

# Page types that have an image field (and therefore get a prompt)
IMAGE_PAGE_TYPES = {"image_only", "image_with_text", "spread", "cover"}

# Page types with no image (skipped)
NO_IMAGE_PAGE_TYPES = {"text_only", "chapter"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_character_trigger_words(config: dict) -> dict[str, str]:
    """Return dict of character_name -> trigger_word from trained LoRAs."""
    # Get trained characters from models directory
    trained = get_trained_characters("models")
    if not trained:
        return {}

    # Get trigger words from config
    chars_config = config.get("characters", {})
    trigger_words = {}
    for char_key, char_id in trained.items():
        # char_key is lowercase like "juanjose", match against config keys
        for cfg_key, cfg_val in chars_config.items():
            if cfg_key.lower().replace("-", "").replace("_", "") == char_key:
                if "trigger_word" in cfg_val:
                    trigger_words[char_id] = cfg_val["trigger_word"]
                break
    return trigger_words


def _detect_characters_in_text(text: str, trigger_words: dict[str, str]) -> list[str]:
    """Detect which characters appear in the text."""
    text_lower = text.lower()
    found = []
    for char_id in trigger_words.keys():
        # Use the trigger word or common variations to detect character
        char_lower = char_id.lower().replace(" ", "")
        if char_lower in text_lower:
            found.append(char_id)
    return found


def _page_id(image_path: str) -> str:
    """Derive a page ID from an image path.

    Examples:
        'images/cover.tif'   → 'cover'
        'images/page01.tif'  → 'page01'
        'images/back_cover.tif' → 'back_cover'
    """
    name = Path(image_path).stem  # strips directory and extension
    return name


def _page_text(entry: Dict[str, Any]) -> str:
    """Extract narrative text from a book.yaml page entry.

    Handles the different ways text can be stored across page types:
    - 'text_only': text is in paragraphs[*].text (joined)
    - 'image_with_text', 'spread', 'cover': text is in 'text' field
    - 'image_only': may have '_source_text'; otherwise no text
    """
    page_type = entry.get("type", "")

    if page_type == "text_only":
        paragraphs = entry.get("paragraphs", [])
        parts = [p.get("text", "") for p in paragraphs if p.get("text")]
        return "\n".join(parts)

    if page_type == "cover":
        parts: List[str] = []
        if entry.get("title"):
            parts.append(entry["title"])
        if entry.get("author"):
            parts.append(f"by {entry['author']}")
        return " ".join(parts)

    # image_with_text, spread
    return entry.get("text", "")


def _collect_image_pages(
    pages: List[Dict[str, Any]],
    text_only_pages: List[Dict[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    """Build a mapping of page_id → {entry, preceding_text}.

    For image_only pages (no direct text), we associate the text from the
    immediately preceding text_only page in the same format pair, or the
    chapter name, or a fallback.

    Returns:
        dict mapping page_id → {'entry': ..., 'text': ...}
    """
    result: Dict[str, Dict[str, Any]] = {}

    # Build a lookup of the last seen text/chapter preceding each page
    last_context = ""

    for entry in pages:
        page_type = entry.get("type", "")

        if page_type == "chapter":
            last_context = entry.get("text", "")
            continue

        if page_type in NO_IMAGE_PAGE_TYPES:
            # Capture text from text_only to use as context for following image_only
            candidate = _page_text(entry)
            if candidate:
                last_context = candidate
            continue

        if page_type not in IMAGE_PAGE_TYPES:
            continue

        image_field = entry.get("image")
        if not image_field:
            continue

        pid = _page_id(image_field)

        # Determine the text to send to the LLM
        direct_text = _page_text(entry)
        source_text = entry.get("_source_text", "")

        if direct_text:
            text_for_prompt = direct_text
        elif source_text:
            text_for_prompt = source_text
        elif last_context:
            text_for_prompt = last_context
        else:
            text_for_prompt = f"Illustration for {pid}"

        result[pid] = {"entry": entry, "text": text_for_prompt}

    return result


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------


def build_pages_block(
    book_data: Dict[str, Any],
    existing_pages: Dict[str, Any],
    config: Dict[str, Any],
    *,
    target_page: Optional[str] = None,
    override: bool = False,
) -> Dict[str, Any]:
    """Generate (or preserve) prompts for all image pages.

    Args:
        book_data: Parsed book.yaml content.
        existing_pages: Current pages block from image_gen.yaml (may be empty).
        config: Loaded config.yaml content.
        target_page: If set, only regenerate this page ID.
        override: If True, regenerate all pages unconditionally.

    Returns:
        New pages dict to write into image_gen.yaml.
    """
    # Get trigger words from trained character LoRAs
    trigger_words = _get_character_trigger_words(config)

    pages_list: List[Dict[str, Any]] = book_data.get("pages", [])
    image_page_map = _collect_image_pages(pages_list, [])

    new_pages: Dict[str, Any] = {}

    for pid, info in image_page_map.items():
        entry = info["entry"]
        text = info["text"]
        manual_prompt: Optional[str] = entry.get("manual_prompt")
        existing_entry: Dict[str, Any] = existing_pages.get(pid, {})

        # Determine whether to regenerate or preserve
        if target_page is not None:
            # --page mode: only regenerate the specified page
            should_generate = pid == target_page
        elif override:
            # --override: regenerate everything
            should_generate = True
        else:
            # Default: regenerate unless manual_prompt is set
            should_generate = manual_prompt is None

        if not should_generate:
            # Preserve the existing entry (or use manual_prompt as the prompt)
            if manual_prompt:
                # Carry manual_prompt as the prompt value
                preserved = dict(existing_entry)
                preserved["prompt"] = manual_prompt
                new_pages[pid] = preserved
            else:
                # Keep whatever is already in image_gen.yaml
                new_pages[pid] = dict(existing_entry)
            continue

        # Detect characters in the text and prepend trigger words
        detected_chars = _detect_characters_in_text(text, trigger_words)

        # Generate via LLM
        print(f"  Generating prompt for {pid!r}...", end=" ", flush=True)
        try:
            generated = generate_image_prompt(text, config)
            print("done")

            # Prepend trigger words for detected characters
            if detected_chars:
                triggers = [trigger_words[char_id] for char_id in detected_chars]
                trigger_prefix = ", ".join(triggers) + ", "
                generated = trigger_prefix + generated
                print(f"    → added triggers: {triggers}")
        except PromptGeneratorError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            # Fall back to existing prompt if available
            if existing_entry.get("prompt"):
                print(f"  Keeping existing prompt for {pid!r}.", file=sys.stderr)
                new_pages[pid] = dict(existing_entry)
            else:
                # Leave an empty stub so the file stays well-formed
                new_pages[pid] = {"prompt": f"[GENERATION FAILED: {exc}]"}
            continue

        # Merge: preserve any non-prompt keys from existing entry (e.g. width/height),
        # then set the new prompt.
        merged = dict(existing_entry)
        merged["prompt"] = generated
        new_pages[pid] = merged

    return new_pages


# ---------------------------------------------------------------------------
# I/O
# ---------------------------------------------------------------------------


def load_yaml(path: Path) -> Dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def write_yaml(path: Path, data: Dict[str, Any]) -> None:
    """Write data to a YAML file with block style, preserving unicode."""
    with path.open("w", encoding="utf-8") as f:
        yaml.dump(
            data,
            f,
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
        )


def merge_image_gen(
    existing: Dict[str, Any],
    new_pages: Dict[str, Any],
) -> Dict[str, Any]:
    """Reconstruct image_gen.yaml content, preserving all non-pages sections."""
    result: Dict[str, Any] = {}
    # First, copy all preserved sections in their original order
    for key in existing:
        if key in PRESERVED_SECTIONS:
            result[key] = existing[key]
    # Add any preserved sections that might be missing from existing
    # (shouldn't happen, but be safe)
    result["pages"] = new_pages
    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate image prompts from book.yaml into image_gen.yaml"
    )
    parser.add_argument(
        "--book",
        default="book.yaml",
        help="Path to book.yaml (default: book.yaml)",
    )
    parser.add_argument(
        "--image-gen",
        dest="image_gen",
        default="image_gen.yaml",
        help="Path to image_gen.yaml (default: image_gen.yaml)",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml (default: config.yaml)",
    )
    parser.add_argument(
        "--page",
        default=None,
        metavar="PAGE_ID",
        help="Regenerate only this page ID (e.g. page01), ignoring manual_prompt",
    )
    parser.add_argument(
        "--override",
        action="store_true",
        help="Regenerate ALL pages unconditionally",
    )
    args = parser.parse_args(argv)

    book_path = Path(args.book)
    image_gen_path = Path(args.image_gen)
    config_path = Path(args.config)

    # Validate inputs
    if not book_path.exists():
        print(f"ERROR: book.yaml not found: {book_path}", file=sys.stderr)
        return 1
    if not config_path.exists():
        print(f"ERROR: config.yaml not found: {config_path}", file=sys.stderr)
        return 1

    # Load files
    book_data = load_yaml(book_path)
    existing_image_gen = load_yaml(image_gen_path) if image_gen_path.exists() else {}
    existing_pages: Dict[str, Any] = existing_image_gen.get("pages", {}) or {}

    config = load_config(str(config_path))

    # Determine mode description for user
    if args.page:
        print(f"Mode: regenerate single page '{args.page}'")
    elif args.override:
        print("Mode: override — regenerating all pages")
    else:
        print("Mode: default — regenerating pages without manual_prompt")

    # Build new pages block
    new_pages = build_pages_block(
        book_data,
        existing_pages,
        config,
        target_page=args.page,
        override=args.override,
    )

    # Reconstruct and write image_gen.yaml
    updated = merge_image_gen(existing_image_gen, new_pages)
    write_yaml(image_gen_path, updated)

    print(f"Written: {image_gen_path}  ({len(new_pages)} pages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
