"""Skill tree from role requirements + current skills + gaps — no invented edges."""

from __future__ import annotations

from typing import Any


def build_skill_tree(
    *,
    required_skills: list[dict[str, Any]],
    current_skill_ids: list[str],
    gaps: list[dict[str, Any]] | None = None,
    skill_name_fn=None,
) -> list[dict[str, Any]]:
    """Return nodes for visualization.

    Status:
      - have: skill in current profile
      - improve: gap with current_level not none
      - unlock: gap with current_level none / missing from current

    Edges: only if catalog provides ``depends_on`` on a required skill entry.
    We do NOT invent prerequisites between skills.
    """
    current = set(current_skill_ids or [])
    gap_by_id = {g.get("skill_id"): g for g in (gaps or []) if g.get("skill_id")}
    nodes: list[dict[str, Any]] = []

    for req in required_skills or []:
        sid = req.get("skill_id") or req.get("id")
        if not sid:
            continue
        name = req.get("name")
        if not name and skill_name_fn:
            name = skill_name_fn(sid)
        name = name or sid
        gap = gap_by_id.get(sid)
        if sid in current and not gap:
            status = "have"
        elif gap:
            cur = str(gap.get("current_level", "none")).lower()
            status = "improve" if "none" not in cur else "unlock"
        elif sid in current:
            status = "have"
        else:
            status = "unlock"

        # Only wire edges when the role catalog explicitly lists depends_on
        deps = list(req.get("depends_on") or [])
        nodes.append(
            {
                "id": sid,
                "name": name,
                "status": status,
                "required_level": req.get("level") or (gap or {}).get("required_level"),
                "importance": req.get("importance"),
                "depends_on": deps,
            }
        )
    return nodes
