# AI Image Generation Pipeline Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add an AI image generation pipeline to book-editor that trains a LoRA per character (via kohya_ss) and generates page illustrations (via SDXL + diffusers) from prompts defined in `book.yaml`, ensuring visual consistency of characters across all pages.

**Architecture:** Three new entry points — `train.py` (LoRA training per character), `generate.py` (image generation per page), and the existing `build.py` (unchanged). Characters live in `characters/<name>/` with 20+ reference images each. Trained LoRAs land in `models/`. Generated images land in `images/` (named to match what `book.yaml` already references). Both `train.py` and `generate.py` are idempotent — they skip already-completed work.

**Tech Stack:** Python 3.11+, kohya_ss (git submodule, training), diffusers + SDXL (inference), OpenAI API or Ollama (prompt auto-generation), PyYAML, Pillow, pytest.

---

## Prerequisites

Before starting: confirm the working directory is `/home/froa/Projects/fran/book-editor` and all existing tests pass:

```bash
cd /home/froa/Projects/fran/book-editor
pip install -r requirements.txt
pytest tests/ -q
# Expected: 53 passed
```

---

## Task 1: Extend `config.yaml` with AI sections

**Files:**
- Modify: `config.yaml`

This adds three new top-level sections that `train.py` and `generate.py` will read. No Python code yet.

**Step 1: Add the new sections to `config.yaml`**

Append the following to `config.yaml` (after the existing `defaults:` block):

```yaml
# ── AI image generation ─────────────────────────────────────────────────────

image_style: >
  children's book illustration, soft watercolor style, warm pastel colors,
  gentle lighting, detailed background, high quality, 8.5x8.5 square format

negative_prompt: >
  text, letters, words, watermark, blurry, deformed hands, extra fingers,
  ugly, worst quality, low quality, jpeg artifacts, signature, cropped

prompt_generation:
  provider: openai          # openai | ollama
  model: gpt-4o-mini        # OpenAI model name (ignored when provider=ollama)
  ollama_model: llama3      # Ollama model name (ignored when provider=openai)
  ollama_url: http://localhost:11434
  system_prompt: >
    You are a children's book illustration director. Given a page description,
    produce a single concise image generation prompt (max 80 words) that:
    - describes the scene visually, not narratively
    - uses vivid, concrete visual details
    - is compatible with Stable Diffusion XL
    - does NOT include character names (use trigger words provided separately)
    Do not add any preamble or explanation. Output only the prompt text.

characters:
  juan-jose:
    trigger_word: juanjose_boy
    description: >
      A cheerful 6-year-old Latino boy with short dark hair, big brown eyes,
      wearing a blue backpack and a yellow t-shirt
  sonic:
    trigger_word: sonic_hedgehog
    description: >
      Sonic the Hedgehog, blue anthropomorphic hedgehog, white gloves,
      red sneakers with white straps, confident expression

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
```

**Step 2: Verify the YAML is valid**

```bash
python3 -c "import yaml; yaml.safe_load(open('config.yaml'))"
# Expected: no output (no error)
```

**Step 3: Commit**

```bash
git add config.yaml
git commit -m "feat: extend config.yaml with AI image pipeline sections"
```

---

## Task 2: `config_loader.py` — load and validate AI config

**Files:**
- Create: `config_loader.py`
- Create: `tests/test_config_loader.py`

A small module that reads `config.yaml` and exposes typed helpers. This is the foundation everything else imports.

**Step 1: Write the failing tests**

Create `tests/test_config_loader.py`:

```python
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
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/test_config_loader.py -v
# Expected: ImportError or ModuleNotFoundError (config_loader does not exist yet)
```

**Step 3: Implement `config_loader.py`**

Create `config_loader.py`:

```python
"""config_loader.py — load and validate config.yaml for the AI pipeline."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml


class ConfigError(Exception):
    pass


_REQUIRED_AI_KEYS = ("image_style", "negative_prompt", "prompt_generation", "characters", "training", "generation")


def load_config(path: str | Path = "config.yaml") -> Dict[str, Any]:
    """Load config.yaml and validate AI pipeline sections are present.

    Returns the parsed dict. Raises ConfigError if required keys are missing.
    """
    cfg = yaml.safe_load(Path(path).read_text())

    for key in _REQUIRED_AI_KEYS:
        if key not in cfg:
            raise ConfigError(f"config.yaml is missing required key: '{key}'")

    for char_name, char_data in cfg["characters"].items():
        if "trigger_word" not in char_data:
            raise ConfigError(
                f"Character '{char_name}' in config.yaml is missing 'trigger_word'"
            )

    return cfg
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/test_config_loader.py -v
# Expected: 6 passed
```

**Step 5: Run full test suite to confirm no regressions**

```bash
pytest tests/ -q
# Expected: 59 passed (53 original + 6 new)
```

**Step 6: Commit**

```bash
git add config_loader.py tests/test_config_loader.py
git commit -m "feat: add config_loader with AI pipeline validation"
```

---

## Task 3: `prompt_builder.py` — build generation prompts from book.yaml pages

**Files:**
- Create: `prompt_builder.py`
- Create: `tests/test_prompt_builder.py`

Given a page dict from `book.yaml` and the loaded config, produce the full positive prompt string (image_style prefix + page prompt + character trigger words).

**Step 1: Write the failing tests**

Create `tests/test_prompt_builder.py`:

```python
import pytest
from prompt_builder import build_prompt, PromptError


BASE_CONFIG = {
    "image_style": "soft watercolor children book illustration",
    "negative_prompt": "text, watermark",
    "characters": {
        "juan-jose": {"trigger_word": "juanjose_boy", "description": "A boy"},
        "sonic": {"trigger_word": "sonic_hedgehog", "description": "A hedgehog"},
    },
}


def test_build_prompt_includes_image_style():
    page = {"type": "image_only", "image_prompt": "A forest at dawn"}
    result = build_prompt(page, BASE_CONFIG)
    assert "soft watercolor children book illustration" in result


def test_build_prompt_includes_page_prompt():
    page = {"type": "image_only", "image_prompt": "A forest at dawn"}
    result = build_prompt(page, BASE_CONFIG)
    assert "A forest at dawn" in result


def test_build_prompt_includes_trigger_words_for_referenced_characters():
    page = {
        "type": "image_only",
        "image_prompt": "Two friends running",
        "characters": ["juan-jose", "sonic"],
    }
    result = build_prompt(page, BASE_CONFIG)
    assert "juanjose_boy" in result
    assert "sonic_hedgehog" in result


def test_build_prompt_no_trigger_word_when_no_characters():
    page = {"type": "image_only", "image_prompt": "A landscape"}
    result = build_prompt(page, BASE_CONFIG)
    assert "juanjose_boy" not in result
    assert "sonic_hedgehog" not in result


def test_build_prompt_raises_for_unknown_character():
    page = {
        "type": "image_only",
        "image_prompt": "A scene",
        "characters": ["unknown-char"],
    }
    with pytest.raises(PromptError, match="unknown-char"):
        build_prompt(page, BASE_CONFIG)


def test_build_prompt_raises_when_no_image_prompt():
    page = {"type": "image_only"}
    with pytest.raises(PromptError, match="image_prompt"):
        build_prompt(page, BASE_CONFIG)


def test_build_prompt_style_comes_before_page_prompt():
    page = {"type": "image_only", "image_prompt": "A river"}
    result = build_prompt(page, BASE_CONFIG)
    style_pos = result.index("soft watercolor")
    page_pos = result.index("A river")
    assert style_pos < page_pos
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/test_prompt_builder.py -v
# Expected: ImportError (prompt_builder does not exist yet)
```

**Step 3: Implement `prompt_builder.py`**

Create `prompt_builder.py`:

```python
"""prompt_builder.py — assemble image generation prompts from book.yaml page dicts."""
from __future__ import annotations

from typing import Any, Dict, List


class PromptError(Exception):
    pass


def build_prompt(page: Dict[str, Any], config: Dict[str, Any]) -> str:
    """Build the full positive prompt for a page.

    Format: "<image_style>, <image_prompt>, <trigger_word1>, <trigger_word2>"

    Args:
        page: A single page dict from book.yaml (may have 'image_prompt' and 'characters').
        config: The loaded config dict (must have 'image_style' and 'characters').

    Returns:
        The assembled prompt string.

    Raises:
        PromptError: if 'image_prompt' is missing from the page, or a referenced
                     character is not defined in config.
    """
    if "image_prompt" not in page:
        raise PromptError(
            f"Page is missing 'image_prompt'. Add it to book.yaml for this page."
        )

    parts: List[str] = [config["image_style"].strip()]
    parts.append(page["image_prompt"].strip())

    char_names: List[str] = page.get("characters", [])
    known_chars = config.get("characters", {})

    for char_name in char_names:
        if char_name not in known_chars:
            raise PromptError(
                f"Character '{char_name}' referenced in page is not defined in config.yaml"
            )
        trigger = known_chars[char_name]["trigger_word"]
        parts.append(trigger)

    return ", ".join(parts)
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/test_prompt_builder.py -v
# Expected: 7 passed
```

**Step 5: Run full test suite**

```bash
pytest tests/ -q
# Expected: 66 passed
```

**Step 6: Commit**

```bash
git add prompt_builder.py tests/test_prompt_builder.py
git commit -m "feat: add prompt_builder to assemble SDXL prompts from book.yaml pages"
```

---

## Task 4: `prompt_generator.py` — auto-generate `image_prompt` via LLM

**Files:**
- Create: `prompt_generator.py`
- Create: `tests/test_prompt_generator.py`

Given a page's text content, call an LLM (OpenAI or Ollama) to produce an `image_prompt`. This is used by `generate.py` when a page has text but no explicit `image_prompt`.

**Step 1: Install new dependency**

```bash
pip install openai
echo "openai>=1.0.0" >> requirements.txt
```

**Step 2: Write the failing tests**

Create `tests/test_prompt_generator.py`:

```python
import pytest
from unittest.mock import patch, MagicMock
from prompt_generator import generate_image_prompt, PromptGeneratorError


OPENAI_CONFIG = {
    "prompt_generation": {
        "provider": "openai",
        "model": "gpt-4o-mini",
        "ollama_model": "llama3",
        "ollama_url": "http://localhost:11434",
        "system_prompt": "You are a director. Output only a prompt.",
    }
}

OLLAMA_CONFIG = {
    "prompt_generation": {
        "provider": "ollama",
        "model": "gpt-4o-mini",
        "ollama_model": "llama3",
        "ollama_url": "http://localhost:11434",
        "system_prompt": "You are a director. Output only a prompt.",
    }
}


def test_generate_prompt_openai_returns_string():
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "A boy running through a forest"
    with patch("prompt_generator._call_openai", return_value="A boy running through a forest"):
        result = generate_image_prompt("A boy runs through the trees.", OPENAI_CONFIG)
    assert isinstance(result, str)
    assert len(result) > 0


def test_generate_prompt_openai_calls_correct_model():
    captured = {}
    def fake_openai(text, cfg):
        captured["model"] = cfg["prompt_generation"]["model"]
        return "some prompt"
    with patch("prompt_generator._call_openai", side_effect=fake_openai):
        generate_image_prompt("Some text", OPENAI_CONFIG)
    assert captured["model"] == "gpt-4o-mini"


def test_generate_prompt_ollama_calls_ollama():
    called = {}
    def fake_ollama(text, cfg):
        called["provider"] = "ollama"
        return "a prompt from ollama"
    with patch("prompt_generator._call_ollama", side_effect=fake_ollama):
        result = generate_image_prompt("Some text", OLLAMA_CONFIG)
    assert called.get("provider") == "ollama"
    assert result == "a prompt from ollama"


def test_generate_prompt_unknown_provider_raises():
    bad_config = {
        "prompt_generation": {
            "provider": "magic_ai",
            "system_prompt": "You are a director.",
        }
    }
    with pytest.raises(PromptGeneratorError, match="magic_ai"):
        generate_image_prompt("Some text", bad_config)


def test_generate_prompt_strips_whitespace():
    with patch("prompt_generator._call_openai", return_value="  A scene  \n"):
        result = generate_image_prompt("Text", OPENAI_CONFIG)
    assert result == "A scene"
```

**Step 3: Run tests to verify they fail**

```bash
pytest tests/test_prompt_generator.py -v
# Expected: ImportError
```

**Step 4: Implement `prompt_generator.py`**

Create `prompt_generator.py`:

```python
"""prompt_generator.py — auto-generate image prompts via LLM (OpenAI or Ollama)."""
from __future__ import annotations

from typing import Any, Dict


class PromptGeneratorError(Exception):
    pass


def generate_image_prompt(page_text: str, config: Dict[str, Any]) -> str:
    """Call an LLM to produce an image generation prompt from page text.

    Args:
        page_text: The narrative text of the page (used as user message).
        config: Loaded config dict — must have 'prompt_generation' section.

    Returns:
        The generated prompt string (stripped of leading/trailing whitespace).

    Raises:
        PromptGeneratorError: if provider is unknown or API call fails.
    """
    pg_cfg = config["prompt_generation"]
    provider = pg_cfg.get("provider", "openai")

    if provider == "openai":
        result = _call_openai(page_text, config)
    elif provider == "ollama":
        result = _call_ollama(page_text, config)
    else:
        raise PromptGeneratorError(
            f"Unknown prompt_generation provider: '{provider}'. "
            f"Supported: 'openai', 'ollama'."
        )

    return result.strip()


def _call_openai(page_text: str, config: Dict[str, Any]) -> str:
    """Call OpenAI chat completions API."""
    try:
        import openai
    except ImportError:
        raise PromptGeneratorError("openai package not installed. Run: pip install openai")

    pg_cfg = config["prompt_generation"]
    client = openai.OpenAI()  # reads OPENAI_API_KEY from environment
    response = client.chat.completions.create(
        model=pg_cfg["model"],
        messages=[
            {"role": "system", "content": pg_cfg["system_prompt"]},
            {"role": "user", "content": page_text},
        ],
        temperature=0.7,
        max_tokens=150,
    )
    return response.choices[0].message.content


def _call_ollama(page_text: str, config: Dict[str, Any]) -> str:
    """Call Ollama local API."""
    try:
        import requests
    except ImportError:
        raise PromptGeneratorError("requests package not installed. Run: pip install requests")

    pg_cfg = config["prompt_generation"]
    url = f"{pg_cfg['ollama_url']}/api/chat"
    payload = {
        "model": pg_cfg["ollama_model"],
        "messages": [
            {"role": "system", "content": pg_cfg["system_prompt"]},
            {"role": "user", "content": page_text},
        ],
        "stream": False,
    }
    resp = requests.post(url, json=payload, timeout=60)
    resp.raise_for_status()
    return resp.json()["message"]["content"]
```

**Step 5: Run tests to verify they pass**

```bash
pytest tests/test_prompt_generator.py -v
# Expected: 5 passed
```

**Step 6: Run full test suite**

```bash
pytest tests/ -q
# Expected: 71 passed
```

**Step 7: Commit**

```bash
git add prompt_generator.py tests/test_prompt_generator.py requirements.txt
git commit -m "feat: add prompt_generator for LLM-based image prompt creation"
```

---

## Task 5: `character_trainer.py` — prepare and run kohya_ss LoRA training

**Files:**
- Create: `character_trainer.py`
- Create: `tests/test_character_trainer.py`

This module handles: validating character reference images exist, writing the kohya_ss TOML config, writing `.txt` caption files, and launching the training subprocess. It skips characters whose `.safetensors` already exist in `models/`.

**Step 1: Add kohya_ss as a git submodule**

```bash
git submodule add https://github.com/bmaltais/kohya_ss.git kohya_ss
git commit -m "chore: add kohya_ss as git submodule"
```

> Note: kohya_ss is large (~1 GB). This step may take several minutes. If the network is slow, you can skip it and mock the subprocess in tests.

**Step 2: Write the failing tests**

Create `tests/test_character_trainer.py`:

```python
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from character_trainer import (
    CharacterTrainer,
    TrainingError,
    get_character_images,
    write_captions,
    build_kohya_config,
    model_exists,
)


BASE_CONFIG = {
    "characters": {
        "juan-jose": {
            "trigger_word": "juanjose_boy",
            "description": "A cheerful boy",
        }
    },
    "training": {
        "base_model": "stabilityai/stable-diffusion-xl-base-1.0",
        "resolution": 1024,
        "train_batch_size": 1,
        "gradient_accumulation_steps": 4,
        "learning_rate": 1.0e-4,
        "lr_scheduler": "cosine",
        "lr_warmup_steps": 50,
        "max_train_steps": 800,
        "network_dim": 32,
        "network_alpha": 16,
        "save_every_n_steps": 200,
        "mixed_precision": "fp16",
        "seed": 42,
    },
}


def test_get_character_images_returns_list(tmp_path):
    char_dir = tmp_path / "characters" / "juan-jose"
    char_dir.mkdir(parents=True)
    for i in range(3):
        (char_dir / f"img{i}.jpg").write_bytes(b"fake")
    images = get_character_images("juan-jose", base_path=tmp_path)
    assert len(images) == 3


def test_get_character_images_raises_if_dir_missing(tmp_path):
    with pytest.raises(TrainingError, match="juan-jose"):
        get_character_images("juan-jose", base_path=tmp_path)


def test_get_character_images_raises_if_too_few(tmp_path):
    char_dir = tmp_path / "characters" / "juan-jose"
    char_dir.mkdir(parents=True)
    (char_dir / "img0.jpg").write_bytes(b"fake")
    with pytest.raises(TrainingError, match="minimum"):
        get_character_images("juan-jose", base_path=tmp_path, min_images=5)


def test_write_captions_creates_txt_files(tmp_path):
    char_dir = tmp_path / "characters" / "juan-jose"
    char_dir.mkdir(parents=True)
    images = []
    for i in range(3):
        img = char_dir / f"img{i}.jpg"
        img.write_bytes(b"fake")
        images.append(img)
    write_captions(images, trigger_word="juanjose_boy", description="A cheerful boy")
    for img in images:
        caption_file = img.with_suffix(".txt")
        assert caption_file.exists()
        assert "juanjose_boy" in caption_file.read_text()


def test_model_exists_returns_false_when_missing(tmp_path):
    assert not model_exists("juan-jose", models_dir=tmp_path)


def test_model_exists_returns_true_when_present(tmp_path):
    (tmp_path / "juan-jose.safetensors").write_bytes(b"fake")
    assert model_exists("juan-jose", models_dir=tmp_path)


def test_build_kohya_config_contains_required_keys(tmp_path):
    char_dir = tmp_path / "characters" / "juan-jose"
    char_dir.mkdir(parents=True)
    cfg = build_kohya_config(
        char_name="juan-jose",
        char_images_dir=char_dir,
        output_dir=tmp_path / "models",
        config=BASE_CONFIG,
    )
    assert "pretrained_model_name_or_path" in cfg
    assert "max_train_steps" in cfg
    assert cfg["network_dim"] == 32


def test_trainer_skips_already_trained_character(tmp_path):
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    (models_dir / "juan-jose.safetensors").write_bytes(b"fake")
    trainer = CharacterTrainer(config=BASE_CONFIG, base_path=tmp_path)
    # Should not raise even though character images dir doesn't exist
    result = trainer.train("juan-jose", models_dir=models_dir)
    assert result == "skipped"
```

**Step 3: Run tests to verify they fail**

```bash
pytest tests/test_character_trainer.py -v
# Expected: ImportError
```

**Step 4: Implement `character_trainer.py`**

Create `character_trainer.py`:

```python
"""character_trainer.py — prepare and run kohya_ss LoRA training per character."""
from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any, Dict, List

try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib  # pip install tomli for Python < 3.11
    except ImportError:
        tomllib = None  # type: ignore


class TrainingError(Exception):
    pass


def get_character_images(
    char_name: str,
    base_path: str | Path = ".",
    min_images: int = 10,
) -> List[Path]:
    """Return list of image paths for a character.

    Raises TrainingError if the directory is missing or has fewer than min_images.
    """
    char_dir = Path(base_path) / "characters" / char_name
    if not char_dir.is_dir():
        raise TrainingError(
            f"Character directory not found: '{char_dir}'. "
            f"Create it and add at least {min_images} reference images."
        )
    extensions = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}
    images = [p for p in char_dir.iterdir() if p.suffix.lower() in extensions]
    if len(images) < min_images:
        raise TrainingError(
            f"Character '{char_name}' has {len(images)} images "
            f"(minimum {min_images} required for good LoRA training)."
        )
    return sorted(images)


def write_captions(images: List[Path], trigger_word: str, description: str) -> None:
    """Write a .txt caption file next to each image.

    Caption format: "<trigger_word>, <description>"
    """
    caption = f"{trigger_word}, {description}"
    for img_path in images:
        caption_path = img_path.with_suffix(".txt")
        caption_path.write_text(caption)


def model_exists(char_name: str, models_dir: str | Path = "models") -> bool:
    """Return True if a trained LoRA .safetensors file already exists."""
    return (Path(models_dir) / f"{char_name}.safetensors").exists()


def build_kohya_config(
    char_name: str,
    char_images_dir: Path,
    output_dir: Path,
    config: Dict[str, Any],
) -> Dict[str, Any]:
    """Build a dict of kohya_ss training parameters.

    This dict is written to a TOML file that kohya_ss reads via --config_file.
    """
    training = config["training"]
    return {
        "pretrained_model_name_or_path": training["base_model"],
        "resolution": f"{training['resolution']},{training['resolution']}",
        "output_dir": str(output_dir),
        "output_name": char_name,
        "train_data_dir": str(char_images_dir.parent),  # kohya expects parent of repeats folder
        "network_module": "networks.lora",
        "network_dim": training["network_dim"],
        "network_alpha": training["network_alpha"],
        "learning_rate": training["learning_rate"],
        "lr_scheduler": training["lr_scheduler"],
        "lr_warmup_steps": training["lr_warmup_steps"],
        "max_train_steps": training["max_train_steps"],
        "train_batch_size": training["train_batch_size"],
        "gradient_accumulation_steps": training["gradient_accumulation_steps"],
        "mixed_precision": training["mixed_precision"],
        "seed": training["seed"],
        "save_every_n_epochs": None,
        "save_every_n_steps": training["save_every_n_steps"],
        "caption_extension": ".txt",
        "enable_bucket": True,
    }


class CharacterTrainer:
    """Orchestrates LoRA training for a single character."""

    def __init__(self, config: Dict[str, Any], base_path: str | Path = "."):
        self.config = config
        self.base_path = Path(base_path)

    def train(
        self,
        char_name: str,
        models_dir: str | Path = "models",
        training_dir: str | Path = "training",
        dry_run: bool = False,
    ) -> str:
        """Train a LoRA for char_name.

        Returns:
            'skipped' — model already exists
            'ok'      — training completed successfully

        Raises:
            TrainingError: if validation fails or training subprocess fails.
        """
        models_dir = Path(models_dir)

        # Idempotent: skip if model already trained
        if model_exists(char_name, models_dir=models_dir):
            return "skipped"

        char_config = self.config["characters"][char_name]
        images = get_character_images(char_name, base_path=self.base_path)
        write_captions(
            images,
            trigger_word=char_config["trigger_word"],
            description=char_config.get("description", ""),
        )

        # kohya_ss expects images in: <train_data_dir>/<repeats>_<concept>/
        repeats = 20
        char_dir = self.base_path / "characters" / char_name
        concept_dir = char_dir / f"{repeats}_{char_name}"
        concept_dir.mkdir(exist_ok=True)
        for img in images:
            dest = concept_dir / img.name
            if not dest.exists():
                dest.symlink_to(img.resolve())
            # also symlink caption
            cap_src = img.with_suffix(".txt")
            cap_dst = concept_dir / cap_src.name
            if cap_src.exists() and not cap_dst.exists():
                cap_dst.symlink_to(cap_src.resolve())

        models_dir.mkdir(parents=True, exist_ok=True)
        training_dir_path = Path(training_dir) / char_name
        training_dir_path.mkdir(parents=True, exist_ok=True)

        kohya_cfg = build_kohya_config(
            char_name=char_name,
            char_images_dir=concept_dir,
            output_dir=models_dir,
            config=self.config,
        )

        # Write TOML config for kohya_ss
        import tomli_w  # pip install tomli-w
        toml_path = training_dir_path / "train_config.toml"
        with open(toml_path, "wb") as f:
            tomli_w.dump({k: v for k, v in kohya_cfg.items() if v is not None}, f)

        if dry_run:
            return "ok"

        kohya_script = self.base_path / "kohya_ss" / "train_network.py"
        if not kohya_script.exists():
            raise TrainingError(
                f"kohya_ss not found at '{kohya_script}'. "
                f"Run: git submodule update --init --recursive"
            )

        result = subprocess.run(
            [sys.executable, str(kohya_script), f"--config_file={toml_path}"],
            check=False,
        )
        if result.returncode != 0:
            raise TrainingError(
                f"kohya_ss training failed for '{char_name}' "
                f"(exit code {result.returncode})"
            )

        return "ok"
```

**Step 5: Install tomli-w**

```bash
pip install tomli-w
echo "tomli-w>=1.0.0" >> requirements.txt
```

**Step 6: Run tests to verify they pass**

```bash
pytest tests/test_character_trainer.py -v
# Expected: 8 passed
```

**Step 7: Run full test suite**

```bash
pytest tests/ -q
# Expected: 79 passed
```

**Step 8: Commit**

```bash
git add character_trainer.py tests/test_character_trainer.py requirements.txt
git commit -m "feat: add character_trainer for kohya_ss LoRA training"
```

---

## Task 6: `image_generator.py` — generate page images via SDXL + diffusers

**Files:**
- Create: `image_generator.py`
- Create: `tests/test_image_generator.py`

Loads the SDXL pipeline once, applies a LoRA if the page has characters, and generates a 1024×1024 image. Skips pages whose output image already exists.

**Step 1: Install new dependencies**

```bash
pip install diffusers transformers accelerate
echo "diffusers>=0.26.0" >> requirements.txt
echo "transformers>=4.37.0" >> requirements.txt
echo "accelerate>=0.27.0" >> requirements.txt
```

**Step 2: Write the failing tests**

Create `tests/test_image_generator.py`:

```python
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
```

**Step 3: Run tests to verify they fail**

```bash
pytest tests/test_image_generator.py -v
# Expected: ImportError
```

**Step 4: Implement `image_generator.py`**

Create `image_generator.py`:

```python
"""image_generator.py — generate page images via SDXL + diffusers LoRA."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from prompt_builder import build_prompt, PromptError


class GenerationError(Exception):
    pass


def output_path_for_page(page: Dict[str, Any]) -> Optional[Path]:
    """Return the output image path for a page, or None if the page has no image field."""
    img = page.get("image")
    return Path(img) if img else None


class ImageGenerator:
    """Generates images for book pages using SDXL + LoRA via diffusers."""

    def __init__(self, config: Dict[str, Any], models_dir: str | Path = "models"):
        self.config = config
        self.models_dir = Path(models_dir)
        self._pipeline = None  # lazy-loaded on first generate() call

    def _load_pipeline(self) -> Any:
        """Lazy-load the SDXL pipeline (expensive: ~10 seconds, ~6 GB VRAM)."""
        try:
            import torch
            from diffusers import StableDiffusionXLPipeline
        except ImportError:
            raise GenerationError(
                "diffusers/torch not installed. Run: pip install diffusers transformers accelerate torch"
            )

        gen_cfg = self.config["generation"]
        pipe = StableDiffusionXLPipeline.from_pretrained(
            gen_cfg["model"],
            torch_dtype=torch.float16,
            use_safetensors=True,
        )
        device = "cuda" if torch.cuda.is_available() else "cpu"
        pipe = pipe.to(device)
        return pipe

    def _load_lora_for_characters(self, pipeline: Any, char_names: list[str]) -> None:
        """Load LoRA weights for the listed characters into the pipeline."""
        for char_name in char_names:
            lora_path = self.models_dir / f"{char_name}.safetensors"
            if not lora_path.exists():
                raise GenerationError(
                    f"LoRA not found for character '{char_name}': '{lora_path}'. "
                    f"Run train.py first."
                )
            pipeline.load_lora_weights(str(lora_path), adapter_name=char_name)

        if char_names:
            pipeline.set_adapters(char_names)

    def _run_pipeline(self, prompt: str, negative_prompt: str, page: Dict[str, Any]) -> Any:
        """Run the diffusers pipeline and return a PIL Image."""
        import torch

        if self._pipeline is None:
            self._pipeline = self._load_pipeline()

        char_names = page.get("characters", [])
        self._load_lora_for_characters(self._pipeline, char_names)

        gen_cfg = self.config["generation"]
        generator = torch.Generator().manual_seed(gen_cfg["seed"])
        result = self._pipeline(
            prompt=prompt,
            negative_prompt=negative_prompt,
            num_inference_steps=gen_cfg["steps"],
            guidance_scale=gen_cfg["cfg_scale"],
            width=gen_cfg["width"],
            height=gen_cfg["height"],
            generator=generator,
        )
        return result.images[0]

    def generate(self, page: Dict[str, Any]) -> str:
        """Generate the image for a page.

        Returns:
            'skipped' — output image already exists
            'ok'      — image generated and saved

        Raises:
            GenerationError: if no image path on page, LoRA missing, or pipeline fails.
        """
        out_path = output_path_for_page(page)
        if out_path is None:
            raise GenerationError(
                f"Page type '{page.get('type')}' has no image path — "
                f"generation skipped (no image field). "
                f"Only image_only, image_with_text, spread, and cover pages are generated."
            )

        # Idempotent: skip if already generated
        if out_path.exists():
            return "skipped"

        try:
            prompt = build_prompt(page, self.config)
        except PromptError as e:
            raise GenerationError(str(e)) from e

        negative_prompt = self.config.get("negative_prompt", "")
        image = self._run_pipeline(prompt, negative_prompt, page)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(str(out_path))
        return "ok"
```

**Step 5: Run tests to verify they pass**

```bash
pytest tests/test_image_generator.py -v
# Expected: 5 passed
```

**Step 6: Run full test suite**

```bash
pytest tests/ -q
# Expected: 84 passed
```

**Step 7: Commit**

```bash
git add image_generator.py tests/test_image_generator.py requirements.txt
git commit -m "feat: add image_generator for SDXL page image generation"
```

---

## Task 7: `train.py` — CLI entry point for LoRA training

**Files:**
- Create: `train.py`
- Create: `tests/test_train.py`

CLI that reads `book.yaml` + `config.yaml`, finds all characters referenced in pages, and trains a LoRA for each that doesn't have a model yet.

**Step 1: Write the failing tests**

Create `tests/test_train.py`:

```python
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, call
import sys


def test_train_imports_without_error():
    import train  # noqa: F401


def test_train_main_skips_characters_already_trained(tmp_path, capsys):
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    (models_dir / "juan-jose.safetensors").write_bytes(b"fake")

    mock_config = {
        "characters": {
            "juan-jose": {"trigger_word": "juanjose_boy", "description": "A boy"}
        },
        "training": {
            "base_model": "stabilityai/stable-diffusion-xl-base-1.0",
            "resolution": 1024,
            "train_batch_size": 1,
            "gradient_accumulation_steps": 4,
            "learning_rate": 1.0e-4,
            "lr_scheduler": "cosine",
            "lr_warmup_steps": 50,
            "max_train_steps": 800,
            "network_dim": 32,
            "network_alpha": 16,
            "save_every_n_steps": 200,
            "mixed_precision": "fp16",
            "seed": 42,
        },
    }

    from train import run_training
    with patch("train.CharacterTrainer") as MockTrainer:
        mock_trainer_instance = MagicMock()
        mock_trainer_instance.train.return_value = "skipped"
        MockTrainer.return_value = mock_trainer_instance
        run_training(
            char_names=["juan-jose"],
            config=mock_config,
            models_dir=models_dir,
        )
        mock_trainer_instance.train.assert_called_once_with(
            "juan-jose", models_dir=models_dir
        )

    captured = capsys.readouterr()
    assert "juan-jose" in captured.out


def test_train_main_trains_missing_characters(tmp_path, capsys):
    models_dir = tmp_path / "models"
    models_dir.mkdir()

    mock_config = {
        "characters": {
            "sonic": {"trigger_word": "sonic_hedgehog", "description": "A hedgehog"}
        },
        "training": {
            "base_model": "stabilityai/stable-diffusion-xl-base-1.0",
            "resolution": 1024,
            "train_batch_size": 1,
            "gradient_accumulation_steps": 4,
            "learning_rate": 1.0e-4,
            "lr_scheduler": "cosine",
            "lr_warmup_steps": 50,
            "max_train_steps": 800,
            "network_dim": 32,
            "network_alpha": 16,
            "save_every_n_steps": 200,
            "mixed_precision": "fp16",
            "seed": 42,
        },
    }

    from train import run_training
    with patch("train.CharacterTrainer") as MockTrainer:
        mock_trainer_instance = MagicMock()
        mock_trainer_instance.train.return_value = "ok"
        MockTrainer.return_value = mock_trainer_instance
        run_training(
            char_names=["sonic"],
            config=mock_config,
            models_dir=models_dir,
        )
        mock_trainer_instance.train.assert_called_once_with("sonic", models_dir=models_dir)
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/test_train.py -v
# Expected: ImportError
```

**Step 3: Implement `train.py`**

Create `train.py`:

```python
"""train.py — CLI entry point for LoRA character training.

Usage:
    python train.py                          # trains all characters in config.yaml
    python train.py --characters juan-jose   # trains specific character(s)
    python train.py --dry-run               # validate setup without training
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List

from character_trainer import CharacterTrainer, TrainingError
from config_loader import load_config, ConfigError


def run_training(
    char_names: List[str],
    config: Dict[str, Any],
    models_dir: Path = Path("models"),
    base_path: Path = Path("."),
    dry_run: bool = False,
) -> None:
    """Train LoRA models for the specified characters."""
    trainer = CharacterTrainer(config=config, base_path=base_path)
    for char_name in char_names:
        print(f"[train] Character: {char_name} ... ", end="", flush=True)
        result = trainer.train(char_name, models_dir=models_dir)
        print(result)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train LoRA models for book characters.")
    parser.add_argument(
        "--characters",
        nargs="+",
        help="Character names to train (default: all in config.yaml)",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml (default: config.yaml)",
    )
    parser.add_argument(
        "--models-dir",
        default="models",
        help="Directory to save trained .safetensors files (default: models/)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate setup without running actual training",
    )
    args = parser.parse_args()

    try:
        config = load_config(args.config)
    except ConfigError as e:
        print(f"[train] Config error: {e}", file=sys.stderr)
        sys.exit(1)

    char_names = args.characters or list(config["characters"].keys())
    models_dir = Path(args.models_dir)

    try:
        run_training(
            char_names=char_names,
            config=config,
            models_dir=models_dir,
            dry_run=args.dry_run,
        )
    except TrainingError as e:
        print(f"[train] Training error: {e}", file=sys.stderr)
        sys.exit(1)

    print("[train] Done.")


if __name__ == "__main__":
    main()
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/test_train.py -v
# Expected: 3 passed
```

**Step 5: Run full test suite**

```bash
pytest tests/ -q
# Expected: 87 passed
```

**Step 6: Commit**

```bash
git add train.py tests/test_train.py
git commit -m "feat: add train.py CLI for LoRA character training"
```

---

## Task 8: `generate.py` — CLI entry point for image generation

**Files:**
- Create: `generate.py`
- Create: `tests/test_generate.py`

CLI that reads `book.yaml` + `config.yaml`, iterates pages that have an `image` field, and calls `ImageGenerator.generate()` for each. Pages without `image_prompt` can auto-generate one via `prompt_generator.py` if text is present.

**Step 1: Write the failing tests**

Create `tests/test_generate.py`:

```python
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
            {"type": "image_only", "image": "images/p1.tif", "image_prompt": "A forest"},
            {"type": "text_only", "text": "Some text"},  # no image field — should be skipped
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
    with patch("generate.ImageGenerator") as MockGen, \
         patch("generate.generate_image_prompt", return_value="auto-generated prompt") as mock_llm:
        mock_gen_instance = MagicMock()
        mock_gen_instance.generate.return_value = "ok"
        MockGen.return_value = mock_gen_instance
        run_generation(book=book, config=mock_config, auto_prompt=True)
        mock_llm.assert_called_once()
        # The page passed to generate() should now have image_prompt set
        call_args = mock_gen_instance.generate.call_args
        page_arg = call_args[0][0]
        assert page_arg.get("image_prompt") == "auto-generated prompt"
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/test_generate.py -v
# Expected: ImportError
```

**Step 3: Implement `generate.py`**

Create `generate.py`:

```python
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
                print(f"[generate] Auto-prompting {page_label} ... ", end="", flush=True)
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
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/test_generate.py -v
# Expected: 4 passed
```

**Step 5: Run full test suite**

```bash
pytest tests/ -q
# Expected: 91 passed
```

**Step 6: Commit**

```bash
git add generate.py tests/test_generate.py
git commit -m "feat: add generate.py CLI for AI image generation"
```

---

## Task 9: Update `Makefile` and `.gitignore`

**Files:**
- Modify: `Makefile`
- Modify: `.gitignore`

**Step 1: Read the existing Makefile**

```bash
cat Makefile
```

**Step 2: Add new targets to Makefile**

Add after the existing targets:

```makefile
# AI image pipeline
train: ## Train LoRA models for all characters
	python train.py

generate: ## Generate page images from book.yaml prompts
	python generate.py

generate-auto: ## Generate page images, auto-creating missing prompts via LLM
	python generate.py --auto-prompt

# Full pipeline: train → generate → draft
pipeline: train generate draft
```

**Step 3: Update `.gitignore`**

Add to `.gitignore`:

```
# AI pipeline outputs (large files)
models/
training/
kohya_ss/

# Generated images (regeneratable)
images/page*.tif
images/page*.jpg
images/spread*.tif
images/cover.tif
images/back_cover.tif
```

> **Note:** If the images/ directory already has committed images, do NOT add them to .gitignore (they are not generated). Only add the gitignore entries for files that will be machine-generated.

**Step 4: Commit**

```bash
git add Makefile .gitignore
git commit -m "chore: update Makefile and .gitignore for AI pipeline"
```

---

## Task 10: Integration smoke test

**Files:**
- Create: `tests/test_integration_pipeline.py`

A minimal integration test that exercises the full chain: config loading → prompt building → generation (mocked pipeline) → file saved.

**Step 1: Write the test**

Create `tests/test_integration_pipeline.py`:

```python
"""Integration test: config → prompt → generation (mocked SDXL pipeline)."""
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from PIL import Image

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

    with patch.object(gen, "_load_pipeline", return_value=MagicMock()), \
         patch.object(gen, "_run_pipeline", return_value=fake_image):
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
```

**Step 2: Run the integration tests**

```bash
pytest tests/test_integration_pipeline.py -v
# Expected: 2 passed
```

**Step 3: Run the complete test suite**

```bash
pytest tests/ -q
# Expected: 93 passed (all original + all new)
```

**Step 4: Commit**

```bash
git add tests/test_integration_pipeline.py
git commit -m "test: add integration test for full AI image pipeline"
```

---

## Task 11: Final verification

**Step 1: Run all tests one last time**

```bash
pytest tests/ -v 2>&1 | tail -20
# Expected: all passed, 0 failures
```

**Step 2: Verify CLI entry points work (dry run)**

```bash
python train.py --help
python generate.py --help
```

**Step 3: Verify YAML is still valid**

```bash
python3 -c "import yaml; yaml.safe_load(open('config.yaml'))"
python3 -c "import yaml; yaml.safe_load(open('book.yaml'))"
```

**Step 4: Final commit**

```bash
git add .
git status  # verify nothing unexpected is staged
git commit -m "feat: complete AI image generation pipeline (train.py + generate.py)"
```

---

## Summary of new files

| File | Purpose |
|------|---------|
| `config_loader.py` | Load + validate config.yaml AI sections |
| `prompt_builder.py` | Assemble SDXL prompt from page + config |
| `prompt_generator.py` | LLM-based prompt auto-generation (OpenAI/Ollama) |
| `character_trainer.py` | kohya_ss LoRA training per character |
| `image_generator.py` | SDXL image generation via diffusers |
| `train.py` | CLI: `python train.py` |
| `generate.py` | CLI: `python generate.py` |
| `tests/test_config_loader.py` | 6 tests |
| `tests/test_prompt_builder.py` | 7 tests |
| `tests/test_prompt_generator.py` | 5 tests |
| `tests/test_character_trainer.py` | 8 tests |
| `tests/test_image_generator.py` | 5 tests |
| `tests/test_train.py` | 3 tests |
| `tests/test_generate.py` | 4 tests |
| `tests/test_integration_pipeline.py` | 2 tests |

**Total new tests: 40** (existing 53 → target 93 passing)

## Workflow after implementation

```bash
# 1. Add character reference images
mkdir -p characters/juan-jose characters/sonic
# copy 20+ reference images into each folder

# 2. Train LoRAs (one-time per character, ~30 min on GPU)
python train.py

# 3. Add image_prompt to pages in book.yaml that need images
# OR use --auto-prompt to generate them via LLM

# 4. Generate all page images
python generate.py --auto-prompt

# 5. Build the PDF
make draft    # quick review
make final    # print-ready
```
