"""Ollama LLM factory (local / free)."""

from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


@lru_cache(maxsize=1)
def get_chat_model():
    """Return a LangChain ChatOllama model. Falls back gracefully if unavailable."""
    from langchain_ollama import ChatOllama

    model = os.getenv("OLLAMA_MODEL", "llama3.2")
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    return ChatOllama(model=model, base_url=base_url, temperature=0.1)


def llm_available() -> bool:
    """Quick check whether Ollama is reachable."""
    try:
        import httpx

        base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        r = httpx.get(f"{base}/api/tags", timeout=2.0)
        return r.status_code == 200
    except Exception:
        return False


def parse_with_llm(prompt: str) -> str | None:
    """Best-effort LLM call; returns None if Ollama is down."""
    if not llm_available():
        return None
    try:
        model = get_chat_model()
        msg = model.invoke(prompt)
        return getattr(msg, "content", str(msg))
    except Exception:
        return None
