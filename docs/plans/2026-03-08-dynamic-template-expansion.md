# Dynamic Template Expansion Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace the fixed-page-list template with a "style spec" that declares one prototype per page type, and make `md_to_book.py` expand it dynamically from the markdown content, so adding a `## Page` or `# Chapter:` in the markdown auto-produces the right `book.yaml` without touching the template.

**Architecture:** The template gains a `page_templates:` section with three prototypes (`text_only`, `image_only`, `chapter`) and `pages:` shrinks to only the two covers. `parse_markdown()` collects a single ordered `content_items` list instead of separate `story_texts`/`chapter_texts` lists. `fill_template()` walks `content_items`, clones the matching prototype, injects text/image, and assembles the page list dynamically.

**Tech Stack:** Python 3.11+, PyYAML, existing `md_to_book.py` and `templates/only-text-book.yaml`. All work in `.worktrees/dynamic-template-expansion` on branch `feature/dynamic-template-expansion`.

**Working directory:** `/home/froa/Projects/fran/book-editor/.worktrees/dynamic-template-expansion`

**Run tests with:** `python -m pytest tests/ -v` (from the worktree root)

---

## Task 1: Capture the regression baseline

We need a fixed expected output to diff against after every change.

**Files:**
- Create: `tests/test_md_to_book_template.py`

**Step 1: Run baseline and save to a fixture file**

```bash
cd /home/froa/Projects/fran/book-editor/.worktrees/dynamic-template-expansion
python md_to_book.py rafa.md -o tests/fixtures/book_baseline.yaml
mkdir -p tests/fixtures
python md_to_book.py rafa.md -o tests/fixtures/book_baseline.yaml
```

Expected: `Written: tests/fixtures/book_baseline.yaml  (41 pages)`

**Step 2: Write the regression test**

Create `tests/test_md_to_book_template.py`:

```python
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
                assert p.get("text", "") != "<text>", "Unfilled <text> placeholder found"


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
```

**Step 3: Run tests to confirm they FAIL (baseline fixture exists, but new logic not yet written)**

```bash
python -m pytest tests/test_md_to_book_template.py -v 2>&1 | head -40
```

Expected: Several tests PASS (count, cover, etc.) because the current code still works. The interesting ones (`test_text_ordering_matches_baseline`, `test_chapter_texts_match_baseline`) pass now too — that's fine. All tests passing here means the baseline is solid before we break things in Task 2.

**Step 4: Commit the baseline test + fixture**

```bash
git add tests/test_md_to_book_template.py tests/fixtures/book_baseline.yaml
git commit -m "test: add regression tests and baseline fixture for template expansion"
```

---

## Task 2: Shrink the template to a style spec

Replace `templates/only-text-book.yaml` with the new format: `page_templates:` section + only two cover entries in `pages:`.

**Files:**
- Modify: `templates/only-text-book.yaml`

**Step 1: Write the new template content**

Replace the entire file with:

```yaml
title: Rafa el Súper Héroe
author: Fran Roa Prieto

global:
  text-only:
    font: fonts/Borel-Regular.ttf
    font_size: 40
    text_color: [40, 30, 20]
    background_color: [255, 255, 255]
    text_align: center
    vertical_align: center
    margin: 60
  chapter:
    font: fonts/Borel-Regular.ttf
    font_size: 60
    text_color: [40, 30, 20]
    background_color: [245, 240, 230]
    text_align: center
    vertical_align: center
    margin: 60
  cover:
    font_title: fonts/Borel-Regular.ttf
    font_size_title: 40
    text_color: [255, 252, 240]
    text_opacity: 0.95
    text_position: bottom_center
    text_margin: 60

page_templates:
  text_only:
    type: text_only
    paragraphs:
      - text: "<text>"
        space_between_words: 3
  image_only:
    type: image_only
    image: "<image>"
  chapter:
    type: chapter
    paragraphs:
      - text: "<text>"
        space_between_words: 3

pages:
  - type: cover
    side: front
    image: images/cover.tif
    title: Rafa el Súper Héroe
    author: Fran Roa Prieto
  - type: cover
    side: back
    image: images/back_cover.tif
```

**Step 2: Run the regression tests — expect FAILURES**

At this point the template no longer has explicit story/chapter pages. The OLD `fill_template()` will produce 2 pages (just the two covers) instead of 41. Confirm tests break:

```bash
python -m pytest tests/test_md_to_book_template.py::test_page_count_unchanged -v
```

Expected: FAIL — `assert 2 == 41` (or similar)

This confirms the template change is real and tests are guarding behavior.

**Step 3: Commit the broken template (RED state)**

```bash
git add templates/only-text-book.yaml
git commit -m "feat(template): shrink only-text-book.yaml to style spec with page_templates"
```

---

## Task 3: Update `parse_markdown()` — collect `content_items`

Change the data collection in `parse_markdown()` from two separate lists (`story_texts`, `chapter_texts`) to a single interleaved `content_items` list.

**Files:**
- Modify: `md_to_book.py` lines 286–291, 299–321, 366–367, 423

**Step 1: Change variable declarations (line ~289–291)**

Find this block:
```python
    story_texts: List[str] = []  # For template mode
    chapter_texts: List[str] = []  # For template mode - chapter titles
    image_index = 1  # sequential counter for images/pageNN.tif
```

Replace with:
```python
    content_items: List[Dict[str, Any]] = []  # For template mode: ordered story+chapter items
    image_index = 1  # sequential counter for images/pageNN.tif
```

**Step 2: Change `flush_page()` nonlocal declaration (line ~300–308)**

Find:
```python
    def flush_page():
        nonlocal \
            image_index, \
            in_page, \
            page_text_lines, \
            manual_prompt, \
            in_image_prompt, \
            story_texts, \
            template_path, \
            chapter_texts
```

Replace with:
```python
    def flush_page():
        nonlocal \
            image_index, \
            in_page, \
            page_text_lines, \
            manual_prompt, \
            in_image_prompt, \
            content_items, \
            template_path
```

**Step 3: Change `flush_page()` body — what happens when a `## Page` ends (line ~312–317)**

Find:
```python
        if template_path:
            story_texts.append(text)
        else:
```

Replace with:
```python
        if template_path:
            content_items.append({"kind": "story", "text": text})
        else:
```

**Step 4: Change `# Chapter:` handler (line ~366–367)**

Find:
```python
                if template_path:
                    chapter_texts.append(current_chapter)
```

Replace with:
```python
                if template_path:
                    content_items.append({"kind": "chapter", "text": current_chapter})
```

**Step 5: Change the `fill_template` call (line ~423)**

Find:
```python
        result = fill_template(template, story_texts, chapter_texts, metadata)
```

Replace with:
```python
        result = fill_template(template, content_items, metadata)
```

**Step 6: Run the regression tests — still failing (new signature, old fill_template)**

```bash
python -m pytest tests/test_md_to_book_template.py -v 2>&1 | head -30
```

Expected: Tests fail because `fill_template()` still has the old 4-argument signature. This is still RED and expected.

**Step 7: Commit**

```bash
git add md_to_book.py
git commit -m "refactor(parse): replace story_texts+chapter_texts with ordered content_items list"
```

---

## Task 4: Replace `fill_template()` with prototype-based expansion

This is the core change. Rewrite `fill_template()` at lines 71–128 to use `page_templates:` prototypes.

**Files:**
- Modify: `md_to_book.py` lines 71–128

**Step 1: Replace the entire `fill_template` function**

Find the existing function (from `def fill_template(` to the `return result` at line 128) and replace it with:

```python
def fill_template(
    template: Dict[str, Any],
    content_items: List[Dict[str, Any]],
    metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """Build pages dynamically from prototypes in page_templates: section.

    For each item in content_items (ordered list of {"kind": "story"|"chapter", "text": ...}):
    - "chapter" → clone chapter prototype, inject text
    - "story"   → clone text_only prototype (inject text) + clone image_only prototype
                  (inject sequential images/pageNN.tif filename)

    Front cover (first) and back cover (last) come from the pages: list in the template.
    Metadata (title, author, isbn) overrides template-level keys.
    """
    import copy

    prototypes = template.get("page_templates", {})
    cover_pages = template.get("pages", [])

    if len(cover_pages) < 2:
        raise ValueError(
            "Template pages: must contain at least two cover entries (front and back)."
        )

    front = copy.deepcopy(cover_pages[0])
    back = copy.deepcopy(cover_pages[-1])

    new_pages = [front]
    img_counter = 1

    for item in content_items:
        kind = item["kind"]
        text = item["text"]

        if kind == "chapter":
            proto = prototypes.get("chapter")
            if proto is None:
                raise ValueError("Template is missing page_templates.chapter prototype.")
            page = copy.deepcopy(proto)
            page["paragraphs"][0]["text"] = text
            new_pages.append(page)

        elif kind == "story":
            # Text page
            text_proto = prototypes.get("text_only")
            if text_proto is None:
                raise ValueError("Template is missing page_templates.text_only prototype.")
            text_page = copy.deepcopy(text_proto)
            text_page["paragraphs"][0]["text"] = text
            new_pages.append(text_page)

            # Image page
            img_proto = prototypes.get("image_only")
            if img_proto is None:
                raise ValueError("Template is missing page_templates.image_only prototype.")
            img_page = copy.deepcopy(img_proto)
            img_page["image"] = f"images/page{img_counter:02d}.tif"
            img_counter += 1
            new_pages.append(img_page)

    new_pages.append(back)

    result = dict(template)
    result["pages"] = new_pages
    # Remove page_templates from output — it's internal
    result.pop("page_templates", None)

    for key in ("title", "author", "isbn"):
        if key in metadata:
            result[key] = metadata[key]

    return result
```

**Step 2: Run the regression tests — expect GREEN**

```bash
python -m pytest tests/test_md_to_book_template.py -v
```

Expected: ALL tests pass. 41 pages, correct texts, correct image counter, space_between_words preserved, no placeholders remaining.

If any test fails, fix before proceeding.

**Step 3: Run the full test suite to confirm no regressions**

```bash
python -m pytest tests/ -v 2>&1 | tail -20
```

Expected: All tests pass (previously passing tests must still pass).

**Step 4: Run the CLI end-to-end**

```bash
python md_to_book.py rafa.md -o /tmp/book_new.yaml
```

Expected: `Written: /tmp/book_new.yaml  (41 pages)`

**Step 5: Diff the new output against the baseline**

```bash
diff <(python -c "
import yaml, sys
with open('/tmp/book_new.yaml') as f:
    d = yaml.safe_load(f)
for p in d['pages']:
    print(p.get('type'), '|', p.get('image',''), '|', (p.get('paragraphs') or [{}])[0].get('text','')[:60])
") <(python -c "
import yaml
with open('tests/fixtures/book_baseline.yaml') as f:
    d = yaml.safe_load(f)
for p in d['pages']:
    print(p.get('type'), '|', p.get('image',''), '|', (p.get('paragraphs') or [{}])[0].get('text','')[:60])
")
```

Expected: No diff output (or only whitespace differences). If there are diffs, investigate before committing.

**Step 6: Commit**

```bash
git add md_to_book.py
git commit -m "feat: rewrite fill_template() to expand page_templates prototypes dynamically"
```

---

## Task 5: Final verification and cleanup

**Step 1: Run the full test suite one final time**

```bash
python -m pytest tests/ -v
```

Expected: All tests pass.

**Step 2: Verify the template is now 45 lines (not 181)**

```bash
wc -l templates/only-text-book.yaml
```

Expected: ~45 lines.

**Step 3: Commit any remaining changes**

```bash
git status
# If clean, nothing to do.
# If any stray changes remain, add and commit.
```

**Step 4: Summary**

The template is now a style spec. Adding a new `## Page` or `# Chapter:` to `rafa.md` (or any other markdown using `# Book Template: templates/only-text-book.yaml`) will automatically expand to the correct pages without touching the template.

---

## What NOT to change

- The non-template path in `parse_markdown()` (the `else:` branch that appends to `pages` directly) — leave it untouched
- The CLI argument parsing in `main()`
- The `global:` section in the template
- The `_make_pages()`, `_make_chapter()`, `_make_cover()` helper functions
- All existing tests in `tests/` other than what we add

---

## Risks and mitigations

| Risk | Mitigation |
|------|-----------|
| `flush_page()` increments `image_index` — but in the new `fill_template()` we use our own counter | `image_index` in `flush_page()` is only used in the non-template branch. In template mode, `fill_template()` controls its own counter. No conflict. |
| Template missing `page_templates:` key (old templates) | `fill_template()` raises `ValueError` with a clear message if prototypes are missing. |
| Back cover not last in `pages:` list | Code takes `cover_pages[-1]` — so order in the YAML must be front first, back last. This is documented in AGENTS.md. |
