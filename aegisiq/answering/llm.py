"""answering/llm.py - optional LLM adapter (default provider='none' works fully offline)."""

import os
import httpx
from aegisiq.answering.prompts import SYSTEM_PROMPT, format_user_prompt
from aegisiq.core.config import LLM_PROVIDER
from aegisiq.core.logging import get_logger

logger = get_logger("aegisiq.llm")


def generate(sources: list[dict], question: str, provider: str | None = None) -> str | None:
    """Rephrase/combine pre-authorized sources using configured LLM, or return None in extractive mode."""
    active = (provider or LLM_PROVIDER or "none").lower()
    if active == "none" or not sources:
        return None
    prompt = format_user_prompt(sources, question)
    try:
        if active == "openai":
            return _call_openai(prompt)
        if active == "anthropic":
            return _call_anthropic(prompt)
        if active == "gemini":
            return _call_gemini(prompt)
        logger.warning("Unknown LLM provider; falling back to extractive", extra={"provider": active})
    except Exception as exc:
        logger.warning("LLM call failed; falling back to extractive", extra={"provider": active, "error": str(exc)})
    return None


def _call_openai(user_prompt: str) -> str | None:
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    resp = httpx.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "temperature": 0.0,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
        },
        timeout=15.0,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _call_anthropic(user_prompt: str) -> str | None:
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    resp = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        json={
            "model": os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
            "max_tokens": 512,
            "temperature": 0.0,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": user_prompt}],
        },
        timeout=15.0,
    )
    resp.raise_for_status()
    return resp.json()["content"][0]["text"]


def _call_gemini(user_prompt: str) -> str | None:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    resp = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key": key},
        json={
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.0},
        },
        timeout=15.0,
    )
    resp.raise_for_status()
    return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
