"""ChromaDB vector store wrapper."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PERSIST = ROOT / "chroma_db"


def get_persist_dir() -> Path:
    return Path(os.getenv("CHROMA_DIR", str(DEFAULT_PERSIST)))


def get_collection(name: str = "career_catalog"):
    """Return a Chroma collection, or None if Chroma is unavailable."""
    try:
        import chromadb
        from chromadb.config import Settings

        client = chromadb.PersistentClient(
            path=str(get_persist_dir()),
            settings=Settings(anonymized_telemetry=False),
        )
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
