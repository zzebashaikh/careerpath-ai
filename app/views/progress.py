"""User-reported learning progress, XP, and streak."""

from __future__ import annotations

import streamlit as st

from app.game.achievements import ACHIEVEMENTS, evaluate_achievements
from app.game.progress import set_course_status
from app.game.streak import record_learning_day
from app.game.xp import award_xp
from app.ui_state import go, toast


def render_progress() -> None:
    st.markdown(
        """
        <div class="cp-page-head">
          <div class="cp-kicker">Progress</div>
          <h1 class="cp-display" style="margin:0;">Learning log</h1>
        </div>
        <p class="cp-meta" style="margin:0.35rem 0 0.75rem 0;">Session-scoped · user-reported.</p>
        """,
        unsafe_allow_html=True,
    )

    plan = st.session_state.final_plan or st.session_state.draft
    game = dict(st.session_state.game)

    st.markdown(
        f"""
        <div class="cp-grid-3">
          <div class="cp-stat"><div class="cp-stat-label">XP</div><div class="cp-stat-value">{game.get('xp', 0)}</div></div>
          <div class="cp-stat"><div class="cp-stat-label">Streak</div><div class="cp-stat-value">{game.get('streak', 0)}d</div></div>
          <div class="cp-stat"><div class="cp-stat-label">Hours logged</div><div class="cp-stat-value">{game.get('learning_hours', 0)}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not plan:
        st.markdown(
            '<div class="cp-empty"><h3>Nothing to track</h3>'
            "<p>Approve a roadmap, then update course status here.</p></div>",
            unsafe_allow_html=True,
        )
        if st.button("Open Setup", type="primary"):
            go("onboard")
            st.rerun()
        return

    courses = plan.get("recommended_courses") or plan.get("sequenced_courses") or []
    status_map = dict(game.get("course_status") or {})

    st.markdown('<p class="cp-section-label">Course status</p>', unsafe_allow_html=True)
    for c in courses:
        cid = c.get("catalog_id") or c.get("id")
        if not cid:
            continue
        current = status_map.get(cid, "not_started")
        cols = st.columns([3, 2, 1])
        with cols[0]:
            st.markdown(f"**{c.get('title')}**  \n`{cid}` · {c.get('estimated_hours')}h")
        with cols[1]:
            choice = st.selectbox(
                "Status",
                options=["not_started", "in_progress", "completed"],
                index=["not_started", "in_progress", "completed"].index(current)
                if current in ("not_started", "in_progress", "completed")
                else 0,
                key=f"prog_status_{cid}",
                label_visibility="collapsed",
            )
        with cols[2]:
            if st.button("Save", key=f"prog_save_{cid}"):
                prev = status_map.get(cid, "not_started")
                game = set_course_status(dict(st.session_state.game), cid, choice)
                if choice == "in_progress" and prev != "in_progress":
                    game, changed, msg = record_learning_day(game)
                    toast(msg)
                if choice == "completed" and prev != "completed":
                    game, amount, msg = award_xp(
                        game, "complete_course", unique_key=f"course:{cid}"
                    )
                    game, _, streak_msg = record_learning_day(game)
                    toast(msg if amount else streak_msg)
                game, newly = evaluate_achievements(
                    game,
                    context={"course_completed": choice == "completed"},
                )
                st.session_state.game = game
                if newly:
                    titles = [ACHIEVEMENTS.get(a, {}).get("title", a) for a in newly]
                    toast(f"Achievement unlocked: {', '.join(titles)}")
                st.rerun()

    hours = st.number_input(
        "Log additional learning hours (optional)",
        min_value=0.0,
        max_value=40.0,
        value=0.0,
        step=0.5,
    )
    if st.button("Log hours"):
        if hours > 0:
            game = dict(st.session_state.game)
            game["learning_hours"] = float(game.get("learning_hours") or 0) + float(hours)
            game, _, msg = record_learning_day(game)
            game, newly = evaluate_achievements(game, context={"logged_hours": True})
            st.session_state.game = game
            toast(msg)
            if newly:
                titles = [ACHIEVEMENTS.get(a, {}).get("title", a) for a in newly]
                toast(f"Achievement unlocked: {', '.join(titles)}")
            st.rerun()
        else:
            toast("Enter hours greater than zero.")

    completed = [
        c for c in courses if status_map.get(c.get("catalog_id"), "not_started") == "completed"
    ]
    st.markdown(
        f'<p class="cp-meta" style="margin-top:1rem;">Courses completed this session: '
        f"<strong>{len(completed)}</strong> / {len(courses)}</p>",
        unsafe_allow_html=True,
    )
