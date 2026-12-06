"""Tool: select and sequence courses to close skill gaps (prereq-aware)."""

from __future__ import annotations

import json

from langchain_core.tools import tool

from src.mcp_server import resources as R
from src.schemas import GapItem, SequencedCourse
from src.tools.course_search import search_courses_for_skills
from src.tools.prereq_resolver import PrerequisiteError, resolve_prerequisites


def select_courses_for_gaps(
    gaps: list[GapItem] | list[dict],
    already_have_skills: set[str] | None = None,
) -> list[str]:
    already_have_skills = already_have_skills or set()
    # Include every gap skill — including level upgrades for skills the learner
    # already has at a lower proficiency (those IDs are still in already_have_skills).
    gap_skills: list[str] = []
    for g in gaps:
        sid = g.skill_id if isinstance(g, GapItem) else g["skill_id"]
        if sid and sid not in gap_skills:
            gap_skills.append(sid)

    selected: list[str] = []
    covered: set[str] = set()
    candidates_by_skill = {sid: search_courses_for_skills([sid]) for sid in gap_skills}

    for sid in gap_skills:
        if sid in covered:
            continue
        candidates = candidates_by_skill.get(sid) or R.search_courses_by_skill(sid)
        if not candidates:
            continue

        def score(c: dict) -> tuple:
            taught_list = list(c.get("skills_taught") or [])
            taught = set(taught_list)
            gaps_set = set(gap_skills)
            # Prefer courses that DIRECTLY teach this gap skill as a primary outcome
            primary = 0 if taught_list and taught_list[0] == sid else 1
            focused = 0 if sid in taught and len(taught) <= 2 else 1
            title = (c.get("title") or "").lower()
            category = (c.get("category") or "").lower()
            skill_name = R.skill_name(sid).lower()
            title_token = skill_name.split()[0] if skill_name else sid
            title_hit = 0 if (
                title_token in title
                or sid.replace("_", " ") in title
                or skill_name in title
                or title_token in category
            ) else 1
            new_cover = len(taught & gaps_set - covered)
            # Penalize teaching skills outside gaps and outside what learner already has
            irrelevant = len(taught - gaps_set - already_have_skills)
            n_prereq = len(c.get("prerequisites") or [])
            return (
                primary,
                focused,
                title_hit,
                -new_cover,
                irrelevant,
                n_prereq,
                c.get("estimated_hours", 999),
                c["catalog_id"],
            )

        best = sorted(candidates, key=score)[0]
        selected.append(best["catalog_id"])
        covered.update(best.get("skills_taught", []))

    return selected


def sequence_courses(
    gaps: list[GapItem] | list[dict],
    hours_per_week: float = 8.0,
    already_have_skills: set[str] | None = None,
    preferred_catalog_ids: list[str] | None = None,
) -> tuple[list[SequencedCourse], str | None]:
    """
    Returns (sequenced_courses, error_message).
    preferred_catalog_ids: optional RAG-suggested course IDs to prefer when selecting.
    """
    selected = select_courses_for_gaps(gaps, already_have_skills)
    if preferred_catalog_ids:
        # Prefer RAG hits that primarily teach gap skills (avoid unrelated prereq trees)
        gap_ids = {
            (g.skill_id if isinstance(g, GapItem) else g["skill_id"]) for g in gaps
        }
        for cid in preferred_catalog_ids:
            course = R.get_course(cid)
            if not course or cid in selected:
                continue
            taught = set(course.get("skills_taught", []))
            if not taught:
                continue
            overlap = taught & gap_ids
            if overlap and len(overlap) >= max(1, len(taught) // 2):
                selected.append(cid)

    try:
        ordered_ids = resolve_prerequisites(selected)
    except PrerequisiteError as exc:
        return [], str(exc)

    gap_skill_ids = {
        (g.skill_id if isinstance(g, GapItem) else g["skill_id"]) for g in gaps
    }

    sequenced: list[SequencedCourse] = []
    for i, cid in enumerate(ordered_ids, start=1):
        course = R.get_course(cid)
        if not course:
            continue
        hours = int(course["estimated_hours"])
        weeks = round(hours / max(hours_per_week, 1.0), 2)
        closes = [s for s in course.get("skills_taught", []) if s in gap_skill_ids]
        sequenced.append(
            SequencedCourse(
                catalog_id=cid,
                title=course["title"],
                order=i,
                estimated_weeks=weeks,
                estimated_hours=hours,
                closes_gaps=closes,
                prerequisites=course.get("prerequisites", []),
                description=course.get("description", ""),
                category=course.get("category", ""),
            )
        )
    return sequenced, None


def estimate_timeline_weeks(courses: list[SequencedCourse], hours_per_week: float = 8.0) -> float:
    total_hours = sum(c.estimated_hours for c in courses)
    return round(total_hours / max(hours_per_week, 1.0), 1)


@tool
def course_sequencer(gap_skill_ids: str, hours_per_week: float = 8.0) -> str:
    """Sequence courses to close gap skills (comma-separated IDs), respecting prerequisites."""
    ids = [x.strip() for x in gap_skill_ids.split(",") if x.strip()]
    gaps = [
        GapItem(
            skill_id=sid,
            skill_name=R.skill_name(sid),
            current_level="none",  # type: ignore[arg-type]
            required_level="intermediate",  # type: ignore[arg-type]
            severity=0.5,
        )
        for sid in ids
    ]
    seq, err = sequence_courses(gaps, hours_per_week=hours_per_week)
    if err:
        return json.dumps({"error": err})
    weeks = estimate_timeline_weeks(seq, hours_per_week)
    return json.dumps(
        {
            "sequenced_courses": [c.model_dump() for c in seq],
            "estimated_weeks": weeks,
        },
        indent=2,
    )
