"""md_to_book.py — Convert a structured Markdown file to book.yaml.

Pipeline: source.md → md_to_book.py → book.yaml

Usage:
    python md_to_book.py source.md
    python md_to_book.py source.md --output path/to/book.yaml
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_FORMATS = {"text_and_image_only", "text_in_image", "image_only", "spread"}
TEMPLATES_DIR = Path("templates")

# Default styling for text-only pages (matches existing book.yaml convention)
DEFAULT_GLOBAL = {
    "text-only": {
        "font": "fonts/Lora-Regular.ttf",
        "font_size": 24,
        "text_color": [40, 30, 20],
        "background_color": [245, 240, 230],
        "text_align": "center",
        "vertical_align": "center",
        "margin": 60,
    },
    "chapter": {
        "font": "fonts/Lora-Bold.ttf",
        "font_size": 36,
        "text_color": [40, 30, 20],
        "background_color": [245, 240, 230],
        "text_align": "center",
        "vertical_align": "center",
        "margin": 60,
    },
}

# Cover defaults
DEFAULT_COVER_FONT_TITLE = "fonts/Lora-Bold.ttf"
DEFAULT_COVER_FONT_SIZE_TITLE = 48
DEFAULT_COVER_TEXT_COLOR = [255, 252, 240]
DEFAULT_COVER_TEXT_OPACITY = 0.95
DEFAULT_COVER_TEXT_POSITION = "bottom_center"
DEFAULT_COVER_TEXT_MARGIN = 60


# ---------------------------------------------------------------------------
# Template handling
# ---------------------------------------------------------------------------


def load_template(template_path: Path) -> Dict[str, Any]:
    """Load a book template YAML file."""
    if not template_path.exists():
        raise FileNotFoundError(f"Template not found: {template_path}")
    with open(template_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _fill_template_legacy(
    template: Dict[str, Any],
    content_items: List[Dict[str, Any]],
    metadata: Dict[str, Any],
    image_prefix: str = "",
) -> Dict[str, Any]:
    """Backward-compat: fill old-style templates with explicit pages: list.

    Replaces ``<text>`` in ``paragraphs[0].text`` sequentially using
    content_items.  chapter items fill pages with type=='chapter'; story items
    fill pages with type=='text_only'.  image_only pages are left as-is (the
    old template already has concrete filenames), but ``image_prefix`` is
    prepended to any ``image`` field so paths resolve from the project root.
    """
    import copy

    story_texts = [item["text"] for item in content_items if item["kind"] == "story"]
    chapter_texts = [
        item["text"] for item in content_items if item["kind"] == "chapter"
    ]
    story_idx = 0
    chapter_idx = 0
    new_pages = []
    for page in template.get("pages", []):
        page = copy.deepcopy(page)
        paras = page.get("paragraphs", [])
        if paras and paras[0].get("text") == "<text>":
            if page.get("type") == "chapter" and chapter_idx < len(chapter_texts):
                paras[0]["text"] = chapter_texts[chapter_idx]
                chapter_idx += 1
            elif page.get("type") == "text_only" and story_idx < len(story_texts):
                paras[0]["text"] = story_texts[story_idx]
                story_idx += 1
        # Prepend image_prefix to template-hardcoded image paths
        if image_prefix and page.get("image"):
            page["image"] = f"{image_prefix}{page['image']}"
        new_pages.append(page)
    result = dict(template)
    result["pages"] = new_pages
    for key in ("title", "author", "isbn"):
        if key in metadata:
            result[key] = metadata[key]
    return result


def fill_template(
    template: Dict[str, Any],
    content_items: List[Dict[str, Any]],
    metadata: Dict[str, Any],
    image_prefix: str = "",
) -> Dict[str, Any]:
    """Build pages dynamically from prototypes in page_templates: section.

    For each item in content_items (ordered list of {"kind": "story"|"chapter", "text": ...}):
    - "chapter" → clone chapter prototype, inject text
    - "story"   → clone text_only prototype (inject text) + clone image_only prototype
                  (inject sequential images/pageNN.tif filename)

    Front cover (first) and back cover (last) come from the pages: list in the template.
    Metadata (title, author, isbn) overrides template-level keys.

    Old-style templates (no page_templates: section) are handled by
    _fill_template_legacy() which does simple <text> placeholder substitution.
    """
    import copy

    # Old-style template: explicit pages list, no page_templates section
    if "page_templates" not in template:
        return _fill_template_legacy(template, content_items, metadata, image_prefix)
    prototypes = template.get("page_templates", {})
    cover_pages = template.get("pages", [])

    if len(cover_pages) < 2:
        raise ValueError(
            "Template pages: must contain at least two cover entries (front and back)."
        )

    front = copy.deepcopy(cover_pages[0])
    back = copy.deepcopy(cover_pages[-1])

    # Apply image_prefix to cover images
    if image_prefix:
        for cover_page in [front, back]:
            if cover_page.get("image"):
                cover_page["image"] = f"{image_prefix}{cover_page['image']}"

    new_pages = [front]
    img_counter = 1

    for item in content_items:
        kind = item["kind"]
        text = item["text"]

        if kind == "chapter":
            proto = prototypes.get("chapter")
            if proto is None:
                raise ValueError(
                    "Template is missing page_templates.chapter prototype."
                )
            page = copy.deepcopy(proto)
            page["paragraphs"][0]["text"] = text
            new_pages.append(page)

        elif kind == "paragraph":
            # Text page with title (#### paragraph) - two paragraphs: title + content
            text_proto = prototypes.get("text_only")
            if text_proto is None:
                raise ValueError(
                    "Template is missing page_templates.text_only prototype."
                )
            text_page = copy.deepcopy(text_proto)
            # Replace paragraphs with title + content
            text_page["paragraphs"] = [
                {
                    "text": item["title"],
                    "font_size": 70,
                    "text_align": "center",
                },
                {
                    "text": text,
                    "space_between_words": 3,
                },
            ]
            new_pages.append(text_page)

        elif kind == "story":
            # Text page
            text_proto = prototypes.get("text_only")
            if text_proto is None:
                raise ValueError(
                    "Template is missing page_templates.text_only prototype."
                )
            text_page = copy.deepcopy(text_proto)
            text_page["paragraphs"][0]["text"] = text
            new_pages.append(text_page)

            # Image page only if requested (not for "story_no_image")
            if item.get("include_image", True):
                img_proto = prototypes.get("image_only")
                if img_proto is None:
                    raise ValueError(
                        "Template is missing page_templates.image_only prototype."
                    )
                img_page = copy.deepcopy(img_proto)
                img_page["image"] = f"{image_prefix}images/page{img_counter:02d}.tif"
                img_counter += 1
                new_pages.append(img_page)

    # Only add back cover if it has an image defined
    if back.get("image"):
        new_pages.append(back)

    result = dict(template)
    result["pages"] = new_pages
    # Remove page_templates from output — it's internal
    result.pop("page_templates", None)

    for key in ("title", "author", "isbn"):
        if key in metadata:
            result[key] = metadata[key]

    return result


# ---------------------------------------------------------------------------
# Markdown parsing
# ---------------------------------------------------------------------------


def _parse_frontmatter(text: str) -> tuple[Dict[str, Any], str]:
    """Extract YAML frontmatter and return (metadata, remaining_text)."""
    if not text.startswith("---"):
        return {}, text

    end = text.find("\n---", 3)
    if end == -1:
        return {}, text

    fm_text = text[3:end].strip()
    rest = text[end + 4 :].lstrip("\n")
    metadata = yaml.safe_load(fm_text) or {}
    return metadata, rest


def _split_into_tokens(body: str) -> List[Dict[str, Any]]:
    """Split markdown body into a list of tokens.

    Token types:
      - {"type": "h1", "text": "..."}
      - {"type": "h2", "text": "..."}
      - {"type": "h3", "text": "..."}
      - {"type": "h4", "text": "..."}  (#### paragraph title)
      - {"type": "body", "text": "..."}  (non-heading paragraph)
    """
    tokens: List[Dict[str, Any]] = []
    lines = body.split("\n")
    current_body_lines: List[str] = []

    def flush_body():
        nonlocal current_body_lines
        text = "\n".join(current_body_lines).strip()
        if text:
            tokens.append({"type": "body", "text": text})
        current_body_lines = []

    for line in lines:
        if line.startswith("#### "):
            flush_body()
            tokens.append({"type": "h4", "text": line[5:].strip()})
        elif line.startswith("### "):
            flush_body()
            tokens.append({"type": "h3", "text": line[4:].strip()})
        elif line.startswith("## "):
            flush_body()
            tokens.append({"type": "h2", "text": line[3:].strip()})
        elif line.startswith("# "):
            flush_body()
            tokens.append({"type": "h1", "text": line[2:].strip()})
        else:
            current_body_lines.append(line)

    flush_body()
    return tokens


# ---------------------------------------------------------------------------
# Page building
# ---------------------------------------------------------------------------


def _make_cover(
    metadata: Dict[str, Any], side: str, image_prefix: str = ""
) -> Dict[str, Any]:
    """Build a cover page entry from frontmatter metadata."""
    entry: Dict[str, Any] = {
        "type": "cover",
        "side": side,
        "image": f"{image_prefix}images/{'cover' if side == 'front' else 'back_cover'}.tif",
    }
    if side == "front":
        entry["title"] = metadata.get("title", "")
        entry["author"] = metadata.get("author", "")
        entry["font_title"] = DEFAULT_COVER_FONT_TITLE
        entry["font_size_title"] = DEFAULT_COVER_FONT_SIZE_TITLE
        entry["text_color"] = DEFAULT_COVER_TEXT_COLOR
        entry["text_opacity"] = DEFAULT_COVER_TEXT_OPACITY
        entry["text_position"] = DEFAULT_COVER_TEXT_POSITION
        entry["text_margin"] = DEFAULT_COVER_TEXT_MARGIN
    return entry


def _make_chapter(chapter_name: str) -> Dict[str, Any]:
    return {"type": "chapter", "text": chapter_name}


def _make_pages(
    text: str,
    image_index: int,
    active_format: str,
    manual_prompt: Optional[str],
    image_prefix: str = "",
) -> tuple[List[Dict[str, Any]], int]:
    """Build the list of page entries for a single ## Page block.

    Returns (entries, new_image_index).
    """
    image_filename = f"{image_prefix}images/page{image_index:02d}.tif"

    if active_format == "text_and_image_only":
        text_entry: Dict[str, Any] = {
            "type": "text_only",
            "paragraphs": [{"text": text}],
        }
        image_entry: Dict[str, Any] = {
            "type": "image_only",
            "image": image_filename,
        }
        if manual_prompt:
            image_entry["manual_prompt"] = manual_prompt
        return [text_entry, image_entry], image_index + 1

    elif active_format == "text_in_image":
        entry: Dict[str, Any] = {
            "type": "image_with_text",
            "image": image_filename,
            "text": text,
        }
        if manual_prompt:
            entry["manual_prompt"] = manual_prompt
        return [entry], image_index + 1

    elif active_format == "image_only":
        entry = {"type": "image_only", "image": image_filename}
        if manual_prompt:
            entry["manual_prompt"] = manual_prompt
        # Still store text as manual context even if not displayed
        if text:
            entry["_source_text"] = text
        return [entry], image_index + 1

    elif active_format == "spread":
        entry = {
            "type": "spread",
            "image": image_filename,
        }
        if text:
            entry["text"] = text
        if manual_prompt:
            entry["manual_prompt"] = manual_prompt
        return [entry], image_index + 1

    else:
        raise ValueError(f"Unknown book format: {active_format!r}")


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------


def parse_markdown(md_text: str, image_prefix: str = "") -> Dict[str, Any]:
    """Parse a markdown book source into a book.yaml dict."""
    metadata, body = _parse_frontmatter(md_text)
    tokens = _split_into_tokens(body)

    active_format: Optional[str] = None
    template_path: Optional[Path] = None
    current_chapter: str = ""
    pages: List[Dict[str, Any]] = []
    content_items: List[
        Dict[str, Any]
    ] = []  # For template mode: ordered story+chapter items
    image_index = 1  # sequential counter for images/pageNN.tif

    # State machine for ## Page blocks
    in_page = False
    page_text_lines: List[str] = []
    manual_prompt: Optional[str] = None
    in_image_prompt = False
    current_page_has_image = True  # Track if current ## Page should include image
    current_paragraph_title: Optional[str] = (
        None  # Track #### title for paragraph pages
    )

    def flush_page():
        nonlocal \
            image_index, \
            in_page, \
            page_text_lines, \
            manual_prompt, \
            in_image_prompt, \
            content_items, \
            template_path, \
            current_page_has_image, \
            current_paragraph_title
        if not in_page:
            return
        text = "\n".join(page_text_lines).strip()
        if template_path:
            # Only add content if there's actual text
            if text:
                if current_paragraph_title:
                    # This is a paragraph page (#### title)
                    content_items.append(
                        {
                            "kind": "paragraph",
                            "title": current_paragraph_title,
                            "text": text,
                        }
                    )
                else:
                    content_items.append(
                        {
                            "kind": "story",
                            "text": text,
                            "include_image": current_page_has_image,
                        }
                    )
        else:
            fmt = active_format or "text_and_image_only"
            new_pages, image_index = _make_pages(
                text, image_index, fmt, manual_prompt, image_prefix
            )
            pages.extend(new_pages)
        in_page = False
        page_text_lines = []
        manual_prompt = None
        in_image_prompt = False
        current_page_has_image = True  # Reset for next page
        current_paragraph_title = None  # Reset paragraph title

    i = 0
    while i < len(tokens):
        tok = tokens[i]

        if tok["type"] == "h1":
            flush_page()

            header = tok["text"]

            # "Book Format: <name>"
            fmt_match = re.match(r"Book Format:\s*(.+)", header, re.IGNORECASE)
            if fmt_match:
                fmt_name = fmt_match.group(1).strip()
                if fmt_name not in VALID_FORMATS:
                    raise ValueError(
                        f"Unknown book format {fmt_name!r}. "
                        f"Valid formats: {sorted(VALID_FORMATS)}"
                    )
                active_format = fmt_name
                i += 1
                continue

            # "Book Template: <filename>"
            tmpl_match = re.match(r"Book Template:\s*(.+)", header, re.IGNORECASE)
            if tmpl_match:
                template_str = tmpl_match.group(1).strip()
                template_path = Path(template_str)
                i += 1
                continue

            # "Chapter [name]" — must come after Book Format/Template directives
            chapter_match = re.match(r"Chapter:\s*(.+)", header, re.IGNORECASE)
            if chapter_match:
                inline_name = chapter_match.group(1).strip()
                if inline_name:
                    current_chapter = inline_name
                else:
                    # Name is on the next body token
                    if i + 1 < len(tokens) and tokens[i + 1]["type"] == "body":
                        current_chapter = tokens[i + 1]["text"].strip()
                        i += 1  # consume the body token too
                    else:
                        current_chapter = ""
                if template_path:
                    content_items.append({"kind": "chapter", "text": current_chapter})
                else:
                    pages.append(_make_chapter(current_chapter))
                i += 1
                continue

            # Unknown h1 — treat as chapter name
            current_chapter = header
            pages.append(_make_chapter(current_chapter))
            i += 1
            continue

        elif tok["type"] == "h2":
            label = tok["text"]

            if label == "Page" or label == "Page (No Image)":
                flush_page()
                in_page = True
                in_image_prompt = False
                # Track whether this page should have an image
                current_page_has_image = label != "Page (No Image)"
                i += 1
                continue

            # Unknown h2 inside a page — treat as section break / ignore
            i += 1
            continue

        elif tok["type"] == "h3":
            label = tok["text"]

            if label == "Image Prompt":
                in_image_prompt = True
                i += 1
                continue

            # Unknown h3 — ignore
            i += 1
            continue

        elif tok["type"] == "h4":
            # #### paragraph title - creates a text_only page with title + text
            flush_page()
            if template_path:
                # Next body text will be the paragraph content
                # Need to declare nonlocal after flush_page since flush_page also uses it
                current_paragraph_title = tok["text"]
                in_page = True
                page_text_lines = []
            i += 1
            continue

        elif tok["type"] == "body":
            if in_image_prompt:
                manual_prompt = tok["text"].strip()
                in_image_prompt = False
            elif in_page:
                page_text_lines.append(tok["text"])
            # else: body text outside any page context — ignore
            i += 1
            continue

        else:
            i += 1

    flush_page()

    # Build the final dict
    if template_path:
        template = load_template(template_path)
        result = fill_template(template, content_items, metadata, image_prefix)
        return result

    result: Dict[str, Any] = {}
    if "title" in metadata:
        result["title"] = metadata["title"]
    if "author" in metadata:
        result["author"] = metadata["author"]
    if "isbn" in metadata:
        result["isbn"] = metadata["isbn"]

    result["global"] = DEFAULT_GLOBAL

    # Prepend front cover, append back cover
    all_pages = (
        [_make_cover(metadata, "front", image_prefix)]
        + pages
        + [_make_cover(metadata, "back", image_prefix)]
    )
    result["pages"] = all_pages

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert a structured Markdown book source to book.yaml"
    )
    parser.add_argument("source", help="Input Markdown file")
    parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Output path (default: books/<stem>/book.yaml)",
    )
    args = parser.parse_args(argv)

    source_path = Path(args.source)
    if not source_path.exists():
        print(f"ERROR: Source file not found: {source_path}", file=sys.stderr)
        return 1

    # Derive book folder from input stem (e.g. rafa.md → books/rafa/)
    book_stem = source_path.stem  # "rafa"
    image_prefix = f"books/{book_stem}/"  # "books/rafa/"

    if args.output is not None:
        output_path = Path(args.output)
    else:
        output_path = Path("books") / book_stem / "book.yaml"

    md_text = source_path.read_text(encoding="utf-8")

    try:
        book_data = parse_markdown(md_text, image_prefix=image_prefix)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as f:
        yaml.dump(
            book_data,
            f,
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
        )

    print(f"Written: {output_path}  ({len(book_data['pages'])} pages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
