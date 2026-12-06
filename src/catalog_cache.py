"""Session catalog cache warmed via one MCP session (with local fallback)."""

from __future__ import annotations

from typing import Any, Optional

from src.mcp_client import warm_catalog_via_mcp
from src.mcp_server import resources as R
from src.timing import timed_stage

_CACHE: dict[str, Any] = {
    "courses_by_id": {},
    "roles": {},
    "skills": [],
    "source": "uninitialized",
}


def warm_from_mcp() -> str:
    """Populate cache with a single MCP subprocess session (list + hydrate)."""
    global _CACHE
    with timed_stage("catalog.warm_mcp") as stage:
        try:
            # Previously spawned ~5 MCP processes (list + hydrate chunks + roles).
            payload = warm_catalog_via_mcp()
            by_id = payload.get("courses_by_id") or {}
            role_map = payload.get("roles") or {}
            skills = payload.get("skills") or []
            _CACHE = {
                "courses_by_id": by_id,
                "roles": role_map,
                "skills": skills if isinstance(skills, list) else [],
                "source": "mcp",
            }
            stage.detail = f"courses={len(by_id)} roles={len(role_map)} single_session=1"
            return "mcp"
        except Exception as exc:
            warm_from_local()
            _CACHE["source"] = f"local_fallback:{type(exc).__name__}"
            stage.detail = f"fallback after {type(exc).__name__}: {exc}"
            # Do not pretend MCP succeeded — surface in cache source
            return _CACHE["source"]

def warm_from_local() -> None:
    global _CACHE
    with timed_stage("catalog.warm_local"):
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
