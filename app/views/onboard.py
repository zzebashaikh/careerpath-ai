"""Compact setup workspace — single page, two-column product config."""

from __future__ import annotations

import streamlit as st

from app.components.display import render_chips
from app.form_payload import build_planner_payload, merge_confirmed_skills
from app.game.achievements import evaluate_achievements
from app.review_state import clear_review_widget_keys
from app.ui_state import go, run_planner_ui, toast
from src.agents.skill_extraction_agent import extract_skills_and_role
from src.mcp_server import resources as R


def render_onboard() -> None:
    st.markdown(
        """
        <div class="cp-page-head">
          <div class="cp-kicker">Setup</div>
          <h1 class="cp-display" style="margin:0;">Configure your plan</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

    roles = R.list_roles()
    role_by_id = {r["id"]: r for r in roles}
    skills = R.all_skills_flat()
    skill_options = {s["id"]: f"{s['name']} ({s['domain']})" for s in skills}

    left, right = st.columns([1.35, 1], gap="medium")

    with left:
        st.markdown('<p class="cp-section-label">Profile</p>', unsafe_allow_html=True)
        st.text_input("Name (optional)", key="player_name", placeholder="Optional")
        st.text_input(
            "Current background",
            key="form_background",
            placeholder="e.g. Marketing manager",
        )

        role_ids = [r["id"] for r in roles]
        role_labels = {r["id"]: r["title"] for r in roles}
        if st.session_state.form_target_role not in role_ids and role_ids:
            st.session_state.form_target_role = role_ids[0]
        st.selectbox(
            "Target career",
            options=role_ids,
            format_func=lambda rid: role_labels.get(rid, rid),
            key="form_target_role",
        )

        st.text_area(
            "Optional skill description (AI extraction)",
            key="form_skills_text",
            height=88,
            placeholder="Excel, SEO, SQL, basic Python…",
        )
        ex_col, _ = st.columns([1, 1])
        with ex_col:
            if st.button("Extract skills", use_container_width=True):
                text = " ".join(
                    filter(None, [st.session_state.form_background, st.session_state.form_skills_text])
                )
                if not text.strip():
                    st.warning("Add a background or description first.")
                else:
                    with st.spinner("Extracting…"):
                        result = extract_skills_and_role(
                            text, target_role_hint=st.session_state.form_target_role
                        )
                    ids = [s.id for s in result.matched_skills]
                    st.session_state.confirmed_skill_ids = merge_confirmed_skills(
                        ids, manual_add_ids=st.session_state.confirmed_skill_ids
                    )
                    st.session_state.extraction_notes = result.confidence_notes or ""
                    st.session_state.unmatched_mentions = list(result.unmatched_mentions or [])
                    st.rerun()

        if st.session_state.extraction_notes:
            st.caption(f"Extraction: `{st.session_state.extraction_notes}`")

        picked = st.multiselect(
            "Existing skills",
            options=list(skill_options.keys()),
            default=[s for s in st.session_state.confirmed_skill_ids if s in skill_options],
            format_func=lambda x: skill_options.get(x, x),
            key="onboard_skills_multi",
        )
        st.session_state.confirmed_skill_ids = list(picked)
        if picked:
            render_chips(
                [skill_options.get(s, s).split(" (")[0] for s in picked[:12]],
                "cp-chip-have",
            )

        game = dict(st.session_state.game)
        game["confirmed_skill_count"] = len(picked)
        game, new_ach = evaluate_achievements(game, context={"confirmed_skill_count": len(picked)})
        st.session_state.game = game
        if new_ach:
            toast("Achievement unlocked: Skill Profile")

    with right:
        st.markdown('<p class="cp-section-label">Preferences</p>', unsafe_allow_html=True)
        opts = ["Beginner", "Intermediate", "Advanced", "Career switcher"]
        if st.session_state.form_experience not in opts:
            st.session_state.form_experience = "Intermediate"
        st.radio("Experience", opts, horizontal=True, key="form_experience")
        if not isinstance(st.session_state.form_hours, (int, float)):
            st.session_state.form_hours = 8
        st.slider("Hours / week", 2, 40, key="form_hours")
        st.text_area(
            "Notes (optional)",
            key="form_notes",
            height=70,
            placeholder="Constraints or focus areas",
        )

        role = role_by_id.get(st.session_state.form_target_role) or {}
        name = (st.session_state.player_name or "").strip() or "You"
        st.markdown(
            f"""
            <div class="cp-panel cp-panel-compact">
              <p class="cp-panel-label">Summary</p>
              <strong>{name} → {role.get('title', 'Role')}</strong>
              <p class="cp-meta" style="margin:0.35rem 0 0 0;">
                {st.session_state.form_background or 'No background'} ·
                {st.session_state.form_experience} ·
                {st.session_state.form_hours}h/wk ·
                {len(st.session_state.confirmed_skill_ids)} skills
              </p>
              <p class="cp-meta">{(role.get('description') or '')[:140]}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.session_state.get("generating_roadmap"):
            st.info("Generation already in progress — wait for the current run to finish.")
        if st.button(
            "Generate roadmap",
            type="primary",
            use_container_width=True,
            disabled=bool(st.session_state.get("generating_roadmap")),
        ):
            if st.session_state.get("generating_roadmap"):
                st.warning("Duplicate generate ignored.")
                return
            st.session_state.generating_roadmap = True
            try:
                if not st.session_state.confirmed_skill_ids and (
                    st.session_state.form_skills_text or st.session_state.form_background
                ):
                    text = " ".join(
                        filter(
                            None,
                            [st.session_state.form_background, st.session_state.form_skills_text],
                        )
                    )
                    with st.spinner("Extracting skills…"):
                        result = extract_skills_and_role(
                            text, target_role_hint=st.session_state.form_target_role
                        )
                    st.session_state.confirmed_skill_ids = [s.id for s in result.matched_skills]
                    st.session_state.extraction_notes = result.confidence_notes or ""

                try:
                    payload = build_planner_payload(
                        background=st.session_state.form_background,
                        skills_text=st.session_state.form_skills_text,
                        confirmed_skill_ids=st.session_state.confirmed_skill_ids,
                        target_role_id=st.session_state.form_target_role,
                        hours_per_week=float(st.session_state.form_hours),
                        notes=st.session_state.form_notes,
                        experience_level=st.session_state.form_experience,
                    )
                except ValueError as exc:
                    st.error(str(exc))
                    return

                st.session_state.planner_inputs = dict(payload)
                st.session_state.final_plan = None
                st.session_state.thread_id = (
                    f"careerpath-{payload['target_role_id']}-"
                    f"{abs(hash(payload['current_skills_text'] + payload['current_background'])) % 10_000_000}"
                )
                with st.spinner("Generating roadmap…"):
                    result = run_planner_ui(**payload, auto_approve=False)
                if result.get("blocked"):
                    st.error(result.get("block_reason"))
                elif result.get("error"):
                    st.error(result["error"])
                else:
                    st.session_state.draft = result
                    st.session_state.last_timing_summary = result.get("timing_summary") or []
                    clear_review_widget_keys(st.session_state)
                    game = dict(st.session_state.game)
                    game["confirmed_skill_count"] = len(st.session_state.confirmed_skill_ids)
                    st.session_state.game = game
                    toast("Draft ready for review.")
                    go("review")
                    st.rerun()
            finally:
                st.session_state.generating_roadmap = False
