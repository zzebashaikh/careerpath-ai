"""CareerPath AI — Streamlit product shell.

Backend integrations (LangGraph, Pydantic AI, MCP, RAG, guardrails) are unchanged.
This module only owns navigation, theming, and page routing.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from app.components.chrome import inject_theme, render_sidebar
from app.ui_state import init_session_state
from app.views.about import render_about
from app.views.achievements import render_achievements
from app.views.career_map import render_career_map
from app.views.dashboard import render_dashboard
from app.views.explore import render_explore
from app.views.home import render_home
from app.views.onboard import render_onboard
from app.views.progress import render_progress
from app.views.quests import render_quests
from app.views.quiz import render_quiz
from app.views.review import render_review
from app.views.roadmap import render_roadmap
from app.views.skill_tree_view import render_skill_tree

st.set_page_config(
    page_title="CareerPath AI",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
inject_theme()
render_sidebar()

flash = st.session_state.get("flash_toast") or ""
if flash:
    st.success(flash)
    st.session_state.flash_toast = ""

page = st.session_state.page
if page in {"overview", "dashboard", "home"}:
    if page == "home":
        render_home()
    else:
        render_dashboard()
elif page in {"onboard", "build"}:
    render_onboard()
elif page == "skill_tree":
    render_skill_tree()
elif page in {"roadmap", "quests", "final"}:
    render_roadmap() if page in {"roadmap", "final"} else render_quests()
elif page == "explore":
    render_explore()
elif page == "career_map":
    render_career_map()
elif page == "progress":
    render_progress()
elif page == "achievements":
    render_achievements()
elif page == "quiz":
    render_quiz()
elif page == "review":
    render_review()
elif page == "about":
    render_about()
else:
    render_dashboard()
