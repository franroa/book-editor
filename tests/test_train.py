import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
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
        mock_trainer_instance.train.assert_called_once_with(
            "sonic", models_dir=models_dir
        )
