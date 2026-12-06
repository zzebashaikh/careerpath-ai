"""Session-state defaults and planner runner for CareerPath AI UI."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.game.state import default_game_state
from src.graph.workflow import run_planner

DEFAULTS: dict[str, Any] = {
    "page": "overview",
    "draft": None,
    "final_plan": None,
    "thread_id": "careerpath-ui",
    "use_interrupt": True,
    "planner_inputs": {},
    # Onboarding / form fields
    "form_background": "",
    "form_skills_text": "",
    "form_notes": "",
    "form_experience": "Intermediate",
    "form_target_role": "data_scientist",
    "form_hours": 8,
    "confirmed_skill_ids": [],
    "extraction_notes": "",
    "unmatched_mentions": [],
    "form_error": "",
    "player_name": "",
    "onboard_step": 1,
    "game": None,
    "quiz_skill": None,
    "quiz_answers": {},
    "flash_toast": "",
    "generating_roadmap": False,
    "last_timing_summary": [],
}


def init_session_state() -> None:
    for key, default in DEFAULTS.items():
        if key not in st.session_state:
            if key == "game":
                st.session_state[key] = default_game_state()
            elif isinstance(default, list):
                st.session_state[key] = list(default)
            elif isinstance(default, dict):
                st.session_state[key] = dict(default)
            else:
                st.session_state[key] = default
    if not isinstance(st.session_state.get("game"), dict):
        st.session_state.game = default_game_state()


def go(page: str) -> None:
    st.session_state.page = page


def run_planner_ui(**kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("prefer_mcp", True)
    kwargs.setdefault("use_interrupt", bool(st.session_state.use_interrupt))
    kwargs.setdefault("thread_id", st.session_state.thread_id)
    return run_planner(**kwargs)


def reset_plan_state() -> None:
    st.session_state.draft = None
    st.session_state.final_plan = None
    st.session_state.form_error = ""
    st.session_state.onboard_step = 1


def toast(msg: str) -> None:
    st.session_state.flash_toast = msg
