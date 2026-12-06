"""Local embedding helper with graceful fallback."""

from __future__ import annotations

import hashlib
import os
from functools import lru_cache
from typing import Optional

DEFAULT_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")


@lru_cache(maxsize=1)
def _load_model():
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(DEFAULT_MODEL)
    except Exception:
        return None


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed texts. Falls back to deterministic hash vectors if ST unavailable."""
    model = _load_model()
    if model is not None:
        vectors = model.encode(texts, show_progress_bar=False)
        return [v.tolist() for v in vectors]
    return [_hash_embed(t) for t in texts]


def _hash_embed(text: str, dim: int = 384) -> list[float]:
    """Cheap deterministic fallback embedding for offline demos."""
    vec = [0.0] * dim
    tokens = text.lower().split()
    if not tokens:
        return vec
    for tok in tokens:
        h = hashlib.sha256(tok.encode()).digest()
        for i in range(0, min(len(h), dim // 8)):
            idx = (h[i] + i * 17) % dim
            vec[idx] += 1.0
    # L2 normalize
    norm = sum(x * x for x in vec) ** 0.5 or 1.0
    return [x / norm for x in vec]


def embedding_backend() -> str:
    return "sentence-transformers" if _load_model() is not None else "hash-fallback"
