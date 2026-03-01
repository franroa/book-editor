import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, call
from image_generator import ImageGenerator, GenerationError, output_path_for_page


BASE_CONFIG = {
    "image_style": "watercolor children illustration",
    "negative_prompt": "text, watermark",
    "characters": {
        "juan-jose": {"trigger_word": "juanjose_boy", "description": "A boy"},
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


def test_output_path_for_page_image_only():
    page = {"type": "image_only", "image": "images/page01.tif"}
    assert output_path_for_page(page) == Path("images/page01.tif")


def test_output_path_for_page_image_with_text():
    page = {"type": "image_with_text", "image": "images/page05.tif"}
    assert output_path_for_page(page) == Path("images/page05.tif")


def test_output_path_for_page_no_image_returns_none():
    page = {"type": "text_only", "text": "hello"}
    assert output_path_for_page(page) is None


def test_generator_skips_existing_image(tmp_path):
    out_img = tmp_path / "images" / "page01.tif"
    out_img.parent.mkdir()
    out_img.write_bytes(b"fake_image")
    page = {"type": "image_only", "image": str(out_img), "image_prompt": "A forest"}
    gen = ImageGenerator(config=BASE_CONFIG, models_dir=tmp_path / "models")
    with patch.object(gen, "_run_pipeline") as mock_run:
        result = gen.generate(page)
    assert result == "skipped"
    mock_run.assert_not_called()


def test_generator_calls_pipeline_when_image_missing(tmp_path):
    out_img = tmp_path / "images" / "page01.tif"
    out_img.parent.mkdir()
    page = {
        "type": "image_only",
        "image": str(out_img),
        "image_prompt": "A sunny forest",
    }
    gen = ImageGenerator(config=BASE_CONFIG, models_dir=tmp_path / "models")
    mock_img = MagicMock()
    with patch.object(gen, "_run_pipeline", return_value=mock_img):
        result = gen.generate(page)
    assert result == "ok"
    mock_img.save.assert_called_once()


def test_generator_raises_when_no_image_field():
    page = {"type": "text_only", "text": "hello"}
    gen = ImageGenerator(config=BASE_CONFIG, models_dir=Path("models"))
    with pytest.raises(GenerationError, match="no image path"):
        gen.generate(page)
