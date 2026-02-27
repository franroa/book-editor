# space_between_words — Design Document

**Date:** 2026-02-28  
**Status:** Implemented

---

## Problem

Illustrated children's books sometimes need wider spacing between words for readability or aesthetic purposes. The `book.yaml` format had no way to express this, and even if it did, the rendering pipeline would collapse multiple spaces back to single spaces during text wrapping.

---

## Solution Overview

Two cooperating changes:

1. **`build.py`** — `apply_space_between_words_to_book()` pre-processes the book data before rendering: expands single spaces to N spaces in all `text` fields and sets `preserve_spaces: True` on affected page/paragraph dicts.
2. **`composer.py`** — the three render methods that call `_render_text_overlay()` now forward `preserve_spaces=page.get("preserve_spaces")`, so the expanded spaces survive wrapping.

---

## book.yaml interface

```yaml
- type: image_with_text
  image: images/page01.tif
  text: "Había una vez un conejo que vivía aquí."
  space_between_words: 3        # single spaces → 3 spaces
  font: fonts/Lora-Regular.ttf
  font_size: 26
```

`space_between_words` is supported on all page types that carry a `text` field:
`image_with_text`, `image_only` (if text added), `text_only`, `spread`.

It is also supported on individual `paragraphs[*]` entries in `text_only` pages.

A per-paragraph key **overrides** the page-level key:

```yaml
- type: text_only
  space_between_words: 2        # default for all paragraphs on this page
  paragraphs:
    - text: "Primer párrafo — usa 2 espacios."
    - text: "Segundo párrafo — usa 5 espacios."
      space_between_words: 5    # overrides the page-level value
    - text: "Tercer párrafo — vuelve a 2 espacios."
```

A paragraph with `space_between_words` on a page that has **no** page-level key also works:

```yaml
- type: text_only
  paragraphs:
    - text: "Normal spacing."
    - text: "Wide spacing here."
      space_between_words: 4    # page has no key; only this paragraph is expanded
```

---

## Data flow

```
book.yaml
    │
    ▼
build.apply_global_defaults()          — fills in defaults from config.yaml
    │
    ▼
build.apply_space_between_words_to_book()
    │  For each page:
    │    page_n = page.get("space_between_words")
    │    If page_n is not None:
    │      page["text"] = expand(page["text"], page_n)
    │      page["preserve_spaces"] = True
    │    For each para in page.get("paragraphs", []):
    │      para_n = para.get("space_between_words", page_n)  # para overrides page
    │      If para_n is not None:
    │        para["text"] = expand(para["text"], para_n)
    │        para["preserve_spaces"] = True
    │
    ▼
build.validate_book()
    │
    ▼
composer.Composer.render_*(page)
    │  render_image_with_text  →  _render_text_overlay(..., preserve_spaces=page.get("preserve_spaces"))
    │  render_text_only        →  _render_text_overlay(..., preserve_spaces=page.get("preserve_spaces"))
    │                              (paragraphs branch already read para["preserve_spaces"])
    │  render_spread           →  _render_text_overlay(..., preserve_spaces=page.get("preserve_spaces"))
    │
    ▼
composer._wrap_text(paragraph, ..., preserve_spaces=True)
    │  Uses re.findall(r"\S+|\s+", paragraph) instead of paragraph.split()
    │  → multi-spaces are treated as tokens, never collapsed
    ▼
rendered PDF
```

---

## Key implementation details

### `_wrap_text` (composer.py ~line 95)

```python
def _wrap_text(paragraph, font, max_width, preserve_spaces=False):
    if preserve_spaces:
        tokens = re.findall(r"\S+|\s+", paragraph)
    else:
        tokens = paragraph.split()   # collapses all whitespace
    ...
```

`preserve_spaces=True` makes the tokeniser treat runs of spaces as atomic tokens, so they are never discarded or merged.

### `_render_text_overlay` (composer.py ~line 141)

Already accepted `preserve_spaces: Optional[bool] = None`. When `None`, it falls back to font-name detection (`_should_preserve_spaces`). The change was purely at the call sites — passing the value from the page dict.

### `apply_space_between_words_to_book` (build.py)

Runs **before** validation so that expanded text is what gets validated (length checks etc. operate on the final text). Runs **after** `apply_global_defaults` so that any defaults that might set `text` are already applied.

---

## Alternatives considered

| Option | Why rejected |
|--------|-------------|
| Expand spaces at render time inside `_render_text_overlay` | Would require `space_between_words` to flow through every render method signature — more invasive |
| CSS-style `letter-spacing` / `word-spacing` property | ReportLab supports this for PDF text, but we use Pillow for pixel-level rendering — no equivalent |
| Post-process the PDF | Would break the draft/final duality and require an extra dependency |

---

## Tests added

| File | Test | What it verifies |
|------|------|------------------|
| `tests/test_build.py` | `test_apply_space_between_words` | `apply_space_between_words(text, n)` expands correctly |
| `tests/test_build.py` | `test_apply_space_between_words_to_book_*` | page/para text expanded; `preserve_spaces` flag set |
| `tests/test_build.py` | `test_per_paragraph_space_between_words_*` | para-level key expands only that para; para-level overrides page-level |
| `tests/test_composer.py` | `test_render_image_with_text_respects_preserve_spaces` | pixel difference proves multi-space survives rendering |
| `tests/test_composer.py` | `test_render_text_only_plain_text_respects_preserve_spaces` | same for `text_only` plain-text path |
| `tests/test_composer.py` | `test_render_spread_respects_preserve_spaces` | same for spread |

All 53 tests pass.
