"""Human review experience — interrupt/resume or re-invoke."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.components.display import (
    course_card_html,
    enrich_course,
    metric_strip_html,
    render_chips,
    stage_label,
)
from app.review_state import (
    apply_pending_to_widget_seeds,
    clear_review_widget_keys,
    course_ids_from_draft,
    prepare_pending_after_resequence,
)
from app.game.achievements import ACHIEVEMENTS, evaluate_achievements
from app.game.xp import award_xp
from app.ui_state import go, run_planner_ui, toast
from src.guardrails.disclaimers import ADVISORY_DISCLAIMER
from src.mcp_server import resources as R


def _gap_categories(draft: dict[str, Any]) -> tuple[list[str], list[str], list[str]]:
    """Already have / needs improvement / missing — from real gap + current skills."""
    current = {s["id"]: s for s in (draft.get("current_skills") or [])}
    have_names = [s.get("name") or s["id"] for s in current.values()]
    needs: list[str] = []
    missing: list[str] = []
    for g in draft.get("gaps") or []:
        name = g.get("skill_name") or g.get("skill_id")
        cur = str(g.get("current_level", "none")).lower()
        if "none" in cur:
            missing.append(name)
        else:
            needs.append(name)
    return have_names, needs, missing


def _apply_edits(
    *,
    draft: dict[str, Any],
    inputs: dict[str, Any],
    course_ids: list[str],
    keep: list[str],
    reorder: str,
    adj_hours: float,
) -> None:
    dropped = [cid for cid in course_ids if cid not in keep]
    keep_set = set(keep)
    parsed = [x.strip() for x in (reorder or "").split(",") if x.strip()]
    # Prefer the multiselect keep-list; ignore stale reorder IDs the user already removed.
    reordered = [cid for cid in parsed if cid in keep_set]
    for cid in keep:
        if cid not in reordered:
            reordered.append(cid)
    with st.spinner("Resequencing with prerequisite checks…"):
        if st.session_state.use_interrupt and draft.get("interrupted"):
            result = run_planner_ui(
                resume={
                    "approved": False,
                    "resequence": True,
                    "dropped_catalog_ids": dropped,
                    "reordered_catalog_ids": reordered,
                    "adjusted_hours_per_week": float(adj_hours),
                }
            )
        else:
            result = run_planner_ui(
                current_skill_ids=inputs.get("current_skill_ids")
                or draft.get("current_skill_ids")
                or st.session_state.confirmed_skill_ids
                or [],
                current_skills_text=inputs.get("current_skills_text") or "",
                current_background=inputs.get("current_background") or "",
                target_role_id=inputs.get("target_role_id") or draft.get("target_role_id") or "",
                hours_per_week=float(adj_hours),
                dropped_catalog_ids=dropped,
                reordered_catalog_ids=reordered,
                adjusted_hours_per_week=float(adj_hours),
                auto_approve=False,
                use_interrupt=False,
            )
    if result.get("blocked"):
        st.error(result.get("block_reason"))
        return
    if result.get("error"):
        st.error(result["error"])
        return

    st.session_state.draft = result
    new_ids = course_ids_from_draft(result)
    # Never write widget keys after widgets exist — stage pending, clear widgets, rerun.
    pending = prepare_pending_after_resequence(
        new_course_ids=new_ids,
        adjusted_hours=float(adj_hours),
    )
    clear_review_widget_keys(st.session_state)
    st.session_state.update(pending)
    st.session_state.review_flash = "Roadmap recalculated with prerequisite checks."
    st.rerun()


def render_review() -> None:
    draft = st.session_state.draft
    if not draft:
        st.markdown(
            '<div class="cp-empty"><div class="cp-kicker">Review</div>'
            "<h3>No draft roadmap yet</h3>"
            "<p>Build a roadmap first, then return here to refine and approve it.</p></div>",
            unsafe_allow_html=True,
        )
        if st.button("Get started", type="primary"):
            go("onboard")
            st.rerun()
        return

    inputs = st.session_state.planner_inputs or {}
    mode = "interrupt/resume" if draft.get("interrupted") or st.session_state.use_interrupt else "re-invoke"

    courses = [enrich_course(c) for c in (draft.get("sequenced_courses") or [])]
    gaps = draft.get("gaps") or []
    course_ids = course_ids_from_draft(draft)
    hours_default = float(draft.get("hours_per_week") or inputs.get("hours_per_week") or 8)

    # Apply pending widget seeds BEFORE any keyed widgets are created
    apply_pending_to_widget_seeds(st.session_state, course_ids)
    if "review_hours" not in st.session_state:
        st.session_state.review_hours = hours_default

    st.markdown(
        """
        <div class="cp-page-head">
          <div class="cp-kicker">Review</div>
          <h1 class="cp-display" style="margin:0;">Refine & approve</h1>
        </div>
        <p class="cp-meta" style="margin:0.25rem 0 0.65rem 0;">
          Edit courses and hours, then approve. Prerequisites remain enforced.
        </p>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div class="cp-callout cp-callout-warn">{ADVISORY_DISCLAIMER}</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        f"Catalog source: **{draft.get('catalog_source', 'n/a')}** · "
        f"Human review: **{mode}** · "
        f"Background: **{inputs.get('current_background') or '—'}**"
    )

    flash = st.session_state.pop("review_flash", None)
    if flash:
        st.success(flash)

    timing = st.session_state.get("last_timing_summary") or []
    if timing:
        with st.expander("Generation stage timings", expanded=False):
            for line in timing:
                st.caption(line)

    total_hours = draft.get("total_learning_hours") or sum(c.get("estimated_hours", 0) for c in courses)
    role_title = draft.get("target_role") or ""
    if not role_title and draft.get("target_role_id"):
        role = R.get_role(draft["target_role_id"])
        role_title = role["title"] if role else draft["target_role_id"]

    st.markdown(
        metric_strip_html(
            [
                ("Target role", role_title or "—"),
                ("Skill gaps", str(len(gaps))),
                ("Courses", str(len(courses))),
                ("Total hours", str(total_hours)),
                ("Est. weeks", str(draft.get("estimated_weeks", "—"))),
                ("Hrs / week", str(st.session_state.get("review_hours", hours_default))),
            ]
        ),
        unsafe_allow_html=True,
    )

    st.markdown('<p class="cp-section-label">Skill gap analysis</p>', unsafe_allow_html=True)
    st.markdown('<h2 class="cp-section-title">Where you stand</h2>', unsafe_allow_html=True)
    have, needs, missing = _gap_categories(draft)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown('<div class="cp-panel"><p class="cp-panel-label">Already have</p></div>', unsafe_allow_html=True)
        render_chips(have, "cp-chip-have")
    with c2:
        st.markdown('<div class="cp-panel"><p class="cp-panel-label">Needs improvement</p></div>', unsafe_allow_html=True)
        render_chips(needs, "cp-chip-gap")
    with c3:
        st.markdown('<div class="cp-panel"><p class="cp-panel-label">Missing skills</p></div>', unsafe_allow_html=True)
        render_chips(missing, "cp-chip-miss")

    if gaps:
        import pandas as pd

        df = pd.DataFrame(
            [
                {
                    "Skill": g["skill_name"],
                    "Current": g["current_level"],
                    "Required": g["required_level"],
                    "Severity": g["severity"],
                }
                for g in gaps
            ]
        )
        st.dataframe(df, use_container_width=True, hide_index=True)

    if draft.get("rag_documents"):
        with st.expander("Why this roadmap? (retrieved catalog context)"):
            for d in draft["rag_documents"][:6]:
                meta = d.get("metadata") or {}
                st.markdown(
                    f"- **{meta.get('doc_type', 'doc')}** "
                    f"`{meta.get('catalog_id') or meta.get('skill_id') or meta.get('role_id')}` — "
                    f"{(d.get('document') or '')[:180]}…"
                )

    st.markdown('<p class="cp-section-label">Learning roadmap</p>', unsafe_allow_html=True)
    st.markdown('<h2 class="cp-section-title">Recommended sequence</h2>', unsafe_allow_html=True)
    st.caption("Demo catalog IDs only — not live Coursera offerings. Prerequisites remain enforced.")

    keep = st.multiselect(
        "Courses to keep",
        options=course_ids,
        format_func=lambda cid: next(
            (f"{c['order']}. {c['title']} [{c['catalog_id']}]" for c in courses if c["catalog_id"] == cid),
            cid,
        ),
        key="review_keep_courses",
    )

    gap_skill_ids = {g.get("skill_id") for g in gaps if g.get("skill_id")}
    visible = [c for c in courses if c["catalog_id"] in keep]
    st.markdown('<div class="cp-timeline">', unsafe_allow_html=True)
    for i, c in enumerate(visible, start=1):
        stage = stage_label(c, i, len(visible))
        st.markdown(
            course_card_html(c, stage=stage, gap_skills=gap_skill_ids),
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<p class="cp-section-label">Timeline & edits</p>', unsafe_allow_html=True)
    st.markdown('<h2 class="cp-section-title">Adjust and recalculate</h2>', unsafe_allow_html=True)

    adj_hours = st.number_input(
        "Weekly study hours",
        min_value=1.0,
        max_value=60.0,
        step=1.0,
        key="review_hours",
    )
    reorder = st.text_area(
        "Optional reorder (comma-separated catalog IDs; dependencies still enforced)",
        key="review_reorder",
        height=68,
    )

    b1, b2 = st.columns(2)
    with b1:
        if st.button("Apply edits & recalculate", use_container_width=True):
            _apply_edits(
                draft=draft,
                inputs=inputs,
                course_ids=course_ids,
                keep=list(keep),
                reorder=reorder or "",
                adj_hours=float(adj_hours),
            )
    with b2:
        if st.button("Approve roadmap", type="primary", use_container_width=True):
            dropped = [cid for cid in course_ids if cid not in keep]
            keep_set = set(keep)
            parsed = [x.strip() for x in (reorder or "").split(",") if x.strip()]
            reordered = [cid for cid in parsed if cid in keep_set]
            for cid in keep:
                if cid not in reordered:
                    reordered.append(cid)
            with st.spinner("Finalizing approved plan…"):
                if st.session_state.use_interrupt and (
                    draft.get("interrupted") or draft.get("awaiting_review")
                ):
                    result = run_planner_ui(
                        resume={
                            "approved": True,
                            "dropped_catalog_ids": dropped,
                            "reordered_catalog_ids": reordered,
                            "adjusted_hours_per_week": float(adj_hours),
                        }
                    )
                    if result.get("interrupted") and not result.get("plan"):
                        result = run_planner_ui(resume={"approved": True})
                else:
                    result = run_planner_ui(
                        current_skill_ids=inputs.get("current_skill_ids")
                        or draft.get("current_skill_ids")
                        or st.session_state.confirmed_skill_ids
                        or [],
                        current_skills_text=inputs.get("current_skills_text") or "",
                        current_background=inputs.get("current_background") or "",
                        target_role_id=inputs.get("target_role_id") or draft.get("target_role_id") or "",
                        hours_per_week=float(adj_hours),
                        dropped_catalog_ids=dropped,
                        reordered_catalog_ids=reordered,
                        adjusted_hours_per_week=float(adj_hours),
                        auto_approve=True,
                        use_interrupt=False,
                    )
            if result.get("plan"):
                st.session_state.final_plan = result["plan"]
                clear_review_widget_keys(st.session_state)
                game = dict(st.session_state.game or {})
                game, amount, xp_msg = award_xp(
                    game, "approve_roadmap", unique_key="approve_roadmap"
                )
                game, newly = evaluate_achievements(
                    game, context={"roadmap_approved": True}
                )
                st.session_state.game = game
                if amount:
                    toast(xp_msg)
                if newly:
                    titles = [ACHIEVEMENTS.get(a, {}).get("title", a) for a in newly]
                    toast(f"Achievement unlocked: {', '.join(titles)}")
                go("dashboard")
                st.rerun()
            else:
                st.error(result.get("error") or result.get("block_reason") or "Could not finalize.")
