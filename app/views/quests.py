"""Compact learning roadmap — expandable course cards + summary."""

from __future__ import annotations

import streamlit as st

from app.game.achievements import evaluate_achievements
from app.game.quests import build_quests_from_plan
from app.ui_state import go, toast


def render_quests() -> None:
    st.markdown(
        """
        <div class="cp-page-head">
          <div class="cp-kicker">My Roadmap</div>
          <h1 class="cp-display" style="margin:0;">Learning path</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

    plan = st.session_state.final_plan or st.session_state.draft
    if not plan:
        st.markdown(
            '<div class="cp-empty cp-empty-sm"><strong>No roadmap</strong>'
            "<p class='cp-meta'>Generate a plan in Setup.</p></div>",
            unsafe_allow_html=True,
        )
        if st.button("Open Setup", type="primary"):
            go("onboard")
            st.rerun()
        return

    game = dict(st.session_state.game)
    if not game.get("viewed_quests"):
        game["viewed_quests"] = True
        game, newly = evaluate_achievements(game, context={"viewed_quests": True})
        st.session_state.game = game
        if newly:
            toast("Achievement unlocked: Roadmap Opened")

    courses = plan.get("recommended_courses") or plan.get("sequenced_courses") or []
    status = game.get("course_status") or {}
    total_h = plan.get("total_learning_hours") or sum(c.get("estimated_hours", 0) for c in courses)
    hours_pw = plan.get("hours_per_week") or st.session_state.form_hours or 8
    weeks = plan.get("estimated_weeks") or "—"

    path, summary = st.columns([1.55, 1], gap="medium")

    with summary:
        st.markdown(
            f"""
            <div class="cp-panel cp-panel-compact">
              <p class="cp-panel-label">Summary</p>
              <p class="cp-meta" style="margin:0;">
                <strong style="color:var(--cp-text)">{len(courses)}</strong> courses ·
                <strong style="color:var(--cp-text)">{total_h}</strong> hours ·
                <strong style="color:var(--cp-text)">{hours_pw}</strong> h/wk ·
                ~<strong style="color:var(--cp-text)">{weeks}</strong> weeks
              </p>
              <p class="cp-meta">Status: {"Approved" if st.session_state.final_plan else "Draft — needs review"}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.session_state.draft and not st.session_state.final_plan:
            if st.button("Open review", type="primary", use_container_width=True):
                go("review")
                st.rerun()
        if st.button("Update progress", use_container_width=True):
            go("progress")
            st.rerun()
        if st.button("Career map", use_container_width=True):
            go("career_map")
            st.rerun()

    with path:
        quests = build_quests_from_plan(plan, course_status=status)
        for q in quests:
            kind = q["kind"]
            badge = {
                "PRIMARY": "cp-badge-main",
                "FOCUS": "cp-badge-side",
                "CHALLENGE": "cp-badge-challenge",
            }.get(kind, "cp-badge-main")
            st_status = q.get("status", "not_started")
            title = q.get("course_title") or q.get("title")
            header = f"{q.get('order', '')}. {title} · {st_status.replace('_', ' ')}"
            with st.expander(header, expanded=False):
                st.markdown(f'<span class="cp-badge {badge}">{kind}</span>', unsafe_allow_html=True)
                if q.get("catalog_id"):
                    st.caption(f"`{q['catalog_id']}`")
                st.markdown(
                    f"**Hours:** {q.get('estimated_hours')} · "
                    f"**Skills:** {', '.join(q.get('skills') or []) or '—'} · "
                    f"**Prereqs:** {', '.join(q.get('prerequisites') or []) or 'none'} · "
                    f"**XP:** +{q.get('xp_reward_illustrative')}"
                )
                if q.get("description"):
                    st.caption((q["description"] or "")[:220])
                if kind == "CHALLENGE" and q.get("quiz_skill"):
                    if st.button(
                        f"Open challenge ({q['quiz_skill']})",
                        key=f"quiz_goto_{q['quiz_skill']}",
                    ):
                        st.session_state.quiz_skill = q["quiz_skill"]
                        go("quiz")
                        st.rerun()
