"""Integration test: config → prompt → generation (mocked SDXL pipeline)."""

import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from PIL import Image

pytest.importorskip("prompt_builder")
pytest.importorskip("image_generator")

from config_loader import load_config
from prompt_builder import build_prompt
from image_generator import ImageGenerator


FULL_CONFIG_YAML = """
page:
  width_pt: 612
  height_pt: 612
  bleed_pt: 8.5
draft:
  dpi: 150
  colorspace: sRGB
final:
  dpi: 300
  colorspace: CMYK
  icc_profile: icc/test.icc
defaults:
  font: fonts/test.ttf
  font_size: 24
  text_color: [255, 255, 255]
  text_opacity: 0.85
  text_position: bottom_center
  text_margin: 40
  text_box_width: 0.75
  background_color: [245, 240, 230]
image_style: "soft watercolor, children illustration"
negative_prompt: "text, watermark"
prompt_generation:
  provider: openai
  model: gpt-4o-mini
  ollama_model: llama3
  ollama_url: http://localhost:11434
  system_prompt: "You are a director."
characters:
  juan-jose:
    trigger_word: juanjose_boy
    description: "A cheerful boy"
training:
  base_model: stabilityai/stable-diffusion-xl-base-1.0
  resolution: 1024
  train_batch_size: 1
  gradient_accumulation_steps: 4
  learning_rate: 1.0e-4
  lr_scheduler: cosine
  lr_warmup_steps: 50
  max_train_steps: 800
  network_dim: 32
  network_alpha: 16
  save_every_n_steps: 200
  mixed_precision: fp16
  seed: 42
generation:
  model: stabilityai/stable-diffusion-xl-base-1.0
  steps: 30
  cfg_scale: 7.5
  width: 1024
  height: 1024
  seed: 42
"""


def test_full_pipeline_generates_image(tmp_path):
    # Write config
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(FULL_CONFIG_YAML)
    config = load_config(cfg_file)

    # Define a page
    page = {
        "type": "image_only",
        "image": str(tmp_path / "images" / "page01.tif"),
        "image_prompt": "A boy and a hedgehog running through a sunny forest",
        "characters": ["juan-jose"],
    }

    # Verify prompt builds correctly
    prompt = build_prompt(page, config)
    assert "soft watercolor" in prompt
    assert "juanjose_boy" in prompt
    assert "A boy and a hedgehog" in prompt

    # Generate with mocked pipeline
    gen = ImageGenerator(config=config, models_dir=tmp_path / "models")
    fake_image = Image.new("RGB", (1024, 1024), color=(100, 150, 200))

    with (
        patch.object(gen, "_load_pipeline", return_value=MagicMock()),
        patch.object(gen, "_run_pipeline", return_value=fake_image),
    ):
        result = gen.generate(page)

    assert result == "ok"
    assert Path(page["image"]).exists()


def test_full_pipeline_skips_already_generated(tmp_path):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(FULL_CONFIG_YAML)
    config = load_config(cfg_file)

    img_path = tmp_path / "images" / "page01.tif"
    img_path.parent.mkdir()
    img_path.write_bytes(b"already exists")

    page = {
        "type": "image_only",
        "image": str(img_path),
        "image_prompt": "A scene",
    }

    gen = ImageGenerator(config=config, models_dir=tmp_path / "models")
    with patch.object(gen, "_run_pipeline") as mock_run:
        result = gen.generate(page)

    assert result == "skipped"
    mock_run.assert_not_called()
