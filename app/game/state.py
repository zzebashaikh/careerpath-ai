"""Default game session blob — session-scoped, transparent about persistence."""

from __future__ import annotations

from typing import Any


def default_game_state() -> dict[str, Any]:
    return {
        "xp": 0,
        "xp_granted_keys": [],
        "xp_log": [],
        "streak": 0,
        "activity_dates": [],
        "last_activity_date": None,
        "achievements": [],
        "course_status": {},
        "reported_hours_by_course": {},
        "quizzes_passed": [],
        "viewed_quests": False,
        "confirmed_skill_count": 0,
        "player_name": "",
        "learning_hours": 0.0,
    }
