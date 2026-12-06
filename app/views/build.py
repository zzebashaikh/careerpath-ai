"""Build My Career Roadmap — profile, role, hours, generate."""

from __future__ import annotations

import streamlit as st

from app.components.display import render_chips
from app.form_payload import build_planner_payload, merge_confirmed_skills
from app.review_state import clear_review_widget_keys
from app.ui_state import go, run_planner_ui
from src.agents.skill_extraction_agent import extract_skills_and_role
from src.mcp_server import resources as R


def _skill_label(sid: str) -> str:
    meta = R.skill_by_id(sid)
    return meta["name"] if meta else sid


def _seed_form_keys() -> None:
    """Seed form widget keys once from canonical session fields."""
    seeds = {
        "form_bg_input": st.session_state.form_background,
        "form_skills_input": st.session_state.form_skills_text,
        "form_notes_input": st.session_state.form_notes,
        "form_exp_input": st.session_state.form_experience or "Intermediate",
        "form_role_input": st.session_state.form_target_role or "data_scientist",
        "form_hours_input": int(st.session_state.form_hours or 8),
        "form_confirmed_input": list(st.session_state.confirmed_skill_ids or []),
        "form_quick_add": "",
    }
    for key, val in seeds.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _persist_from_form_keys() -> None:
    """Copy form widget keys into canonical form_* session fields."""
    st.session_state.form_background = (st.session_state.get("form_bg_input") or "").strip()
    st.session_state.form_skills_text = (st.session_state.get("form_skills_input") or "").strip()
    st.session_state.form_notes = (st.session_state.get("form_notes_input") or "").strip()
    st.session_state.form_experience = st.session_state.get("form_exp_input") or "Intermediate"
    st.session_state.form_target_role = st.session_state.get("form_role_input") or "data_scientist"
    st.session_state.form_hours = int(st.session_state.get("form_hours_input") or 8)
    st.session_state.confirmed_skill_ids = list(st.session_state.get("form_confirmed_input") or [])


def render_build() -> None:
    _seed_form_keys()

    st.markdown(
        """
        <div class="cp-kicker">Onboarding</div>
        <h1 class="cp-display" style="margin-top:0;">Build My Career Roadmap</h1>
        <p class="cp-lead">
          Describe where you are today. Confirm the skills we extract, choose a destination,
          and generate a grounded learning plan.
        </p>
        """,
        unsafe_allow_html=True,
    )

    skills_catalog = R.all_skills_flat()
    skill_options = {s["id"]: f"{s['name']} ({s['domain']})" for s in skills_catalog}
    roles = R.list_roles()
    role_by_id = {r["id"]: r for r in roles}
    exp_options = ["Beginner", "Intermediate", "Advanced", "Career switcher"]
    role_ids = [r["id"] for r in roles]
    if st.session_state.form_role_input not in role_ids:
        st.session_state.form_role_input = role_ids[0]

    # Keep confirmed multiselect options valid before the form renders
    st.session_state.form_confirmed_input = [
        s for s in (st.session_state.form_confirmed_input or []) if s in skill_options
    ]

    with st.form("build_roadmap_form", clear_on_submit=False):
        st.markdown('<p class="cp-section-label">Section A</p>', unsafe_allow_html=True)
        st.markdown('<h2 class="cp-section-title">Current profile</h2>', unsafe_allow_html=True)
        st.text_input(
            "Current job title or background",
            key="form_bg_input",
            placeholder="e.g. Marketing manager",
            help="Submitted atomically with Generate so values are never lost.",
        )
        st.text_area(
            "Current skills (natural language)",
            key="form_skills_input",
            height=110,
            placeholder="I am a marketing manager with experience in Excel, SEO, SQL and basic Python.",
            help="Pydantic AI maps this text onto the skill taxonomy.",
        )
        st.selectbox("Experience level", options=exp_options, key="form_exp_input")
        st.text_area(
            "Optional additional context",
            key="form_notes_input",
            height=70,
            placeholder="Any constraints, preferences, or timeline notes…",
        )

        st.markdown("**Confirmed skills** (edit before generating)")
        if st.session_state.extraction_notes:
            st.caption(f"Extraction source: `{st.session_state.extraction_notes}`")
        st.multiselect(
            "Skills included in your plan",
            options=list(skill_options.keys()),
            format_func=lambda x: skill_options.get(x, x),
            key="form_confirmed_input",
            help="Remove incorrect skills or add missing taxonomy skills.",
        )
        st.selectbox(
            "Quick-add a taxonomy skill (applied on Extract / Generate)",
            options=[""] + list(skill_options.keys()),
            format_func=lambda x: "Select skill…" if x == "" else skill_options[x],
            key="form_quick_add",
        )

        st.markdown('<p class="cp-section-label">Section B</p>', unsafe_allow_html=True)
        st.markdown('<h2 class="cp-section-title">Target career</h2>', unsafe_allow_html=True)
        st.selectbox(
            "Target career role",
            options=role_ids,
            format_func=lambda rid: role_by_id[rid]["title"],
            key="form_role_input",
        )

        st.markdown('<p class="cp-section-label">Section C</p>', unsafe_allow_html=True)
        st.markdown('<h2 class="cp-section-title">Weekly availability</h2>', unsafe_allow_html=True)
        st.slider(
            "Hours you can study each week",
            min_value=2,
            max_value=40,
            key="form_hours_input",
        )

        st.markdown('<p class="cp-section-label">Section D</p>', unsafe_allow_html=True)
        st.markdown('<h2 class="cp-section-title">Generate roadmap</h2>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            extract_clicked = st.form_submit_button(
                "Extract skills from my description",
                use_container_width=True,
            )
        with c2:
            generate_clicked = st.form_submit_button(
                "Generate My Career Roadmap",
                type="primary",
                use_container_width=True,
            )

    # Live role card (outside form so it updates when role key changes after submit)
    selected_role = st.session_state.get("form_role_input") or "data_scientist"
    role = role_by_id.get(selected_role) or {}
    if role:
        req_names = []
        for item in (role.get("required_skills") or [])[:10]:
            sid = item.get("skill_id")
            meta = R.skill_by_id(sid) if sid else None
            req_names.append(meta["name"] if meta else sid)
        st.markdown(
            f"""
            <div class="cp-card cp-role-active">
              <h3 style="margin:0 0 0.35rem 0;">{role.get('title', '')}</h3>
              <p>{role.get('description', '')}</p>
              <p class="cp-meta" style="margin-top:0.65rem;"><strong>Required skills (catalog):</strong></p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        render_chips(req_names, "cp-chip-gap")

    render_chips(
        [_skill_label(s) for s in (st.session_state.get("form_confirmed_input") or [])],
        "cp-chip-have",
    )
    st.markdown(
        f'<div class="cp-callout">Weekly commitment preview: '
        f'<strong>{int(st.session_state.get("form_hours_input") or 8)} hours / week</strong></div>',
        unsafe_allow_html=True,
    )

    if st.session_state.unmatched_mentions:
        st.caption(
            "Unmatched mentions (not in taxonomy): "
            + ", ".join(st.session_state.unmatched_mentions[:8])
        )
    if st.session_state.form_error:
        st.error(st.session_state.form_error)

    if extract_clicked or generate_clicked:
        _persist_from_form_keys()
        add_id = st.session_state.get("form_quick_add") or ""
        if add_id:
            st.session_state.confirmed_skill_ids = merge_confirmed_skills(
                st.session_state.confirmed_skill_ids,
                manual_add_ids=[add_id],
            )

    if extract_clicked:
        text = " ".join(
            filter(
                None,
                [
                    st.session_state.form_background,
                    st.session_state.form_skills_text,
                    st.session_state.form_notes,
                ],
            )
        )
        if not text.strip():
            st.session_state.form_error = "Enter a background or skills description first."
            st.rerun()
        with st.spinner("Running Pydantic AI skill extraction…"):
            result = extract_skills_and_role(
                text,
                target_role_hint=st.session_state.form_target_role or "",
            )
        ids = [s.id for s in result.matched_skills]
        st.session_state.confirmed_skill_ids = merge_confirmed_skills(
            ids,
            manual_add_ids=st.session_state.confirmed_skill_ids,
        )
        st.session_state.extraction_notes = result.confidence_notes or ""
        st.session_state.unmatched_mentions = list(result.unmatched_mentions or [])
        st.session_state.form_error = ""
        # Reseed multiselect from canonical IDs on next run
        st.session_state.pop("form_confirmed_input", None)
        st.session_state.pop("form_quick_add", None)
        st.rerun()

    if generate_clicked:
        # Auto-extract if user skipped Extract but typed free text
        if not st.session_state.confirmed_skill_ids and (
            st.session_state.form_skills_text or st.session_state.form_background
        ):
            text = " ".join(
                filter(
                    None,
                    [
                        st.session_state.form_background,
                        st.session_state.form_skills_text,
                        st.session_state.form_notes,
                    ],
                )
            )
            with st.spinner("Extracting skills before planning…"):
                result = extract_skills_and_role(
                    text,
                    target_role_hint=st.session_state.form_target_role or "",
                )
            # Canonical only — form widget keys cannot be written after the form rendered.
            st.session_state.confirmed_skill_ids = [s.id for s in result.matched_skills]
            st.session_state.extraction_notes = result.confidence_notes or ""
            st.session_state.unmatched_mentions = list(result.unmatched_mentions or [])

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
            st.session_state.form_error = str(exc)
            st.rerun()
            return

        st.session_state.planner_inputs = dict(payload)
        st.session_state.final_plan = None
        st.session_state.thread_id = (
            f"careerpath-{payload['target_role_id']}-"
            f"{abs(hash(payload['current_skills_text'] + payload['current_background'])) % 10_000_000}"
        )
        st.session_state.form_error = ""

        with st.spinner(
            "Running LangGraph: guardrails → skill extraction → RAG → MCP catalog → "
            "gap analysis → sequencing → timeline → human review…"
        ):
            result = run_planner_ui(**payload, auto_approve=False)

        if result.get("blocked"):
            st.session_state.form_error = result.get("block_reason") or "Blocked by guardrails."
            st.error(st.session_state.form_error)
        elif result.get("error"):
            st.session_state.form_error = result["error"]
            st.error(st.session_state.form_error)
        else:
            if result.get("extraction_notes"):
                st.session_state.extraction_notes = result["extraction_notes"]
            graph_skills = result.get("current_skill_ids") or []
            if graph_skills:
                st.session_state.confirmed_skill_ids = merge_confirmed_skills(
                    st.session_state.confirmed_skill_ids,
                    manual_add_ids=graph_skills,
                )
            # Resync form multiselect on next Build visit
            st.session_state.pop("form_confirmed_input", None)
            st.session_state.draft = result
            clear_review_widget_keys(st.session_state)
            for k in (
                "review_pending_keep",
                "review_pending_reorder",
                "review_pending_hours",
                "review_flash",
            ):
                st.session_state.pop(k, None)
            go("review")
            st.rerun()
