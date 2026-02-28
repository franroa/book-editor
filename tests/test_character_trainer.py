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
