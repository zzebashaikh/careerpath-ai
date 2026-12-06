"""Unit tests for session-scoped gamification helpers."""

from __future__ import annotations

from datetime import date, timedelta

from app.game.achievements import evaluate_achievements
from app.game.progress import set_course_status
from app.game.quests import build_quests_from_plan, current_quest
from app.game.quiz_bank import quiz_for_skill, score_quiz
from app.game.skill_tree import build_skill_tree
from app.game.state import default_game_state
from app.game.streak import record_learning_day
from app.game.xp import award_xp, level_from_xp


def test_default_game_state_shape():
    g = default_game_state()
    assert g["xp"] == 0
    assert g["streak"] == 0
    assert g["course_status"] == {}
    assert g["achievements"] == []


def test_xp_awarded_once_per_unique_key():
    g = default_game_state()
    g, a1, _ = award_xp(g, "complete_course", unique_key="course:X")
    g, a2, _ = award_xp(g, "complete_course", unique_key="course:X")
    assert a1 == 80
    assert a2 == 0
    assert g["xp"] == 80


def test_xp_unknown_reason_noop():
    g = default_game_state()
    g, amount, _ = award_xp(g, "click_button")
    assert amount == 0
    assert g["xp"] == 0


def test_level_from_xp():
    level, title = level_from_xp(0)
    assert level == 1
    assert "Explorer" in title
    level2, _ = level_from_xp(250)
    assert level2 >= 3


def test_streak_only_from_recorded_days():
    g = default_game_state()
    today = date(2026, 3, 6)
    g, changed, _ = record_learning_day(g, today=today)
    assert changed is True
    assert g["streak"] == 1
    g, changed2, _ = record_learning_day(g, today=today)
    assert changed2 is False
    g, _, _ = record_learning_day(g, today=today - timedelta(days=1))
    # streak counts consecutive chain ending at latest
    assert g["streak"] >= 1


def test_achievements_unlock_on_conditions():
    g = default_game_state()
    g, newly = evaluate_achievements(g, context={"roadmap_approved": True})
    assert "first_quest" in newly
    g["confirmed_skill_count"] = 4
    g, newly2 = evaluate_achievements(g)
    assert "skill_collector" in newly2
    g = set_course_status(g, "STAT-101", "completed")
    g, newly3 = evaluate_achievements(g)
    assert "course_completed" in newly3
    g["viewed_quests"] = True
    g, newly4 = evaluate_achievements(g, context={"viewed_quests": True})
    assert "roadmap_explorer" in newly4


def test_course_status_and_progress():
    g = default_game_state()
    g = set_course_status(g, "SQL-101", "in_progress")
    assert g["course_status"]["SQL-101"] == "in_progress"
    g = set_course_status(g, "SQL-101", "completed")
    assert g["course_status"]["SQL-101"] == "completed"


def test_skill_tree_no_invented_edges():
    nodes = build_skill_tree(
        required_skills=[
            {"skill_id": "python", "name": "Python", "level": "intermediate"},
            {"skill_id": "sql", "name": "SQL", "level": "beginner", "depends_on": ["python"]},
        ],
        current_skill_ids=["python"],
        gaps=[{"skill_id": "sql", "current_level": "none", "required_level": "beginner"}],
    )
    by_id = {n["id"]: n for n in nodes}
    assert by_id["python"]["status"] == "have"
    assert by_id["sql"]["status"] == "unlock"
    assert by_id["sql"]["depends_on"] == ["python"]
    assert by_id["python"]["depends_on"] == []


def test_quests_from_plan_grounded():
    plan = {
        "sequenced_courses": [
            {
                "catalog_id": "STAT-101",
                "title": "Stats Intro",
                "estimated_hours": 10,
                "closes_gaps": ["statistics"],
                "prerequisites": [],
                "order": 1,
            },
            {
                "catalog_id": "SQL-201",
                "title": "SQL Intermediate",
                "estimated_hours": 12,
                "closes_gaps": ["sql"],
                "prerequisites": ["SQL-101"],
                "order": 2,
            },
        ],
        "gaps": [{"skill_id": "sql", "skill_name": "SQL"}],
    }
    quests = build_quests_from_plan(plan, course_status={"STAT-101": "completed"})
    assert any(q["kind"] == "PRIMARY" for q in quests)
    assert any(q["kind"] == "CHALLENGE" and q.get("quiz_skill") == "sql" for q in quests)
    cq = current_quest(quests)
    assert cq is not None
    assert cq["catalog_id"] == "SQL-201"


def test_quiz_bank_scoring():
    qs = quiz_for_skill("sql")
    assert len(qs) >= 3
    answers = [q["answer"] for q in qs]
    correct, total, detail = score_quiz(qs, answers)
    assert correct == total
    assert all(d["correct"] for d in detail)
    wrong = [0 if q["answer"] != 0 else 1 for q in qs]
    c2, _, _ = score_quiz(qs, wrong)
    assert c2 < total
