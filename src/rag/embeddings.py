"""Local embedding helper with graceful fallback."""

from __future__ import annotations

import hashlib
import os
from functools import lru_cache
from typing import Optional

from src.timing import timed_stage

DEFAULT_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")


@lru_cache(maxsize=1)
def _load_model():
    """Load once per process — Streamlit reruns reuse this cache."""
    with timed_stage("embeddings.load_model", detail=DEFAULT_MODEL):
        try:
            from sentence_transformers import SentenceTransformer

            return SentenceTransformer(DEFAULT_MODEL)
        except Exception as exc:
            # Visible failure path; callers may use hash fallback
            import logging

            logging.getLogger("careerpath.timing").warning(
                "sentence-transformers unavailable (%s); using hash fallback", exc
            )
            return None


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed texts. Falls back to deterministic hash vectors if ST unavailable."""
    with timed_stage("embeddings.encode", detail=f"n={len(texts)}") as stage:
        model = _load_model()
        if model is not None:
            vectors = model.encode(texts, show_progress_bar=False)
            stage.detail = f"n={len(texts)} backend=sentence-transformers"
            return [v.tolist() for v in vectors]
        stage.detail = f"n={len(texts)} backend=hash-fallback"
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


def embedding_model_cached() -> bool:
    """True if the SentenceTransformer singleton is already loaded."""
    return _load_model.cache_info().hits > 0 or _load_model.cache_info().currsize > 0
