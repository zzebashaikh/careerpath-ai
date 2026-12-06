"""Session catalog cache warmed via one MCP session (with local fallback)."""

from __future__ import annotations

from typing import Any, Optional

from src.mcp_client import call_mcp_tools_batch
from src.mcp_server import resources as R

_CACHE: dict[str, Any] = {
    "courses_by_id": {},
    "roles": {},
    "skills": [],
    "source": "uninitialized",
}


def warm_from_mcp() -> str:
    """Populate cache with a single MCP session (list + hydrate)."""
    global _CACHE
    try:
        # First batch: lists
        courses, roles, skills = call_mcp_tools_batch(
            [
                ("list_courses", {}),
                ("list_roles", {}),
                ("list_skills", {}),
            ]
        )
        by_id: dict[str, dict] = {}
        if isinstance(courses, list):
            hydrate_calls = [
                ("get_course", {"catalog_id": c["catalog_id"]})
                for c in courses
                if c.get("catalog_id")
            ]
            # Batch hydrate in chunks of 20 within one session each batch
            fulls = []
            for i in range(0, len(hydrate_calls), 25):
                chunk = hydrate_calls[i : i + 25]
                fulls.extend(call_mcp_tools_batch(chunk))
            for full in fulls:
                if isinstance(full, dict) and full.get("catalog_id") and not full.get("error"):
                    by_id[full["catalog_id"]] = full

        role_map: dict[str, Any] = {}
        if isinstance(roles, list):
            role_calls = [
                ("get_job_market_skills", {"role_id": r["id"]})
                for r in roles
                if r.get("id")
            ]
            role_results = call_mcp_tools_batch(role_calls) if role_calls else []
            for r, req in zip([x for x in roles if x.get("id")], role_results):
                role_map[r["id"]] = req if isinstance(req, dict) else r

        _CACHE = {
            "courses_by_id": by_id,
            "roles": role_map,
            "skills": skills if isinstance(skills, list) else [],
            "source": "mcp",
        }
        return "mcp"
    except Exception as exc:
        warm_from_local()
        _CACHE["source"] = f"local_fallback:{type(exc).__name__}"
        return _CACHE["source"]


def warm_from_local() -> None:
    global _CACHE
    by_id = {c["catalog_id"]: c for c in R.list_courses()}
    roles = {r["id"]: R.get_job_market_skills(r["id"]) for r in R.list_roles()}
    _CACHE = {
        "courses_by_id": by_id,
        "roles": roles,
        "skills": R.all_skills_flat(),
        "source": "local",
    }


def ensure_warm(prefer_mcp: bool = True) -> str:
    if _CACHE.get("courses_by_id") and _CACHE.get("source") != "uninitialized":
        return str(_CACHE.get("source"))
    if prefer_mcp:
        return warm_from_mcp()
    warm_from_local()
    return "local"


def reset_cache() -> None:
    global _CACHE
    _CACHE = {
        "courses_by_id": {},
        "roles": {},
        "skills": [],
        "source": "uninitialized",
    }


def get_course(catalog_id: str) -> Optional[dict]:
    ensure_warm(prefer_mcp=False)  # use already-warmed or local; MCP warm is explicit
    if not _CACHE.get("courses_by_id"):
        warm_from_local()
    return _CACHE["courses_by_id"].get(catalog_id) or R.get_course(catalog_id)


def list_courses() -> list[dict]:
    ensure_warm(prefer_mcp=False)
    if not _CACHE.get("courses_by_id"):
        warm_from_local()
    return list(_CACHE["courses_by_id"].values()) or R.list_courses()


def search_by_skill(skill_id: str) -> list[dict]:
    return [c for c in list_courses() if skill_id in c.get("skills_taught", [])]


def get_role_market(role_id: str) -> Optional[dict]:
    ensure_warm(prefer_mcp=False)
    if not _CACHE.get("roles"):
        warm_from_local()
    return _CACHE["roles"].get(role_id) or R.get_job_market_skills(role_id)


def cache_source() -> str:
    return str(_CACHE.get("source", "uninitialized"))
