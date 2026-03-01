"""generate.py — CLI entry point for AI image generation.

Usage:
    python generate.py                      # generate all pages with image_prompt
    python generate.py --auto-prompt        # also auto-generate missing prompts via LLM
    python generate.py --book custom.yaml   # use a different book file
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict

import yaml

from config_loader import load_config, ConfigError
from image_generator import ImageGenerator, GenerationError
from prompt_generator import generate_image_prompt, PromptGeneratorError


def _extract_page_text(page: Dict[str, Any]) -> str:
    """Extract text content from a page for prompt auto-generation."""
    if "text" in page:
        return page["text"]
    if "paragraphs" in page:
        return " ".join(p.get("text", "") for p in page["paragraphs"])
    return ""


def run_generation(
    book: Dict[str, Any],
    config: Dict[str, Any],
    models_dir: Path = Path("models"),
    auto_prompt: bool = False,
) -> None:
    """Generate images for all applicable pages in book."""
    generator = ImageGenerator(config=config, models_dir=models_dir)

    for i, page in enumerate(book.get("pages", []), start=1):
        if "image" not in page:
            continue  # text_only pages have no image to generate

        page_label = page.get("image", f"page {i}")

        # Auto-generate image_prompt from page text if missing and --auto-prompt is set
        if "image_prompt" not in page and auto_prompt:
            page_text = _extract_page_text(page)
            if page_text:
                print(
                    f"[generate] Auto-prompting {page_label} ... ", end="", flush=True
                )
                try:
                    page = dict(page)  # shallow copy — don't mutate original
                    page["image_prompt"] = generate_image_prompt(page_text, config)
                    print("ok")
                except PromptGeneratorError as e:
                    print(f"FAILED ({e})", flush=True)
                    continue

        if "image_prompt" not in page:
            print(f"[generate] Skipping {page_label} (no image_prompt)")
            continue

        print(f"[generate] {page_label} ... ", end="", flush=True)
        try:
            result = generator.generate(page)
            print(result)
        except GenerationError as e:
            print(f"FAILED: {e}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate page images for the book.")
    parser.add_argument(
        "--book",
        default="book.yaml",
        help="Path to book.yaml (default: book.yaml)",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml (default: config.yaml)",
    )
    parser.add_argument(
        "--models-dir",
        default="models",
        help="Directory with trained .safetensors files (default: models/)",
    )
    parser.add_argument(
        "--auto-prompt",
        action="store_true",
        help="Auto-generate missing image_prompt values from page text via LLM",
    )
    args = parser.parse_args()

    try:
        config = load_config(args.config)
    except ConfigError as e:
        print(f"[generate] Config error: {e}", file=sys.stderr)
        sys.exit(1)

    book = yaml.safe_load(Path(args.book).read_text())
    models_dir = Path(args.models_dir)

    run_generation(
        book=book,
        config=config,
        models_dir=models_dir,
        auto_prompt=args.auto_prompt,
    )
    print("[generate] Done.")


if __name__ == "__main__":
    main()
