"""md_to_image_gen.py — Convert source.md directly to image_gen.yaml.

Shortcut pipeline: source.md → md_to_image_gen.py → image_gen.yaml

Bypasses the intermediate book.yaml and the LLM call in book_to_prompts.py.
Extracts ### Image Prompt blocks directly from ## Page blocks in the Markdown.

Usage:
    python md_to_image_gen.py source.md
    python md_to_image_gen.py source.md --output image_gen.yaml --image-gen image_gen.yaml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from md_to_book import _parse_frontmatter, _split_into_tokens

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PRESERVED_SECTIONS = {
    "comfyui",
    "defaults",
    "style_prompt",
    "negative_prompt",
    "output",
}


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------


def parse_md_for_prompts(md_text: str) -> Dict[str, str]:
    """Extract image prompts from ## Page / ### Image Prompt blocks.

    Returns a dict mapping pageNN → "prompt text\\n".
    Sequential numbering counts ALL ## Page blocks (even those without a prompt).
    Pages without ### Image Prompt are absent from the result.
    """
    if not md_text.strip():
        return {}

    _, body = _parse_frontmatter(md_text)
    tokens = _split_into_tokens(body)

    result: Dict[str, str] = {}
    page_counter = 0
    in_page = False
    in_image_prompt = False

    for tok in tokens:
        if tok["type"] == "h2" and tok["text"] == "Page":
            page_counter += 1
            in_page = True
            in_image_prompt = False

        elif tok["type"] == "h3" and tok["text"] == "Image Prompt":
            if in_page:
                in_image_prompt = True

        elif tok["type"] == "body":
            if in_image_prompt and in_page:
                page_id = f"page{page_counter:02d}"
                prompt = tok["text"].strip()
                if not prompt.endswith("\n"):
                    prompt += "\n"
                result[page_id] = prompt
                in_image_prompt = False

        elif tok["type"] == "h1":
            # Chapter headings reset sub-state but don't affect page counter
            pass

    return result


def build_image_gen(md_text: str, existing_image_gen: Dict[str, Any]) -> Dict[str, Any]:
    """Merge prompts from md_text into existing_image_gen structure.

    - Copies PRESERVED_SECTIONS verbatim from existing_image_gen (if present).
    - Starts from existing pages dict (keeps cover, back_cover, and all extra keys).
    - Overwrites only the pages that have a new prompt in md_text.
    - Pages in existing without a new prompt are kept unchanged.
    """
    new_prompts = parse_md_for_prompts(md_text)

    result: Dict[str, Any] = {}

    # Copy preserved sections verbatim
    for section in PRESERVED_SECTIONS:
        if section in existing_image_gen:
            result[section] = existing_image_gen[section]

    # Build merged pages
    existing_pages: Dict[str, Any] = dict(existing_image_gen.get("pages", {}))

    # Overwrite with new prompts (only touching the 'prompt' key)
    for page_id, prompt in new_prompts.items():
        if page_id in existing_pages:
            # Preserve all existing keys, just update prompt
            existing_pages[page_id] = dict(existing_pages[page_id])
            existing_pages[page_id]["prompt"] = prompt
        else:
            existing_pages[page_id] = {"prompt": prompt}

    result["pages"] = existing_pages

    return result


# ---------------------------------------------------------------------------
# YAML output
# ---------------------------------------------------------------------------


def _write_yaml(data: Dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        yaml.dump(
            data, f, allow_unicode=True, default_flow_style=False, sort_keys=False
        )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert source.md directly to image_gen.yaml (bypasses LLM)"
    )
    parser.add_argument("source", help="Input Markdown file (source.md)")
    parser.add_argument(
        "--output",
        "-o",
        default="image_gen.yaml",
        help="Output path (default: image_gen.yaml)",
    )
    parser.add_argument(
        "--image-gen",
        default="image_gen.yaml",
        help="Existing image_gen.yaml to merge with (default: image_gen.yaml)",
    )
    args = parser.parse_args(argv)

    source_path = Path(args.source)
    if not source_path.exists():
        print(f"ERROR: Source file not found: {source_path}", file=sys.stderr)
        return 1

    md_text = source_path.read_text(encoding="utf-8")

    # Load existing image_gen.yaml if present
    image_gen_path = Path(args.image_gen)
    existing: Dict[str, Any] = {}
    if image_gen_path.exists():
        with image_gen_path.open("r", encoding="utf-8") as f:
            existing = yaml.safe_load(f) or {}

    updated = build_image_gen(md_text, existing)

    output_path = Path(args.output)
    _write_yaml(updated, output_path)

    page_count = len(updated.get("pages", {}))
    print(f"Written: {output_path}  ({page_count} pages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
