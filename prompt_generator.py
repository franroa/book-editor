"""prompt_generator.py — auto-generate image prompts via LLM (OpenAI, Ollama, or Gemini)."""

from __future__ import annotations

import time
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
    elif provider == "gemini":
        result = _call_gemini(page_text, config)
    else:
        raise PromptGeneratorError(
            f"Unknown prompt_generation provider: '{provider}'. "
            f"Supported: 'openai', 'ollama', 'gemini'."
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
    try:
        response = client.chat.completions.create(
            model=pg_cfg["model"],
            messages=[
                {"role": "system", "content": pg_cfg["system_prompt"]},
                {"role": "user", "content": page_text},
            ],
            temperature=0.7,
            max_tokens=150,
        )
    except Exception as exc:
        raise PromptGeneratorError(f"OpenAI API call failed: {exc}") from exc
    content: str | None = response.choices[0].message.content
    if content is None:
        raise PromptGeneratorError("OpenAI returned an empty response.")
    return content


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
    try:
        resp = requests.post(url, json=payload, timeout=300)
        resp.raise_for_status()
        return resp.json()["message"]["content"]
    except Exception as exc:
        raise PromptGeneratorError(f"Ollama API call failed: {exc}") from exc


def _call_gemini(page_text: str, config: Dict[str, Any]) -> str:
    """Call Google Gemini API with exponential backoff retry on quota errors.

    Retries up to ``max_retries`` times when the API returns a 429
    RESOURCE_EXHAUSTED error, doubling the wait time on each attempt
    (starting at ``retry_delay_s`` seconds).

    Args:
        page_text: The narrative text of the page.
        config: Loaded config dict — must have 'prompt_generation' section.

    Returns:
        The generated prompt string.

    Raises:
        PromptGeneratorError: on import failure, missing key, or exhausted retries.
    """
    try:
        import google.genai as genai  # type: ignore[import-untyped]
    except ImportError:
        raise PromptGeneratorError(
            "google-genai package not installed. Run: pip install google-genai"
        )

    pg_cfg = config["prompt_generation"]
    api_key: str | None = pg_cfg.get("gemini_api_key")
    if not api_key:
        raise PromptGeneratorError(
            "gemini_api_key not set in config.yaml. "
            "Add: prompt_generation: { gemini_api_key: your_key }"
        )

    model: str = pg_cfg.get("gemini_model", "gemini-2.0-flash")
    max_retries: int = pg_cfg.get("gemini_max_retries", 5)
    retry_delay_s: float = pg_cfg.get("gemini_retry_delay_s", 45.0)

    client = genai.Client(api_key=api_key)
    contents = [
        {"role": "user", "parts": [{"text": pg_cfg["system_prompt"]}]},
        {"role": "user", "parts": [{"text": page_text}]},
    ]

    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            response = client.models.generate_content(model=model, contents=contents)
            text: str | None = response.text
            if text is None:
                raise PromptGeneratorError("Gemini returned an empty response.")
            return text
        except Exception as exc:
            last_exc = exc
            exc_str = str(exc)
            is_quota = "429" in exc_str or "RESOURCE_EXHAUSTED" in exc_str
            if not is_quota or attempt >= max_retries:
                raise PromptGeneratorError(
                    f"Gemini API call failed (attempt {attempt + 1}/{max_retries + 1}): {exc}"
                ) from exc
            wait = retry_delay_s * (2**attempt)
            print(
                f"  [gemini] quota exceeded — waiting {wait:.0f}s before retry "
                f"({attempt + 1}/{max_retries})..."
            )
            time.sleep(wait)

    # Should never reach here, but satisfies the type checker.
    raise PromptGeneratorError(
        f"Gemini API call exhausted all retries. Last error: {last_exc}"
    )
