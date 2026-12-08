"""One small wrapper for every model call: JSON replies, retries and rate limits."""

from __future__ import annotations

import json
import logging
import os
import re
from functools import lru_cache

from langchain_openai import ChatOpenAI

from . import config

log = logging.getLogger(__name__)


@lru_cache(maxsize=8)
def _client(provider: str, model: str, max_tokens: int, temperature: float,
            reasoning: str) -> ChatOpenAI:
    s = config.provider_settings(provider, model)
    if not s["api_key"]:
        raise RuntimeError(
            f"No API key for {s['provider']}. Copy .env.example to .env and add your free key."
        )
    kwargs: dict = {}
    if reasoning:
        kwargs["reasoning_effort"] = reasoning
    return ChatOpenAI(
        model=s["model"],
        base_url=s["base_url"],
        api_key=s["api_key"],
        temperature=temperature,
        max_tokens=max_tokens,
        max_retries=8,  # backs off on 429s from free tiers
        timeout=120,
        model_kwargs={"response_format": {"type": "json_object"}},
        **kwargs,
    )


def _default_reasoning(provider: str) -> str:
    # Gemini 2.5 Flash thinks by default, which is slow and spends the free quota.
    default = "none" if provider == "gemini" else ""
    return os.getenv("LLM_REASONING", default)


def parse_json(text: str) -> dict | None:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            value = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


def chat_json(system: str, messages: list[tuple[str, str]] | str, *,
              max_tokens: int = 600, temperature: float = 0.8, retries: int = 2,
              provider: str | None = None, model: str | None = None) -> dict:
    """Send a system prompt plus messages and return the JSON object the model replies with.

    `messages` is either one user message or a list of (role, text) with role "human" or "ai".
    Returns {} if no valid JSON came back.
    """
    s = config.provider_settings(provider, model)
    turns = [("human", messages)] if isinstance(messages, str) else list(messages)
    prompt = [("system", system), *turns]
    reasoning = _default_reasoning(s["provider"])
    for attempt in range(retries + 1):
        try:
            reply = _client(s["provider"], s["model"], max_tokens, temperature, reasoning).invoke(prompt)
        except Exception as exc:  # noqa: BLE001 - network, quota or a rejected option
            if reasoning and "reasoning" in str(exc).lower():
                log.info("Model rejected reasoning_effort; retrying without it")
                reasoning = ""
                continue
            log.warning("LLM call failed (attempt %d): %s", attempt + 1, exc)
            if attempt == retries:
                raise
            continue
        parsed = parse_json(str(reply.content))
        if parsed is not None:
            return parsed
        log.warning("Invalid JSON from model (attempt %d): %.200s", attempt + 1, reply.content)
    return {}
