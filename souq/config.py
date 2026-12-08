"""Settings, read from environment variables or a local .env file.

Any OpenAI-compatible endpoint works. Three free options are preset:

    LLM_PROVIDER=gemini   Google AI Studio free tier  (GEMINI_API_KEY)
    LLM_PROVIDER=groq     Groq free tier              (GROQ_API_KEY)
    LLM_PROVIDER=ollama   a local model via Ollama    (no key)
"""

from __future__ import annotations

import os
import pathlib

from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

PRESETS = {
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-3.5-flash-lite",
        "key_env": "GEMINI_API_KEY",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
        "key_env": "GROQ_API_KEY",
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "model": "qwen2.5:3b",
        "key_env": "",
    },
}


def provider_settings(provider: str | None = None, model: str | None = None) -> dict:
    """Return base_url, model and api_key for a provider (default: LLM_PROVIDER)."""
    name = (provider or os.getenv("LLM_PROVIDER", "gemini")).lower()
    if name not in PRESETS:
        raise ValueError(f"Unknown LLM_PROVIDER {name!r}; use one of {sorted(PRESETS)}")
    preset = PRESETS[name]
    key = os.getenv(preset["key_env"], "") if preset["key_env"] else "ollama"
    return {
        "provider": name,
        "base_url": os.getenv("LLM_BASE_URL", preset["base_url"]),
        "model": model or os.getenv("LLM_MODEL", preset["model"]),
        "api_key": key,
    }


SHOPS_PATH = ROOT / "data" / "shops.json"

# A seller loses patience after this many buyer messages.
MAX_ROUNDS = 10
