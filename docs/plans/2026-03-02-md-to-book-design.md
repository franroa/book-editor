# Design: md_to_book.py and book_to_prompts.py

Date: 2026-03-02

## Overview

Two new scripts that form a pipeline:

```
source.md → md_to_book.py → book.yaml → book_to_prompts.py → image_gen.yaml
```

---

## md_to_book.py

### Input format

Markdown file with YAML frontmatter:

```markdown
---
title: "El Bosque de Luna"
author: "Fran García"
---

# Book Format: text_and_image_only

# Chapter
Una aventura

## Page
Había una vez un conejo...

## Image Prompt
A rabbit at the edge of a forest, watercolor style

## Page
El conejo saltó hacia la luz.
```

### Parsing rules

- YAML frontmatter → book metadata (`title`, `author`, `isbn`)
- `# Book Format: <name>` → sets the active template for subsequent pages
- `# Chapter <name>` → emits a `chapter` page entry
- `## Page` → one logical page; the active format determines what `book.yaml` entries it produces
- `## Image Prompt` (optional, under a `## Page`) → stored as `manual_prompt:` field on the entry

### Book formats

| Format | Pages emitted per `## Page` |
|--------|----------------------------|
| `text_and_image_only` | `text_only` + `image_only` |
| `text_in_image` | `image_with_text` (single entry) |
| `image_only` | `image_only` (single entry) |
| `spread` | `spread` (single entry) |

### Image filename derivation

Pages are numbered sequentially in order of appearance (excluding cover/back cover).
Filename pattern: `images/page{N:02d}.tif` — e.g. `page01.tif`, `page02.tif`.
Spreads use one filename (the spread type handles the split internally).

### Auto-generated covers

The script always prepends a `cover` (front) and appends a `cover` (back) using
frontmatter `title` and `author`. Fixed filenames: `images/cover.tif` and
`images/back_cover.tif`.

### Chapter pages

Type `chapter` with the chapter name as `text`, styled via `global.chapter` in
`book.yaml` (same pattern as `global.text-only`).

### Output

Writes `book.yaml` to the project root, or to a path given via `--output`.

### manual_prompt field

When a `## Image Prompt` section is present under a `## Page`, the prompt text is
stored on the corresponding image entry as `manual_prompt:`. This field is used by
`book_to_prompts.py` to decide whether to skip LLM regeneration in default mode.

---

## book_to_prompts.py

### Page ID derivation

Derived from the `image:` field in each `book.yaml` entry:
strip `images/` prefix and `.tif` extension.
Examples: `images/cover.tif` → `cover`, `images/page01.tif` → `page01`.

### Which pages get prompts

Only pages with an `image:` field: `image_only`, `image_with_text`, `spread`, `cover`.
`text_only` and `chapter` pages are skipped.

### Behavior by mode

| Mode | Behavior |
|------|----------|
| Default (no args) | Regenerate LLM prompts; preserve pages where `manual_prompt:` is set |
| `--page=page01` | Regenerate only that page, regardless of `manual_prompt` |
| `--override` | Regenerate all pages unconditionally |

### LLM input

The `text:` field from the corresponding `book.yaml` entry is sent to
`prompt_generator.py` (existing module — reused, not duplicated).
For `image_only` pages (no text), the chapter name or a fallback description is used.

### Output

Rewrites `image_gen.yaml`, preserving the `comfyui`, `defaults`, `style_prompt`,
`negative_prompt`, and `output` sections unchanged. Only the `pages:` block is updated.
