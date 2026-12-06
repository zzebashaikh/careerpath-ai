"""Semantic retrieval over the curated catalog (ChromaDB)."""

from __future__ import annotations

from typing import Any, Optional

from src.mcp_server import resources as R
from src.rag.embeddings import embed_texts
from src.rag.vector_store import query_collection


def retrieve(
    query: str,
    *,
    n_results: int = 8,
    doc_type: Optional[str] = None,
) -> list[dict[str, Any]]:
    """
    Semantic search. Returns grounded documents with metadata (catalog_id / skill_id / role_id).
    Falls back to keyword search if Chroma is empty/unavailable.
    """
    if not query or not query.strip():
        return []

    embedding = embed_texts([query])[0]
    where = {"doc_type": doc_type} if doc_type else None
    try:
        raw = query_collection(embedding, n_results=n_results, where=where)
    except Exception:
        return _keyword_fallback(query, n_results=n_results, doc_type=doc_type)

    ids = (raw.get("ids") or [[]])[0]
    docs = (raw.get("documents") or [[]])[0]
    metas = (raw.get("metadatas") or [[]])[0]
    dists = (raw.get("distances") or [[]])[0]

    if not ids:
        return _keyword_fallback(query, n_results=n_results, doc_type=doc_type)

    results = []
    for i, doc_id in enumerate(ids):
        meta = metas[i] if i < len(metas) else {}
        # Ground: if course, ensure catalog exists
        catalog_id = meta.get("catalog_id")
        if catalog_id and not R.get_course(catalog_id):
            continue
        results.append(
            {
                "id": doc_id,
                "document": docs[i] if i < len(docs) else "",
                "metadata": meta,
                "distance": dists[i] if i < len(dists) else None,
            }
        )
    return results


def retrieve_for_transition(
    *,
    target_role: str,
    gap_skills: list[str],
    background: str = "",
    n_results: int = 10,
) -> list[dict[str, Any]]:
    """Build a transition-focused retrieval query from role + gaps.

    Prefer course documents for catalog grounding; keep a few role/skill hits
    for context without crowding out course IDs.
    """
    gap_txt = ", ".join(gap_skills)
    query = (
        f"Career transition to {target_role}. "
        f"Background: {background}. "
        f"Missing skills: {gap_txt}. "
        f"Recommend relevant courses and skill definitions."
    )
    # Over-fetch then re-rank so course catalog_ids are available to the planner.
    pool = retrieve(query, n_results=max(n_results * 2, 12))
    courses = [d for d in pool if (d.get("metadata") or {}).get("doc_type") == "course"]
    others = [d for d in pool if (d.get("metadata") or {}).get("doc_type") != "course"]
    if not courses:
        # Explicit course-only pass when mixed retrieval underserves courses
        courses = retrieve(query, n_results=n_results, doc_type="course")
    merged = courses + others
    return merged[:n_results]


def _keyword_fallback(
    query: str,
    *,
    n_results: int = 8,
    doc_type: Optional[str] = None,
) -> list[dict[str, Any]]:
    q = query.lower()
    out: list[dict[str, Any]] = []
    if doc_type in (None, "course"):
        for c in R.list_courses():
            blob = f"{c['title']} {c.get('description', '')} {' '.join(c.get('skills_taught', []))}".lower()
            if any(tok in blob for tok in q.split() if len(tok) > 3):
                out.append(
                    {
                        "id": f"course::{c['catalog_id']}",
                        "document": c.get("description") or c["title"],
                        "metadata": {
                            "doc_type": "course",
                            "catalog_id": c["catalog_id"],
                            "title": c["title"],
                        },
                        "distance": None,
                        "_source": "keyword_fallback",
                    }
                )
    if doc_type in (None, "role"):
        for r in R.list_roles():
            if r["title"].lower() in q or r["id"] in q:
                out.append(
                    {
                        "id": f"role::{r['id']}",
                        "document": r.get("description") or r["title"],
                        "metadata": {"doc_type": "role", "role_id": r["id"], "title": r["title"]},
                        "distance": None,
                        "_source": "keyword_fallback",
                    }
                )
    return out[:n_results]
