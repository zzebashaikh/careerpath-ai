"""Tool: compute skill gap between current skills and target role."""

from __future__ import annotations

import json

from langchain_core.tools import tool

from src import catalog_cache
from src.mcp_server import resources as R
from src.schemas import LEVEL_RANK, GapItem, Skill, SkillLevel


def _parse_level(value: str | SkillLevel | None) -> SkillLevel:
    if value is None:
        return SkillLevel.NONE
    if isinstance(value, SkillLevel):
        return value
    try:
        return SkillLevel(str(value).lower())
    except ValueError:
        return SkillLevel.NONE


def compute_gaps(
    current_skills: list[Skill] | list[dict],
    role_id: str,
) -> list[GapItem]:
    market = catalog_cache.get_role_market(role_id) or R.get_job_market_skills(role_id)
    if not isinstance(market, dict) or market.get("error") or "job_market_skills" not in market:
        return []

    current_map: dict[str, SkillLevel] = {}
    for s in current_skills:
        if isinstance(s, Skill):
            current_map[s.id] = s.level
        else:
            current_map[s["id"]] = _parse_level(s.get("level", "beginner"))

    gaps: list[GapItem] = []
    for req in market["job_market_skills"]:
        sid = req["skill_id"]
        required = _parse_level(req["level"])
        current = current_map.get(sid, SkillLevel.NONE)
        if LEVEL_RANK[current] < LEVEL_RANK[required]:
            deficit = LEVEL_RANK[required] - LEVEL_RANK[current]
            importance = float(req.get("importance", 0.5))
            severity = round(min(1.0, importance * (deficit / 3.0) * 1.5), 3)
            gaps.append(
                GapItem(
                    skill_id=sid,
                    skill_name=req.get("skill_name", R.skill_name(sid)),
                    current_level=current,
                    required_level=required,
                    severity=severity,
                )
            )
    gaps.sort(key=lambda g: g.severity, reverse=True)
    return gaps


@tool
def skill_gap_analysis(current_skill_ids: str, role_id: str) -> str:
    """Analyze skill gaps for a career transition (comma-separated current skill IDs)."""
    ids = [x.strip() for x in current_skill_ids.split(",") if x.strip()]
    skills = [
        Skill(id=sid, name=R.skill_name(sid), domain="", level=SkillLevel.INTERMEDIATE)
        for sid in ids
    ]
    gaps = compute_gaps(skills, role_id)
    return json.dumps([g.model_dump() for g in gaps], indent=2)
