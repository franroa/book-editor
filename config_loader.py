"""config_loader.py — load and validate config.yaml for the AI pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml


class ConfigError(Exception):
    pass


_REQUIRED_AI_KEYS = (
    "image_style",
    "negative_prompt",
    "prompt_generation",
    "characters",
    "training",
    "generation",
)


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
