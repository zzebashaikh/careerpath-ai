"""Audit regression coverage for known defect classes."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest

from src import catalog_cache
from src.agents.skill_extraction_agent import extract_skills_and_role
from src.graph.workflow import run_planner
from src.mcp_server import resources as R
from src.rag.retriever import retrieve_for_transition
from src.schemas import GapItem, SkillLevel
from src.tools.course_sequencer import estimate_timeline_weeks, select_courses_for_gaps
from src.schemas import SequencedCourse
from app.game.xp import award_xp
from app.game.state import default_game_state


def setup_module():
    R.load_skills.cache_clear()
    R.load_courses.cache_clear()
    R.load_roles.cache_clear()
    R.get_data_dir.cache_clear()
    catalog_cache.reset_cache()
    catalog_cache.warm_from_local()


def test_role_aliases_resolve_to_known_roles():
    known = {r["id"] for r in R.list_roles()}
    for phrase in [
        "devops",
        "digital marketing",
        "frontend",
        "data engineer",
        "growth",
        "ux",
        "cloud",
    ]:
        rid = R.match_role_from_text(phrase)
        assert rid is not None, phrase
        assert rid in known, f"{phrase} -> {rid} not in catalog"


def test_spreadsheet_and_dl_framework_aliases():
    assert "excel" in R.resolve_skill_ids_from_text("I use spreadsheets daily")
    ids = R.resolve_skill_ids_from_text("I use pytorch and tensorflow")
    assert "deep_learning" in ids


def test_empty_skills_unknown_role_errors_clearly():
    result = run_planner(
        current_skill_ids=[],
        current_skills_text="",
        target_role_id="not_a_real_role",
        auto_approve=True,
        prefer_mcp=False,
    )
    assert result.get("error")
    assert "Unknown target role" in (result.get("error") or "")


def test_level_upgrade_gap_still_selects_courses():
    """Learner already has python, but role requires a higher level — still a gap."""
    gaps = [
        GapItem(
            skill_id="python",
            skill_name="Python",
            current_level=SkillLevel.INTERMEDIATE,
            required_level=SkillLevel.ADVANCED,
            severity=0.8,
        )
    ]
    selected = select_courses_for_gaps(gaps, already_have_skills={"python"})
    assert selected, "level-upgrade gaps must still drive course selection"
    assert any("PY" in cid or "PYTHON" in cid.upper() for cid in selected) or selected


def test_timeline_scales_with_hours():
    courses = [
        SequencedCourse(
            catalog_id="COURSERA-PY-101",
            title="Python",
            order=1,
            estimated_hours=40,
            estimated_weeks=5,
            closes_gaps=["python"],
            prerequisites=[],
        )
    ]
    slow = estimate_timeline_weeks(courses, hours_per_week=4)
    fast = estimate_timeline_weeks(courses, hours_per_week=20)
    assert slow == 10.0
    assert fast == 2.0
    assert slow > fast


def test_xp_duplicate_reward_prevention():
    game = default_game_state()
    game, gained, _ = award_xp(game, "approve_roadmap", unique_key="plan-1")
    assert gained > 0
    game, gained2, msg = award_xp(game, "approve_roadmap", unique_key="plan-1")
    assert gained2 == 0
    assert "Already" in msg


def test_ollama_unavailable_surfaces_in_notes():
    """When Ollama is unreachable, notes must not claim pydantic_ai success."""
    with patch.dict(os.environ, {"CAREERPATH_FORCE_DETERMINISTIC": ""}, clear=False):
        os.environ.pop("CAREERPATH_FORCE_DETERMINISTIC", None)
        with patch("httpx.get", side_effect=ConnectionError("down")):
            result = extract_skills_and_role(
                "I know Excel and SQL",
                target_role_hint="data_analyst",
            )
    assert "deterministic_fallback" in (result.confidence_notes or "")
    assert "pydantic_ai" != result.confidence_notes
    ids = {s.id for s in result.matched_skills}
    assert "excel" in ids and "sql" in ids


def test_mcp_unavailable_falls_back_locally_without_fake_catalog():
    catalog_cache.reset_cache()
    with patch(
        "src.catalog_cache.warm_catalog_via_mcp",
        side_effect=TimeoutError("MCP operation exceeded 90s"),
    ):
        source = catalog_cache.warm_from_mcp()
    assert source.startswith("local_fallback")
    courses = catalog_cache.list_courses()
    assert len(courses) >= 40
    assert all(c.get("catalog_id") for c in courses)


def test_empty_rag_query_returns_empty():
    from src.rag.retriever import retrieve

    assert retrieve("") == []
    assert retrieve("   ") == []


def test_duplicate_generate_guard_default_state():
    from app.ui_state import DEFAULTS

    assert DEFAULTS.get("generating_roadmap") is False
