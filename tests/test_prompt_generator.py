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
    with patch(
        "prompt_generator._call_openai", return_value="A boy running through a forest"
    ):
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
