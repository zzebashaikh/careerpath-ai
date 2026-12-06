"""Pure helpers for Streamlit → LangGraph payload construction.

Keeping this free of Streamlit imports makes the starting-skills sync
bug regression-testable without a browser.
"""

from __future__ import annotations

from typing import Any


def build_planner_payload(
    *,
    background: str,
    skills_text: str,
    confirmed_skill_ids: list[str] | None,
    target_role_id: str,
    hours_per_week: float,
    notes: str = "",
    experience_level: str = "",
) -> dict[str, Any]:
    """Build the kwargs passed into ``run_planner``.

    Guarantees free-text skills and confirmed taxonomy IDs are never dropped
    when both were provided by the form.
    """
    background = (background or "").strip()
    skills_text = (skills_text or "").strip()
    notes = (notes or "").strip()
    target_role_id = (target_role_id or "").strip()
    confirmed = [s for s in (confirmed_skill_ids or []) if s]

    if experience_level and experience_level not in skills_text.lower():
        # Soft context for the extractor; does not invent skill IDs.
        skills_text = (
            f"{skills_text}\nExperience level: {experience_level}.".strip()
            if skills_text
            else f"Experience level: {experience_level}."
        )

    if not target_role_id:
        raise ValueError("Select a target career role before generating a roadmap.")
    if not skills_text and not confirmed and not background:
        raise ValueError(
            "Describe your background or current skills before generating a roadmap."
        )

    return {
        "current_skill_ids": list(confirmed),
        "current_skills_text": skills_text,
        "current_background": background,
        "target_role_id": target_role_id,
        "hours_per_week": float(hours_per_week),
        "free_text_query": notes,
    }


def merge_confirmed_skills(
    extracted_ids: list[str],
    manual_add_ids: list[str] | None = None,
    removed_ids: list[str] | None = None,
) -> list[str]:
    """Apply chip edits on top of extraction results (order-preserving, unique)."""
    removed = set(removed_ids or [])
    out: list[str] = []
    for sid in list(extracted_ids or []) + list(manual_add_ids or []):
        if sid and sid not in removed and sid not in out:
            out.append(sid)
    return out
