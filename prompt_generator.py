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
        raise PromptGeneratorError(
            "openai package not installed. Run: pip install openai"
        )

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
        raise PromptGeneratorError(
            "requests package not installed. Run: pip install requests"
        )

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
