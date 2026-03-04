"""character_trainer.py — prepare and run kohya_ss LoRA training per character."""

from __future__ import annotations

import os
import subprocess
import sys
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
    min_images: int = 1,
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
    cfg: Dict[str, Any] = {
        "pretrained_model_name_or_path": training["base_model"],
        "resolution": f"{training['resolution']},{training['resolution']}",
        "output_dir": str(output_dir),
        "output_name": char_name,
        "train_data_dir": str(
            char_images_dir.parent
        ),  # kohya expects parent of repeats folder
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
    # Memory-saving options — only written if enabled in config
    if training.get("gradient_checkpointing"):
        cfg["gradient_checkpointing"] = True
    if training.get("xformers"):
        cfg["xformers"] = True
    if training.get("optimizer_type"):
        cfg["optimizer_type"] = training["optimizer_type"]
    if training.get("cache_text_encoder_outputs"):
        cfg["cache_text_encoder_outputs"] = True
    if training.get("network_train_unet_only"):
        cfg["network_train_unet_only"] = True
    if training.get("cpu_offload_checkpointing"):
        cfg["cpu_offload_checkpointing"] = True
    return cfg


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

        # Use SDXL-specific training script when the base model is SDXL
        base_model: str = self.config["training"]["base_model"]
        is_sdxl = "xl" in base_model.lower() or "sdxl" in base_model.lower()
        script_name = "sdxl_train_network.py" if is_sdxl else "train_network.py"

        kohya_script = self.base_path / "kohya_ss" / "sd-scripts" / script_name
        if not kohya_script.exists():
            raise TrainingError(
                f"kohya_ss not found at '{kohya_script}'. "
                f"Run: git submodule update --init --recursive"
            )

        result = subprocess.run(
            [sys.executable, str(kohya_script), f"--config_file={toml_path}"],
            check=False,
            env={
                **os.environ,
                "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            },
        )
        if result.returncode != 0:
            raise TrainingError(
                f"kohya_ss training failed for '{char_name}' "
                f"(exit code {result.returncode})"
            )

        return "ok"
