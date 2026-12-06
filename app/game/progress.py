"""User-reported course progress (session-scoped)."""

from __future__ import annotations

from enum import Enum
from typing import Any


class CourseStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


def set_course_status(
    game: dict[str, Any],
    catalog_id: str,
    status: str | CourseStatus,
) -> dict[str, Any]:
    game = dict(game or {})
    status_val = status.value if isinstance(status, CourseStatus) else str(status)
    if status_val not in {s.value for s in CourseStatus}:
        raise ValueError(f"Invalid course status: {status_val}")
    progress = dict(game.get("course_status") or {})
    progress[catalog_id] = status_val
    game["course_status"] = progress
    if status_val == CourseStatus.COMPLETED.value:
        hours = dict(game.get("reported_hours_by_course") or {})
        # Hours filled by caller if known; leave existing
        game["reported_hours_by_course"] = hours
    return game


def progress_summary(game: dict[str, Any], plan_courses: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    status = game.get("course_status") or {}
    completed = [cid for cid, s in status.items() if s == CourseStatus.COMPLETED.value]
    in_progress = [cid for cid, s in status.items() if s == CourseStatus.IN_PROGRESS.value]
    hours_map = game.get("reported_hours_by_course") or {}
    total_hours = sum(int(hours_map.get(cid, 0) or 0) for cid in completed)
    if plan_courses:
        for c in plan_courses:
            cid = c.get("catalog_id")
            if cid in completed and cid not in hours_map:
                total_hours += int(c.get("estimated_hours") or 0)
    return {
        "completed_count": len(completed),
        "in_progress_count": len(in_progress),
        "completed_ids": completed,
        "in_progress_ids": in_progress,
        "reported_hours": total_hours,
        "xp": int(game.get("xp") or 0),
        "streak": int(game.get("streak") or 0),
    }
