"""Ingest curated catalog JSON into ChromaDB with metadata."""

from __future__ import annotations

from typing import Any

from src.mcp_server import resources as R
from src.rag.embeddings import embed_texts, embedding_backend
from src.rag.vector_store import upsert_documents


def _course_docs() -> list[tuple[str, str, dict[str, Any]]]:
    docs = []
    for c in R.list_courses():
        cid = c["catalog_id"]
        text = (
            f"Course {cid}: {c['title']}. Category: {c.get('category', '')}. "
            f"Difficulty: {c.get('difficulty', '')}. "
            f"Skills taught: {', '.join(c.get('skills_taught', []))}. "
            f"Prerequisites: {', '.join(c.get('prerequisites', []) or ['none'])}. "
            f"Estimated hours: {c.get('estimated_hours')}. "
            f"Description: {c.get('description', '')}"
        )
        meta = {
            "doc_type": "course",
            "catalog_id": cid,
            "title": c["title"],
            "category": c.get("category") or "",
            "difficulty": c.get("difficulty") or "",
        }
        docs.append((f"course::{cid}", text, meta))
    return docs


def _skill_docs() -> list[tuple[str, str, dict[str, Any]]]:
    docs = []
    for s in R.all_skills_flat():
        text = (
            f"Skill {s['id']}: {s['name']} in domain {s.get('domain', '')}. "
            f"Used for career gap analysis and course matching."
        )
        meta = {
            "doc_type": "skill",
            "skill_id": s["id"],
            "name": s["name"],
            "domain": s.get("domain") or "",
        }
        docs.append((f"skill::{s['id']}", text, meta))
    return docs


def _role_docs() -> list[tuple[str, str, dict[str, Any]]]:
    docs = []
    for r in R.list_roles():
        market = R.get_job_market_skills(r["id"]) or {}
        skills_txt = ", ".join(
            f"{x['skill_name']}({x['level']}, importance={x['importance']})"
            for x in market.get("job_market_skills", [])
        )
        text = (
            f"Career role {r['id']}: {r['title']}. "
            f"Description: {r.get('description', '')}. "
            f"Job-market skills: {skills_txt}."
        )
        meta = {
            "doc_type": "role",
            "role_id": r["id"],
            "title": r["title"],
        }
        docs.append((f"role::{r['id']}", text, meta))
    return docs


def ingest_catalog() -> dict[str, Any]:
    """Build / refresh the Chroma collection from JSON catalog files."""
    all_docs = _course_docs() + _skill_docs() + _role_docs()
    ids = [d[0] for d in all_docs]
    documents = [d[1] for d in all_docs]
    metadatas = [d[2] for d in all_docs]
    embeddings = embed_texts(documents)
    ok = upsert_documents(ids, documents, metadatas, embeddings)
    return {
        "ok": ok,
        "n_documents": len(ids),
        "embedding_backend": embedding_backend(),
        "n_courses": len(_course_docs()),
        "n_skills": len(_skill_docs()),
        "n_roles": len(_role_docs()),
    }


if __name__ == "__main__":
    result = ingest_catalog()
    print(result)
