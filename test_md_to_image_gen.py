"""Tests for md_to_image_gen.py

TDD RED phase — all tests should fail until md_to_image_gen.py is implemented.

Tests cover:
  - parse_md_for_prompts(): extracts page prompts from ## Page / ### Image Prompt blocks
  - build_image_gen(): merges extracted prompts into an existing image_gen dict
  - main() CLI: reads source.md, loads image_gen.yaml, writes updated output
"""

from __future__ import annotations

import textwrap
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

import md_to_image_gen


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

MINIMAL_MD = textwrap.dedent("""\
    ---
    title: Test Book
    author: Test Author
    ---

    ## Page

    Some story text here.

    ### Image Prompt

    A bright sunny scene with a child running.

    ## Page

    Another story.

    ### Image Prompt

    A dark forest with glowing mushrooms.

    ## Page

    No image prompt for this page.
""")

EXISTING_IMAGE_GEN = {
    "comfyui": {
        "host": "127.0.0.1",
        "port": 8188,
        "model": "sd_xl_base_1.0.safetensors",
    },
    "defaults": {"width": 1024, "height": 1024, "steps": 30},
    "style_prompt": "children's book illustration\n",
    "negative_prompt": "photorealistic, ugly\n",
    "output": {"directory": "images/", "format": "tif"},
    "pages": {
        "cover": {
            "prompt": "cover prompt\n",
            "width": 1024,
            "height": 1024,
        },
        "page01": {"prompt": "old page01 prompt\n"},
        "page02": {"prompt": "old page02 prompt\n"},
        "page03": {"prompt": "old page03 prompt\n"},
        "back_cover": {"prompt": "back cover prompt\n"},
    },
}


# ---------------------------------------------------------------------------
# parse_md_for_prompts
# ---------------------------------------------------------------------------


class TestParseMdForPrompts:
    def test_returns_dict_with_sequential_page_ids(self):
        """First ## Page with ### Image Prompt → page01, second → page02."""
        result = md_to_image_gen.parse_md_for_prompts(MINIMAL_MD)
        assert "page01" in result
        assert "page02" in result

    def test_prompt_text_is_captured(self):
        result = md_to_image_gen.parse_md_for_prompts(MINIMAL_MD)
        assert result["page01"] == "A bright sunny scene with a child running.\n"
        assert result["page02"] == "A dark forest with glowing mushrooms.\n"

    def test_page_without_image_prompt_is_absent(self):
        """## Page blocks without ### Image Prompt should not appear in result."""
        result = md_to_image_gen.parse_md_for_prompts(MINIMAL_MD)
        assert "page03" not in result

    def test_empty_md_returns_empty_dict(self):
        result = md_to_image_gen.parse_md_for_prompts("")
        assert result == {}

    def test_md_with_no_pages_returns_empty_dict(self):
        md = textwrap.dedent("""\
            ---
            title: Test
            ---

            # Some heading

            Just prose, no ## Page blocks.
        """)
        result = md_to_image_gen.parse_md_for_prompts(md)
        assert result == {}

    def test_md_with_only_pages_no_prompts_returns_empty(self):
        md = textwrap.dedent("""\
            ## Page

            Text without image prompt.

            ## Page

            More text, also no prompt.
        """)
        result = md_to_image_gen.parse_md_for_prompts(md)
        assert result == {}

    def test_prompt_trailing_newline(self):
        """Prompt strings must end with \\n for consistency with image_gen.yaml format."""
        result = md_to_image_gen.parse_md_for_prompts(MINIMAL_MD)
        for key, value in result.items():
            assert value.endswith("\n"), f"{key} prompt does not end with newline"

    def test_numbering_skips_pages_without_prompt_but_still_increments(self):
        """Sequential numbering counts ALL ## Page blocks, not just those with prompts."""
        md = textwrap.dedent("""\
            ## Page

            No prompt here.

            ## Page

            Has a prompt.

            ### Image Prompt

            The actual prompt text.
        """)
        result = md_to_image_gen.parse_md_for_prompts(md)
        # page01 has no prompt → absent
        # page02 has prompt → present
        assert "page01" not in result
        assert "page02" in result
        assert result["page02"] == "The actual prompt text.\n"

    def test_frontmatter_does_not_count_as_page(self):
        """YAML frontmatter should be ignored; ## Page counting starts from actual Page headers."""
        md = textwrap.dedent("""\
            ---
            title: Book
            author: Author
            ---

            ## Page

            Text.

            ### Image Prompt

            First prompt.
        """)
        result = md_to_image_gen.parse_md_for_prompts(md)
        assert list(result.keys()) == ["page01"]

    def test_chapter_headings_do_not_affect_page_numbering(self):
        """# Chapter headings between ## Page blocks don't affect sequential numbering."""
        md = textwrap.dedent("""\
            # Chapter 1

            ## Page

            ### Image Prompt

            Prompt for page 1.

            # Chapter 2

            ## Page

            ### Image Prompt

            Prompt for page 2.
        """)
        result = md_to_image_gen.parse_md_for_prompts(md)
        assert list(result.keys()) == ["page01", "page02"]


# ---------------------------------------------------------------------------
# build_image_gen
# ---------------------------------------------------------------------------


class TestBuildImageGen:
    def test_preserved_sections_are_copied_verbatim(self):
        """comfyui, defaults, style_prompt, negative_prompt, output are unchanged."""
        result = md_to_image_gen.build_image_gen(MINIMAL_MD, EXISTING_IMAGE_GEN)

        assert result["comfyui"] == EXISTING_IMAGE_GEN["comfyui"]
        assert result["defaults"] == EXISTING_IMAGE_GEN["defaults"]
        assert result["style_prompt"] == EXISTING_IMAGE_GEN["style_prompt"]
        assert result["negative_prompt"] == EXISTING_IMAGE_GEN["negative_prompt"]
        assert result["output"] == EXISTING_IMAGE_GEN["output"]

    def test_new_prompts_overwrite_existing_pages(self):
        """Prompts extracted from MD replace the existing entries in pages."""
        result = md_to_image_gen.build_image_gen(MINIMAL_MD, EXISTING_IMAGE_GEN)
        assert (
            result["pages"]["page01"]["prompt"]
            == "A bright sunny scene with a child running.\n"
        )
        assert (
            result["pages"]["page02"]["prompt"]
            == "A dark forest with glowing mushrooms.\n"
        )

    def test_pages_without_prompt_keep_existing_entry(self):
        """page03 has no prompt in MINIMAL_MD → existing entry preserved unchanged."""
        result = md_to_image_gen.build_image_gen(MINIMAL_MD, EXISTING_IMAGE_GEN)
        assert result["pages"]["page03"] == EXISTING_IMAGE_GEN["pages"]["page03"]

    def test_cover_and_back_cover_are_preserved(self):
        """cover and back_cover are never modified."""
        result = md_to_image_gen.build_image_gen(MINIMAL_MD, EXISTING_IMAGE_GEN)
        assert result["pages"]["cover"] == EXISTING_IMAGE_GEN["pages"]["cover"]
        assert (
            result["pages"]["back_cover"] == EXISTING_IMAGE_GEN["pages"]["back_cover"]
        )

    def test_cover_extra_keys_are_preserved(self):
        """cover has width/height beyond prompt — these must not be dropped."""
        result = md_to_image_gen.build_image_gen(MINIMAL_MD, EXISTING_IMAGE_GEN)
        assert result["pages"]["cover"]["width"] == 1024
        assert result["pages"]["cover"]["height"] == 1024

    def test_no_existing_image_gen_uses_empty_pages(self):
        """When existing_image_gen is empty, only new prompts appear in pages."""
        result = md_to_image_gen.build_image_gen(MINIMAL_MD, {})
        assert (
            result["pages"]["page01"]["prompt"]
            == "A bright sunny scene with a child running.\n"
        )
        assert (
            result["pages"]["page02"]["prompt"]
            == "A dark forest with glowing mushrooms.\n"
        )
        assert "page03" not in result["pages"]

    def test_missing_preserved_sections_are_absent(self):
        """If existing_image_gen lacks comfyui etc., they should not appear in output."""
        result = md_to_image_gen.build_image_gen(MINIMAL_MD, {})
        assert "comfyui" not in result
        assert "defaults" not in result

    def test_returns_dict(self):
        result = md_to_image_gen.build_image_gen(MINIMAL_MD, EXISTING_IMAGE_GEN)
        assert isinstance(result, dict)


# ---------------------------------------------------------------------------
# CLI (main)
# ---------------------------------------------------------------------------


class TestMain:
    def test_main_writes_output_file(self, tmp_path):
        """main() reads source.md and writes updated image_gen.yaml."""
        source = tmp_path / "source.md"
        source.write_text(MINIMAL_MD, encoding="utf-8")

        existing = tmp_path / "image_gen.yaml"
        existing.write_text(
            yaml.dump(
                EXISTING_IMAGE_GEN,
                allow_unicode=True,
                default_flow_style=False,
                sort_keys=False,
            ),
            encoding="utf-8",
        )

        output = tmp_path / "out.yaml"

        result_code = md_to_image_gen.main(
            [str(source), "--output", str(output), "--image-gen", str(existing)]
        )

        assert result_code == 0
        assert output.exists()

    def test_main_output_contains_new_prompts(self, tmp_path):
        """Written YAML contains prompts from source.md."""
        source = tmp_path / "source.md"
        source.write_text(MINIMAL_MD, encoding="utf-8")

        existing = tmp_path / "image_gen.yaml"
        existing.write_text(
            yaml.dump(
                EXISTING_IMAGE_GEN,
                allow_unicode=True,
                default_flow_style=False,
                sort_keys=False,
            ),
            encoding="utf-8",
        )

        output = tmp_path / "out.yaml"
        md_to_image_gen.main(
            [str(source), "--output", str(output), "--image-gen", str(existing)]
        )

        written = yaml.safe_load(output.read_text(encoding="utf-8"))
        assert (
            written["pages"]["page01"]["prompt"].strip()
            == "A bright sunny scene with a child running."
        )
        assert (
            written["pages"]["page02"]["prompt"].strip()
            == "A dark forest with glowing mushrooms."
        )

    def test_main_preserves_existing_sections(self, tmp_path):
        source = tmp_path / "source.md"
        source.write_text(MINIMAL_MD, encoding="utf-8")

        existing = tmp_path / "image_gen.yaml"
        existing.write_text(
            yaml.dump(
                EXISTING_IMAGE_GEN,
                allow_unicode=True,
                default_flow_style=False,
                sort_keys=False,
            ),
            encoding="utf-8",
        )

        output = tmp_path / "out.yaml"
        md_to_image_gen.main(
            [str(source), "--output", str(output), "--image-gen", str(existing)]
        )

        written = yaml.safe_load(output.read_text(encoding="utf-8"))
        assert written["comfyui"] == EXISTING_IMAGE_GEN["comfyui"]
        assert written["defaults"] == EXISTING_IMAGE_GEN["defaults"]

    def test_main_missing_source_returns_error(self, tmp_path):
        """Returns non-zero exit code when source file does not exist."""
        result_code = md_to_image_gen.main([str(tmp_path / "nonexistent.md")])
        assert result_code != 0

    def test_main_default_output_path(self, tmp_path, monkeypatch):
        """Without --output, defaults to image_gen.yaml in cwd."""
        source = tmp_path / "source.md"
        source.write_text(MINIMAL_MD, encoding="utf-8")

        existing = tmp_path / "image_gen.yaml"
        existing.write_text(
            yaml.dump(
                EXISTING_IMAGE_GEN,
                allow_unicode=True,
                default_flow_style=False,
                sort_keys=False,
            ),
            encoding="utf-8",
        )

        monkeypatch.chdir(tmp_path)
        result_code = md_to_image_gen.main([str(source), "--image-gen", str(existing)])

        assert result_code == 0
        default_output = tmp_path / "image_gen.yaml"
        assert default_output.exists()
