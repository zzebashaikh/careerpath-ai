"""Load and query Coursera catalog / skill taxonomy / role requirements."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = ROOT / "data"


def _load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_data_dir() -> Path:
    import os

    return Path(os.getenv("DATA_DIR", str(DEFAULT_DATA_DIR)))


@lru_cache(maxsize=1)
def load_skills() -> dict[str, Any]:
    return _load_json(get_data_dir() / "skills.json")


@lru_cache(maxsize=1)
def load_courses() -> dict[str, Any]:
    return _load_json(get_data_dir() / "courses.json")


@lru_cache(maxsize=1)
def load_roles() -> dict[str, Any]:
    return _load_json(get_data_dir() / "roles.json")


def all_skills_flat() -> list[dict[str, Any]]:
    skills: list[dict[str, Any]] = []
    for domain in load_skills().get("domains", []):
        for s in domain.get("skills", []):
            skills.append(dict(s))
    return skills


def skill_by_id(skill_id: str) -> Optional[dict[str, Any]]:
    for s in all_skills_flat():
        if s["id"] == skill_id:
            return s
    return None


def skill_name(skill_id: str) -> str:
    s = skill_by_id(skill_id)
    return s["name"] if s else skill_id


def list_courses() -> list[dict[str, Any]]:
    return list(load_courses().get("courses", []))


def get_course(catalog_id: str) -> Optional[dict[str, Any]]:
    for c in list_courses():
        if c["catalog_id"] == catalog_id:
            return c
    return None


def search_courses_by_skill(skill_id: str) -> list[dict[str, Any]]:
    return [c for c in list_courses() if skill_id in c.get("skills_taught", [])]


def get_skill_taxonomy() -> dict[str, Any]:
    return load_skills()


def list_roles() -> list[dict[str, Any]]:
    return list(load_roles().get("roles", []))


def get_role(role_id: str) -> Optional[dict[str, Any]]:
    for r in list_roles():
        if r["id"] == role_id:
            return r
    return None


def get_role_requirements(role_id: str) -> Optional[dict[str, Any]]:
    role = get_role(role_id)
    if not role:
        return None
    return {
        "role_id": role["id"],
        "title": role["title"],
        "seniority": role.get("seniority"),
        "required_skills": role.get("required_skills", []),
    }


def get_job_market_skills(role_id: str) -> Optional[dict[str, Any]]:
    """Job-market skill requirements with importance weights."""
    req = get_role_requirements(role_id)
    if not req:
        return None
    enriched = []
    for item in req["required_skills"]:
        sid = item["skill_id"]
        enriched.append(
            {
                "skill_id": sid,
                "skill_name": skill_name(sid),
                "level": item["level"],
                "importance": item.get("importance", 0.5),
            }
        )
    return {
        "role_id": req["role_id"],
        "title": req["title"],
        "job_market_skills": enriched,
    }


def catalog_ids() -> set[str]:
    return {c["catalog_id"] for c in list_courses()}


def resolve_skill_ids_from_text(text: str) -> list[str]:
    """Simple keyword matcher for free-text skill mentions → taxonomy IDs."""
    import re

    if not text:
        return []
    lower = text.lower()
    found: list[str] = []

    def _has(phrase: str) -> bool:
        phrase = phrase.strip().lower()
        if not phrase:
            return False
        # Always require word boundaries to avoid substring false positives
        # (e.g. skill id fragments inside unrelated tokens).
        return re.search(rf"\b{re.escape(phrase)}\b", lower) is not None

    for s in all_skills_flat():
        name = s["name"].lower()
        sid_spaced = s["id"].lower().replace("_", " ")
        if _has(name) or _has(sid_spaced) or _has(s["id"]):
            found.append(s["id"])
    # alias map — only taxonomy IDs that exist in skills.json
    aliases = {
        "machine learning": "ml_fundamentals",
        "ml": "ml_fundamentals",
        "deep learning": "deep_learning",
        "tensorflow": "deep_learning",
        "pytorch": "deep_learning",
        "torch": "deep_learning",
        "data visualization": "data_viz",
        "viz": "data_viz",
        "version control": "git",
        "rest api": "apis",
        "rest apis": "apis",
        "ux research": "user_research",
        "a/b": "ab_testing",
        "ab testing": "ab_testing",
        "scrum": "agile",
        "product management": "product_strategy",
        "microsoft excel": "excel",
        "excel": "excel",
        "spreadsheet": "excel",
        "spreadsheets": "excel",
        "excel for finance": "excel_finance",
        "financial excel": "excel_finance",
        "k8s": "kubernetes",
    }
    for phrase, sid in aliases.items():
        if _has(phrase) and sid not in found and skill_by_id(sid):
            found.append(sid)
    return found


def match_role_from_text(text: str) -> Optional[str]:
    if not text:
        return None
    lower = text.lower()
    for r in list_roles():
        if r["id"] in lower or r["title"].lower() in lower:
            return r["id"]
    # Aliases must resolve to IDs that exist in data/roles.json
    aliases = {
        "data science": "data_scientist",
        "ux": "ux_designer",
        "user experience": "ux_designer",
        "machine learning engineer": "ml_engineer",
        "ml engineer": "ml_engineer",
        "product manager": "product_manager",
        "data analyst": "data_analyst",
        "devops": "cloud_engineer",
        "digital marketing": "digital_marketing_analyst",
        "marketing analyst": "digital_marketing_analyst",
        "frontend": "software_engineer",
        "front-end": "software_engineer",
        "data engineer": "data_analyst",
        "growth": "product_manager",
        "cloud": "cloud_engineer",
        "finance": "financial_analyst",
        "business analyst": "business_analyst",
    }
    known = {r["id"] for r in list_roles()}
    for phrase, rid in aliases.items():
        if phrase in lower and rid in known:
            return rid
    return None
