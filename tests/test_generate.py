import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock


def test_generate_imports_without_error():
    import generate  # noqa: F401


def test_generate_run_calls_generator_for_image_pages():
    mock_config = {
        "image_style": "watercolor",
        "negative_prompt": "text",
        "characters": {},
        "generation": {
            "model": "stabilityai/stable-diffusion-xl-base-1.0",
            "steps": 30,
            "cfg_scale": 7.5,
            "width": 1024,
            "height": 1024,
            "seed": 42,
        },
    }
    book = {
        "pages": [
            {
                "type": "image_only",
                "image": "images/p1.tif",
                "image_prompt": "A forest",
            },
            {
                "type": "text_only",
                "text": "Some text",
            },  # no image field — should be skipped
            {"type": "image_only", "image": "images/p2.tif", "image_prompt": "A river"},
        ]
    }

    from generate import run_generation

    with patch("generate.ImageGenerator") as MockGen:
        mock_gen_instance = MagicMock()
        mock_gen_instance.generate.return_value = "ok"
        MockGen.return_value = mock_gen_instance
        run_generation(book=book, config=mock_config)
        assert mock_gen_instance.generate.call_count == 2


def test_generate_run_skips_pages_without_image_field():
    mock_config = {
        "image_style": "watercolor",
        "negative_prompt": "text",
        "characters": {},
        "generation": {
            "model": "stabilityai/stable-diffusion-xl-base-1.0",
            "steps": 30,
            "cfg_scale": 7.5,
            "width": 1024,
            "height": 1024,
            "seed": 42,
        },
    }
    book = {
        "pages": [
            {"type": "text_only", "text": "Page 1"},
            {"type": "text_only", "text": "Page 2"},
        ]
    }

    from generate import run_generation

    with patch("generate.ImageGenerator") as MockGen:
        mock_gen_instance = MagicMock()
        MockGen.return_value = mock_gen_instance
        run_generation(book=book, config=mock_config)
        mock_gen_instance.generate.assert_not_called()


def test_generate_run_auto_generates_prompt_when_missing(capsys):
    mock_config = {
        "image_style": "watercolor",
        "negative_prompt": "text",
        "characters": {},
        "prompt_generation": {
            "provider": "openai",
            "model": "gpt-4o-mini",
            "ollama_model": "llama3",
            "ollama_url": "http://localhost:11434",
            "system_prompt": "You are a director.",
        },
        "generation": {
            "model": "stabilityai/stable-diffusion-xl-base-1.0",
            "steps": 30,
            "cfg_scale": 7.5,
            "width": 1024,
            "height": 1024,
            "seed": 42,
        },
    }
    book = {
        "pages": [
            {
                "type": "image_only",
                "image": "images/p1.tif",
                # No image_prompt — has text paragraphs instead
                "paragraphs": [{"text": "A boy runs through the forest."}],
            }
        ]
    }

    from generate import run_generation

    with (
        patch("generate.ImageGenerator") as MockGen,
        patch(
            "generate.generate_image_prompt", return_value="auto-generated prompt"
        ) as mock_llm,
    ):
        mock_gen_instance = MagicMock()
        mock_gen_instance.generate.return_value = "ok"
        MockGen.return_value = mock_gen_instance
        run_generation(book=book, config=mock_config, auto_prompt=True)
        mock_llm.assert_called_once()
        # The page passed to generate() should now have image_prompt set
        call_args = mock_gen_instance.generate.call_args
        page_arg = call_args[0][0]
        assert page_arg.get("image_prompt") == "auto-generated prompt"
