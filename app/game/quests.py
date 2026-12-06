"""Map TransitionPlan courses to learning milestone cards (display layer only)."""

from __future__ import annotations

from typing import Any

from app.game.xp import XP_REWARDS


def build_quests_from_plan(
    plan_or_draft: dict[str, Any],
    *,
    course_status: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Build primary / focus / challenge milestones from sequenced courses.

    XP shown is illustrative until the user completes the related action.
    """
    status = course_status or {}
    courses = (
        plan_or_draft.get("recommended_courses")
        or plan_or_draft.get("sequenced_courses")
        or []
    )
    gaps = plan_or_draft.get("identified_gaps") or plan_or_draft.get("gaps") or []
    gap_ids = {g.get("skill_id") for g in gaps if g.get("skill_id")}

    quests: list[dict[str, Any]] = []
    for i, c in enumerate(courses):
        cid = c.get("catalog_id")
        closes = list(c.get("closes_gaps") or [])
        prereqs = list(c.get("prerequisites") or [])
        is_foundation = bool(prereqs) is False and i < max(2, len(courses) // 3)
        covers_gap = bool(set(closes) & gap_ids) if gap_ids else bool(closes)

        if is_foundation:
            kind = "PRIMARY"
            title = c.get("title") or "Foundation course"
        elif covers_gap:
            kind = "FOCUS"
            skill = closes[0] if closes else "skills"
            title = f"Strengthen {skill.replace('_', ' ')}"
        else:
            kind = "PRIMARY"
            title = c.get("title") or "Next course"

        st = status.get(cid, "not_started")
        quests.append(
            {
                "kind": kind,
                "title": title,
                "catalog_id": cid,
                "course_title": c.get("title"),
                "estimated_hours": c.get("estimated_hours"),
                "estimated_weeks": c.get("estimated_weeks", c.get("weeks")),
                "skills": closes,
                "prerequisites": prereqs,
                "status": st,
                "xp_reward_illustrative": XP_REWARDS["complete_course"],
                "order": c.get("order", i + 1),
                "description": c.get("description") or "",
            }
        )

    if gap_ids:
        first_gap = next(iter(gap_ids))
        quests.append(
            {
                "kind": "CHALLENGE",
                "title": f"Knowledge check: {first_gap.replace('_', ' ')}",
                "catalog_id": None,
                "course_title": None,
                "estimated_hours": 0.25,
                "estimated_weeks": 0,
                "skills": [first_gap],
                "prerequisites": [],
                "status": "not_started",
                "xp_reward_illustrative": XP_REWARDS["complete_quiz"],
                "order": len(quests) + 1,
                "description": "Optional practice — not an official Coursera assessment.",
                "quiz_skill": first_gap,
            }
        )
    return quests


def current_quest(quests: list[dict[str, Any]]) -> dict[str, Any] | None:
    for q in quests:
        if q.get("status") != "completed" and q.get("kind") != "CHALLENGE":
            return q
    for q in quests:
        if q.get("status") != "completed":
            return q
    return None
