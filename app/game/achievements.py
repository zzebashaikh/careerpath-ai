"""Achievement definitions and unlock evaluation."""

from __future__ import annotations

from typing import Any

ACHIEVEMENTS = {
    "first_quest": {
        "id": "first_quest",
        "title": "First Roadmap",
        "blurb": "Approved your first career roadmap.",
    },
    "skill_collector": {
        "id": "skill_collector",
        "title": "Skill Profile",
        "blurb": "Confirmed four or more skills in your profile.",
    },
    "consistency_champion": {
        "id": "consistency_champion",
        "title": "Consistency",
        "blurb": "Logged learning on three consecutive days.",
    },
    "course_completed": {
        "id": "course_completed",
        "title": "Course Complete",
        "blurb": "Marked a course as completed. Progress is user-reported and advisory.",
    },
    "roadmap_explorer": {
        "id": "roadmap_explorer",
        "title": "Roadmap Opened",
        "blurb": "Opened your learning roadmap after generating a plan.",
    },
    "quiz_hero": {
        "id": "quiz_hero",
        "title": "Challenge Complete",
        "blurb": "Finished a knowledge challenge. Practice only — not an official assessment.",
    },
}


def evaluate_achievements(game: dict[str, Any], *, context: dict[str, Any] | None = None) -> tuple[dict[str, Any], list[str]]:
    """Unlock achievements whose conditions are newly met. Returns (game, newly_unlocked_ids)."""
    game = dict(game or {})
    context = context or {}
    unlocked = set(game.get("achievements") or [])
    newly: list[str] = []

    def unlock(aid: str) -> None:
        if aid not in unlocked:
            unlocked.add(aid)
            newly.append(aid)

    if context.get("roadmap_approved"):
        unlock("first_quest")
    if int(context.get("confirmed_skill_count") or game.get("confirmed_skill_count") or 0) >= 4:
        unlock("skill_collector")
    if int(game.get("streak") or 0) >= 3:
        unlock("consistency_champion")
    if any(v == "completed" for v in (game.get("course_status") or {}).values()):
        unlock("course_completed")
    if context.get("viewed_quests") or game.get("viewed_quests"):
        unlock("roadmap_explorer")
    if game.get("quizzes_passed"):
        unlock("quiz_hero")

    game["achievements"] = sorted(unlocked)
    return game, newly
