"""Entry redirect — Overview if active session, else compact intro."""

from __future__ import annotations

import streamlit as st

from app.ui_state import go
from app.views.dashboard import render_dashboard
from src.guardrails.disclaimers import ADVISORY_DISCLAIMER


def render_home() -> None:
    # Prefer product overview when the user already has context
    if st.session_state.final_plan or st.session_state.draft or st.session_state.confirmed_skill_ids:
        render_dashboard()
        return

    st.markdown(
        """
        <div class="cp-hero cp-hero-compact">
          <div class="cp-kicker">CareerPath AI</div>
          <h1>Build your next career move.</h1>
          <p class="cp-hero-lead">
            Skill gaps, sequenced courses, and editable timelines — grounded in catalog data.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    a, b = st.columns(2)
    with a:
        if st.button("Open Setup", type="primary", use_container_width=True):
            go("onboard")
            st.rerun()
    with b:
        if st.button("Explore courses", use_container_width=True):
            go("explore")
            st.rerun()
    st.markdown(
        f'<div class="cp-callout cp-callout-warn" style="margin-top:0.85rem;">{ADVISORY_DISCLAIMER}</div>',
        unsafe_allow_html=True,
    )
