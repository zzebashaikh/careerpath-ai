"""ChromaDB vector store wrapper."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from src.timing import timed_stage

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PERSIST = ROOT / "chroma_db"


def get_persist_dir() -> Path:
    return Path(os.getenv("CHROMA_DIR", str(DEFAULT_PERSIST)))


@lru_cache(maxsize=4)
def _get_client(persist_path: str):
    """Cache PersistentClient — recreating it on every query is expensive."""
    import chromadb
    from chromadb.config import Settings

    return chromadb.PersistentClient(
        path=persist_path,
        settings=Settings(anonymized_telemetry=False),
    )


def get_collection(name: str = "career_catalog"):
    """Return a Chroma collection, or None if Chroma is unavailable."""
    try:
        with timed_stage("chroma.get_collection", detail=name):
            client = _get_client(str(get_persist_dir()))
            return client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})
    except Exception:
        return None


def upsert_documents(
    ids: list[str],
    documents: list[str],
    metadatas: list[dict[str, Any]],
    embeddings: list[list[float]],
    collection_name: str = "career_catalog",
) -> bool:
    col = get_collection(collection_name)
    if col is None:
        return False
    col.upsert(ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings)
    return True


def query_collection(
    query_embedding: list[float],
    n_results: int = 8,
    where: Optional[dict[str, Any]] = None,
    collection_name: str = "career_catalog",
) -> dict[str, Any]:
    with timed_stage("chroma.query", detail=f"n={n_results}"):
        col = get_collection(collection_name)
        if col is None:
            return {"ids": [[]], "documents": [[]], "metadatas": [[]]}
        kwargs: dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": n_results,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where
        return col.query(**kwargs)
