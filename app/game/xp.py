"""XP awards — only for meaningful, once-guarded actions."""

from __future__ import annotations

from typing import Any

XP_REWARDS = {
    "approve_roadmap": 120,
    "complete_course": 80,
    "complete_quiz": 50,
    "record_learning_day": 15,
    "close_skill_via_course": 25,
}

# Soft level thresholds (display only)
LEVEL_THRESHOLDS = [0, 100, 250, 450, 700, 1000, 1400, 1900, 2500]


def level_from_xp(xp: int) -> tuple[int, str]:
    xp = max(0, int(xp))
    level = 1
    for i, threshold in enumerate(LEVEL_THRESHOLDS):
        if xp >= threshold:
            level = i + 1
    titles = {
        1: "Explorer",
        2: "Practitioner",
        3: "Specialist",
        4: "Pathfinder",
        5: "Strategist",
        6: "Architect",
        7: "Lead",
        8: "Principal",
        9: "Mastery",
    }
    return level, titles.get(min(level, 9), "Strategist")


def award_xp(
    game: dict[str, Any],
    reason: str,
    *,
    unique_key: str | None = None,
) -> tuple[dict[str, Any], int, str]:
    """Award XP if reason is known and unique_key not already granted.

    Returns (updated_game, xp_gained, message).
    """
    game = dict(game or {})
    game.setdefault("xp", 0)
    game.setdefault("xp_log", [])
    granted = set(game.get("xp_granted_keys") or [])

    if reason not in XP_REWARDS:
        return game, 0, "Unknown reward."

    key = unique_key or reason
    if key in granted:
        return game, 0, "Already claimed."

    amount = int(XP_REWARDS[reason])
    game["xp"] = int(game["xp"]) + amount
    granted.add(key)
    game["xp_granted_keys"] = sorted(granted)
    log = list(game.get("xp_log") or [])
    log.append({"reason": reason, "amount": amount, "key": key})
    game["xp_log"] = log[-50:]
    return game, amount, f"+{amount} XP"
