"""Approved roadmap page — delegates to compact learning path UI."""

from __future__ import annotations

import streamlit as st

from app.ui_state import go
from app.views.quests import render_quests


def render_roadmap() -> None:
    if not st.session_state.final_plan and not st.session_state.draft:
        st.markdown(
            """
            <div class="cp-page-head">
              <div class="cp-kicker">My Roadmap</div>
              <h1 class="cp-display" style="margin:0;">Learning path</h1>
            </div>
            <div class="cp-empty cp-empty-sm"><strong>No roadmap yet</strong>
            <p class="cp-meta">Generate and approve a plan in Setup.</p></div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Open Setup", type="primary"):
            go("onboard")
            st.rerun()
        return
    render_quests()
