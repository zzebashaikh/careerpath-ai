"""Regression tests for Streamlit → LangGraph form payload sync."""

import pytest

from app.form_payload import build_planner_payload, merge_confirmed_skills


def test_payload_preserves_skills_text_and_confirmed_ids():
    payload = build_planner_payload(
        background="Marketing manager",
        skills_text="Excel, SEO, SQL and basic Python",
        confirmed_skill_ids=["excel", "seo", "sql", "python"],
        target_role_id="data_scientist",
        hours_per_week=13,
        notes="Prefer evenings",
    )
    assert payload["current_background"] == "Marketing manager"
    assert "Excel" in payload["current_skills_text"]
    assert payload["current_skill_ids"] == ["excel", "seo", "sql", "python"]
    assert payload["target_role_id"] == "data_scientist"
    assert payload["hours_per_week"] == 13.0
    assert payload["free_text_query"] == "Prefer evenings"


def test_payload_requires_target_role():
    with pytest.raises(ValueError, match="target career"):
        build_planner_payload(
            background="Teacher",
            skills_text="communication",
            confirmed_skill_ids=["communication"],
            target_role_id="",
            hours_per_week=8,
        )


def test_payload_requires_some_profile_signal():
    with pytest.raises(ValueError, match="background or current skills"):
        build_planner_payload(
            background="",
            skills_text="",
            confirmed_skill_ids=[],
            target_role_id="data_scientist",
            hours_per_week=8,
        )


def test_payload_allows_confirmed_ids_without_free_text():
    payload = build_planner_payload(
        background="",
        skills_text="",
        confirmed_skill_ids=["python", "sql"],
        target_role_id="data_analyst",
        hours_per_week=10,
    )
    assert payload["current_skill_ids"] == ["python", "sql"]


def test_merge_confirmed_skills_add_and_remove():
    merged = merge_confirmed_skills(
        ["excel", "seo"],
        manual_add_ids=["python", "excel"],
        removed_ids=["seo"],
    )
    assert merged == ["excel", "python"]


def test_experience_level_appended_without_inventing_skill_ids():
    payload = build_planner_payload(
        background="Analyst",
        skills_text="I know SQL",
        confirmed_skill_ids=["sql"],
        target_role_id="data_scientist",
        hours_per_week=8,
        experience_level="Career switcher",
    )
    assert "Career switcher" in payload["current_skills_text"]
    assert payload["current_skill_ids"] == ["sql"]
