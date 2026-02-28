import pytest
import yaml
from pathlib import Path
from config_loader import load_config, ConfigError


MINIMAL_CONFIG = """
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
image_style: "watercolor children book"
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
    description: "A boy"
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


def test_load_config_returns_dict(tmp_path):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(MINIMAL_CONFIG)
    cfg = load_config(cfg_file)
    assert isinstance(cfg, dict)


def test_load_config_has_image_style(tmp_path):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(MINIMAL_CONFIG)
    cfg = load_config(cfg_file)
    assert cfg["image_style"] == "watercolor children book"


def test_load_config_has_characters(tmp_path):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(MINIMAL_CONFIG)
    cfg = load_config(cfg_file)
    assert "juan-jose" in cfg["characters"]
    assert cfg["characters"]["juan-jose"]["trigger_word"] == "juanjose_boy"


def test_load_config_missing_image_style_raises(tmp_path):
    data = yaml.safe_load(MINIMAL_CONFIG)
    del data["image_style"]
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(yaml.dump(data))
    with pytest.raises(ConfigError, match="image_style"):
        load_config(cfg_file)


def test_load_config_missing_characters_raises(tmp_path):
    data = yaml.safe_load(MINIMAL_CONFIG)
    del data["characters"]
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(yaml.dump(data))
    with pytest.raises(ConfigError, match="characters"):
        load_config(cfg_file)


def test_load_config_character_missing_trigger_word_raises(tmp_path):
    data = yaml.safe_load(MINIMAL_CONFIG)
    del data["characters"]["juan-jose"]["trigger_word"]
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(yaml.dump(data))
    with pytest.raises(ConfigError, match="trigger_word"):
        load_config(cfg_file)
