"""Visual journey from background → skills → gaps → courses → target role."""

from __future__ import annotations

import streamlit as st

from app.ui_state import go
from src.mcp_server import resources as R


def render_career_map() -> None:
    st.markdown(
        """
        <div class="cp-page-head">
          <div class="cp-kicker">Career map</div>
          <h1 class="cp-display" style="margin:0;">Transition overview</h1>
        </div>
        <p class="cp-meta" style="margin:0.35rem 0 0.75rem 0;">Nodes grounded in plan data.</p>
        """,
        unsafe_allow_html=True,
    )

    plan = st.session_state.final_plan or st.session_state.draft
    inputs = st.session_state.planner_inputs or {}
    background = inputs.get("current_background") or st.session_state.form_background or "Start"
    role_title = (
        (plan or {}).get("target_role")
        or (R.get_role(st.session_state.form_target_role) or {}).get("title")
        or "Target role"
    )

    if not plan:
        st.markdown(
            '<div class="cp-empty"><h3>Map not ready</h3>'
            "<p>Complete setup to chart the path.</p></div>",
            unsafe_allow_html=True,
        )
        if st.button("Open Setup", type="primary"):
            go("onboard")
            st.rerun()
        return

    current = [s.get("name") or s.get("id") for s in (plan.get("current_skills") or [])]
    gaps = [g.get("skill_name") or g.get("skill_id") for g in (plan.get("identified_gaps") or plan.get("gaps") or [])]
    courses = plan.get("recommended_courses") or plan.get("sequenced_courses") or []

    parts = [
        f'<span class="cp-map-node">{background}</span>',
        '<span class="cp-map-arrow">→</span>',
    ]
    if current:
        parts.append(
            f'<span class="cp-map-node">Skills: {", ".join(current[:4])}{"…" if len(current)>4 else ""}</span>'
        )
        parts.append('<span class="cp-map-arrow">→</span>')
    if gaps:
        parts.append(
            f'<span class="cp-map-node">Gaps: {", ".join(gaps[:3])}{"…" if len(gaps)>3 else ""}</span>'
        )
        parts.append('<span class="cp-map-arrow">→</span>')
    if courses:
        mid = courses[len(courses) // 2] if courses else {}
        parts.append(
            f'<span class="cp-map-node">Milestone: {mid.get("title") or courses[0].get("title")}</span>'
        )
        parts.append('<span class="cp-map-arrow">→</span>')
    parts.append(f'<span class="cp-map-node cp-map-goal">{role_title}</span>')

    st.markdown(f'<div class="cp-map">{"".join(parts)}</div>', unsafe_allow_html=True)

    st.markdown('<p class="cp-section-label" style="margin-top:1.25rem;">Course sequence</p>', unsafe_allow_html=True)
    for c in courses:
        st.markdown(
            f"- **{c.get('order')}. {c.get('title')}** `{c.get('catalog_id')}` · {c.get('estimated_hours')}h"
        )
