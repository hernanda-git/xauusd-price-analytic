"""Ollama local LLM client."""
from __future__ import annotations

import logging
from typing import Optional

import httpx

from config.settings import OLLAMA_BASE_URL, OLLAMA_MODEL, LLM_TIMEOUT_SECONDS

logger = logging.getLogger(__name__)


def generate(
    prompt: str,
    system: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.3,
) -> str:
    """Send a prompt to Ollama and return the full response text.

    Uses the /api/generate endpoint (non-streaming).
    """
    model = model or OLLAMA_MODEL
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": temperature},
    }
    if system:
        payload["system"] = system

    url = f"{OLLAMA_BASE_URL}/api/generate"

    try:
        resp = httpx.post(url, json=payload, timeout=LLM_TIMEOUT_SECONDS)
        resp.raise_for_status()
        data = resp.json()
        return data.get("response", "")
    except httpx.TimeoutException:
        logger.error("Ollama request timed out after %ds", LLM_TIMEOUT_SECONDS)
        return ""
    except httpx.HTTPStatusError as exc:
        logger.error("Ollama HTTP error %s: %s", exc.response.status_code, exc.response.text)
        return ""
    except Exception:
        logger.exception("Ollama request failed")
        return ""


def chat(
    messages: list[dict],
    model: Optional[str] = None,
    temperature: float = 0.3,
) -> str:
    """Send a multi-turn chat to Ollama's /api/chat endpoint."""
    model = model or OLLAMA_MODEL
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }

    url = f"{OLLAMA_BASE_URL}/api/chat"

    try:
        resp = httpx.post(url, json=payload, timeout=LLM_TIMEOUT_SECONDS)
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {}).get("content", "")
    except httpx.TimeoutException:
        logger.error("Ollama chat timed out after %ds", LLM_TIMEOUT_SECONDS)
        return ""
    except httpx.HTTPStatusError as exc:
        logger.error("Ollama chat HTTP error %s: %s", exc.response.status_code, exc.response.text)
        return ""
    except Exception:
        logger.exception("Ollama chat request failed")
        return ""


def is_available() -> bool:
    """Check if the Ollama server is reachable."""
    try:
        resp = httpx.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        return resp.status_code == 200
    except Exception:
        return False
