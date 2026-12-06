"""Streak tracking from user-recorded learning activity dates only."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any


def _parse_day(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def record_learning_day(
    game: dict[str, Any],
    *,
    today: date | None = None,
) -> tuple[dict[str, Any], bool, str]:
    """Record a learning day. Returns (game, changed, message).

    Only advances streak when the user explicitly logs activity.
    Same calendar day cannot be counted twice.
    """
    game = dict(game or {})
    today = today or date.today()
    days = sorted({d for d in (_parse_day(x) for x in (game.get("activity_dates") or [])) if d})
    if today in days:
        game["activity_dates"] = [d.isoformat() for d in days]
        game["streak"] = _compute_streak(days, today)
        game["last_activity_date"] = today.isoformat()
        return game, False, "Already logged today."

    days.append(today)
    days = sorted(set(days))
    game["activity_dates"] = [d.isoformat() for d in days]
    game["last_activity_date"] = today.isoformat()
    game["streak"] = _compute_streak(days, today)
    return game, True, f"Learning day logged. Streak: {game['streak']}."


def _compute_streak(days: list[date], today: date) -> int:
    if not days:
        return 0
    day_set = set(days)
    streak = 0
    cursor = today
    # Allow yesterday-start if user hasn't logged today yet? Spec: only recorded activity.
    # Streak counts consecutive recorded days ending at the most recent recorded day ≤ today.
    latest = max(day_set)
    if latest < today - timedelta(days=1):
        # Broken streak — show 0 until they log again (or count ended streak length)
        # Spec: based on actual recorded dates. Show current consecutive chain ending at latest.
        cursor = latest
    else:
        cursor = latest
    while cursor in day_set:
        streak += 1
        cursor -= timedelta(days=1)
    return streak
