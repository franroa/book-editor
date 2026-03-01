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
    parser = argparse.ArgumentParser(
        description="Train LoRA models for book characters."
    )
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
