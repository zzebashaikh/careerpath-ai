"""Compact overview dashboard — key info above the fold."""

from __future__ import annotations

import streamlit as st

from app.components.display import metric_strip_html
from app.game.achievements import ACHIEVEMENTS, evaluate_achievements
from app.game.quests import build_quests_from_plan, current_quest
from app.game.skill_tree import build_skill_tree
from app.game.streak import record_learning_day
from app.game.xp import LEVEL_THRESHOLDS, award_xp, level_from_xp
from app.ui_state import go, toast
from src.mcp_server import resources as R


def render_dashboard() -> None:
    game = dict(st.session_state.game or {})
    name = (st.session_state.player_name or "").strip()
    greeting = f"Welcome back{', ' + name if name else ''}."
    level, title = level_from_xp(int(game.get("xp") or 0))
    role_id = st.session_state.form_target_role or (
        (st.session_state.final_plan or {}).get("target_role_id")
        or (st.session_state.draft or {}).get("target_role_id")
    )
    role = R.get_role(role_id) if role_id else None
    role_title = (
        (role or {}).get("title")
        or (st.session_state.final_plan or {}).get("target_role")
        or "Not selected"
    )

    plan = st.session_state.final_plan or st.session_state.draft
    hours = float(
        (plan or {}).get("hours_per_week")
        or st.session_state.form_hours
        or 8
    )
    courses = []
    if plan:
        courses = plan.get("recommended_courses") or plan.get("sequenced_courses") or []
    status = game.get("course_status") or {}
    completed = sum(1 for c in courses if status.get(c.get("catalog_id")) == "completed")
    xp = int(game.get("xp") or 0)
    next_thresh = next((t for t in LEVEL_THRESHOLDS if t > xp), xp + 100)
    prev = max([t for t in LEVEL_THRESHOLDS if t <= xp] or [0])
    pct = 0 if next_thresh == prev else int(100 * (xp - prev) / (next_thresh - prev))

    st.markdown(
        f"""
        <div class="cp-page-head">
          <div class="cp-kicker">Overview</div>
          <h1 class="cp-display" style="margin:0;">{greeting}</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        metric_strip_html(
            [
                ("Target", role_title),
                ("Progress", f"{completed}/{len(courses)}" if courses else "—"),
                ("Level", f"{level}"),
                ("XP", str(xp)),
                ("Hrs/wk", str(int(hours))),
                ("Streak", f"{int(game.get('streak') or 0)}d"),
            ]
        ),
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div class="cp-xp-bar"><div class="cp-xp-fill" style="width:{pct}%"></div></div>',
        unsafe_allow_html=True,
    )

    # Above-fold: milestone + next action
    c1, c2 = st.columns([1.4, 1], gap="medium")
    with c1:
        st.markdown('<p class="cp-section-label">Current milestone</p>', unsafe_allow_html=True)
        if plan:
            quests = build_quests_from_plan(plan, course_status=status)
            q = current_quest(quests)
            if q:
                st.markdown(
                    f"""
                    <div class="cp-quest cp-quest-main" style="margin-bottom:0.5rem;">
                      <span class="cp-badge cp-badge-main">{q['kind']}</span>
                      <h3 style="margin:0.35rem 0 0.15rem 0;font-size:1.05rem;">{q['title']}</h3>
                      <p class="cp-meta" style="margin:0;">{q.get('course_title') or 'Challenge'} ·
                         {q.get('estimated_hours')}h · +{q.get('xp_reward_illustrative')} XP</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.success("Roadmap courses completed.")
        else:
            st.markdown(
                '<div class="cp-empty cp-empty-sm"><strong>No roadmap yet</strong>'
                "<p class='cp-meta'>Use Setup to generate a plan.</p></div>",
                unsafe_allow_html=True,
            )

    with c2:
        st.markdown('<p class="cp-section-label">Next action</p>', unsafe_allow_html=True)
        if not plan:
            if st.button("Open Setup", type="primary", use_container_width=True):
                go("onboard")
                st.rerun()
        elif st.session_state.draft and not st.session_state.final_plan:
            if st.button("Review draft", type="primary", use_container_width=True):
                go("review")
                st.rerun()
        else:
            if st.button("Open roadmap", type="primary", use_container_width=True):
                go("roadmap")
                st.rerun()
        if st.button("Log learning day", use_container_width=True):
            game, changed, msg = record_learning_day(game)
            if changed:
                game, gained, _ = award_xp(
                    game, "record_learning_day", unique_key=f"learn:{game.get('last_activity_date')}"
                )
                game, _ = evaluate_achievements(game)
                toast(f"{msg} (+{gained} XP)" if gained else msg)
            else:
                toast(msg)
            st.session_state.game = game
            st.rerun()
        if st.button("Explore courses", use_container_width=True):
            go("explore")
            st.rerun()

    # Below fold: skill preview + upcoming + achievements
    st.markdown('<div class="cp-divider" style="margin:0.9rem 0;"></div>', unsafe_allow_html=True)
    a, b, c = st.columns(3, gap="medium")

    with a:
        st.markdown('<p class="cp-section-label">Skill tree</p>', unsafe_allow_html=True)
        if role:
            current_ids = list(st.session_state.confirmed_skill_ids or [])
            gaps = (plan or {}).get("identified_gaps") or (plan or {}).get("gaps") or []
            nodes = build_skill_tree(
                required_skills=role.get("required_skills") or [],
                current_skill_ids=current_ids,
                gaps=gaps,
                skill_name_fn=R.skill_name,
            )[:4]
            for n in nodes:
                label = {"have": "Acquired", "improve": "Improve", "unlock": "Locked"}.get(
                    n["status"], n["status"]
                )
                st.markdown(
                    f'<div class="cp-node cp-node-{n["status"]}" style="min-height:auto;padding:0.55rem;">'
                    f'<span>{label}</span><strong style="font-size:0.85rem;">{n["name"]}</strong></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.caption("Select a target role in Setup.")

    with b:
        st.markdown('<p class="cp-section-label">Upcoming</p>', unsafe_allow_html=True)
        upcoming = [
            x for x in courses if status.get(x.get("catalog_id"), "not_started") != "completed"
        ][:4]
        if upcoming:
            for course in upcoming:
                st.markdown(
                    f"<div class='cp-course' style='padding:0.65rem 0.75rem;margin-bottom:0.4rem;'>"
                    f"<div class='cp-id'>{course.get('catalog_id')}</div>"
                    f"<strong style='font-size:0.9rem;'>{course.get('title')}</strong>"
                    f"<p class='cp-meta' style='margin:0;'>{course.get('estimated_hours')}h</p></div>",
                    unsafe_allow_html=True,
                )
        else:
            st.caption("No upcoming courses.")

    with c:
        st.markdown('<p class="cp-section-label">Achievements</p>', unsafe_allow_html=True)
        unlocked = set(game.get("achievements") or [])
        recent = [aid for aid in ACHIEVEMENTS if aid in unlocked][-3:]
        if recent:
            for aid in recent:
                meta = ACHIEVEMENTS[aid]
                st.markdown(
                    f"<div class='cp-achievement' style='padding:0.55rem;'>"
                    f"<div class='glyph'>✓</div><div><strong style='font-size:0.85rem;'>{meta['title']}</strong></div></div>",
                    unsafe_allow_html=True,
                )
        else:
            st.caption("None yet.")
        if st.button("All achievements", use_container_width=True):
            go("achievements")
            st.rerun()
