"""LangChain tool: search courses via MCP."""

from __future__ import annotations

import json

from langchain_core.tools import tool

from src.mcp_client import mcp_or_local
from src.mcp_server import resources as R


@tool
def course_search(query: str) -> str:
    """Search the curated course catalog by keyword/query via MCP."""

    def local():
        q = (query or "").lower()
        hits = []
        for c in R.list_courses():
            blob = f"{c['title']} {c.get('description','')} {' '.join(c.get('skills_taught',[]))}".lower()
            if q in blob or any(t in blob for t in q.split() if len(t) > 3):
                hits.append(c)
        return hits

    data = mcp_or_local("search_courses", {"query": query}, local_fn=local)
    return json.dumps(data, indent=2)


def search_courses_for_skills(skill_ids: list[str]) -> list[dict]:
    """Collect courses that teach any of the gap skills from MCP-warmed cache."""
    from src import catalog_cache

    found: dict[str, dict] = {}
    for sid in skill_ids:
        for c in catalog_cache.search_by_skill(sid) or R.search_courses_by_skill(sid):
            found[c["catalog_id"]] = c
    return list(found.values())
