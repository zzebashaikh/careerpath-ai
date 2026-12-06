"""CareerPath AI — Streamlit frontend for the Career Transition Planner."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from src.guardrails.disclaimers import ADVISORY_DISCLAIMER
from src.graph.workflow import run_planner
from src.llm import llm_available
from src.mcp_server import resources as R
from src.rag.embeddings import embedding_backend

st.set_page_config(
    page_title="CareerPath AI",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- session defaults ---
for key, default in {
    "page": "home",
    "draft": None,
    "final_plan": None,
    "thread_id": "careerpath-ui",
    "use_interrupt": True,
    "planner_inputs": {},
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


def go(page: str) -> None:
    st.session_state.page = page


with st.sidebar:
    st.markdown("## CareerPath AI")
    st.caption("Curated demo catalog — not a live Coursera API")
    if st.button("Home", use_container_width=True):
        go("home")
    if st.button("Start planning", use_container_width=True, type="primary"):
        go("input")
    if st.session_state.draft and st.button("Review draft", use_container_width=True):
        go("review")
    if st.session_state.final_plan and st.button("Final plan", use_container_width=True):
        go("final")
    st.markdown("---")
    st.write("Ollama:", "✅" if llm_available() else "⚠️ offline (deterministic mode)")
    st.write("Embeddings:", embedding_backend())
    st.session_state.use_interrupt = st.checkbox(
        "LangGraph interrupt/resume",
        value=bool(st.session_state.use_interrupt),
        help="Uses checkpointed interrupt(); falls back to re-invoke if unchecked.",
    )
    st.markdown("---")
    st.markdown(
        "**Syllabus**\n\n"
        "- Day 5: Agents + tools\n"
        "- Day 6: Pydantic AI\n"
        "- Day 8: LangGraph + MCP\n"
        "- Day 9: Guardrails"
    )


def render_home() -> None:
    st.title("CareerPath AI")
    st.subheader("Plan a career transition with grounded course recommendations")
    st.write(
        "Describe your background and target role. CareerPath AI extracts skills "
        "(Pydantic AI), retrieves relevant catalog knowledge (RAG + ChromaDB), "
        "loads requirements via MCP, computes gaps, sequences courses with "
        "prerequisites, and estimates a realistic timeline — then lets you review "
        "and approve the plan."
    )
    st.info(ADVISORY_DISCLAIMER)
    c1, c2, c3 = st.columns(3)
    c1.metric("Demo courses", len(R.list_courses()))
    c2.metric("Skills", len(R.all_skills_flat()))
    c3.metric("Career roles", len(R.list_roles()))
    st.markdown("### How it works")
    st.markdown(
        "1. Enter skills / background and pick a target role\n"
        "2. LangGraph runs extraction → RAG → gap analysis → MCP course search → sequencing\n"
        "3. Review, edit, and approve your personalized roadmap"
    )
    if st.button("Start planning →", type="primary"):
        go("input")
        st.rerun()


def _run(**kwargs):
    kwargs.setdefault("prefer_mcp", True)
    kwargs.setdefault("use_interrupt", bool(st.session_state.use_interrupt))
    kwargs.setdefault("thread_id", st.session_state.thread_id)
    return run_planner(**kwargs)


def render_input() -> None:
    st.title("Career transition input")
    st.caption("Structured selectors + natural language. Catalog is curated demonstration data.")

    roles = R.list_roles()
    role_labels = {r["id"]: f"{r['title']}" for r in roles}
    skills = R.all_skills_flat()
    skill_labels = {s["id"]: f"{s['name']} ({s['domain']})" for s in skills}

    background = st.text_input("Current career / background", placeholder="e.g. Marketing manager")
    selected_skills = st.multiselect(
        "Current skills",
        options=list(skill_labels.keys()),
        format_func=lambda x: skill_labels[x],
    )
    skills_text = st.text_area(
        "Describe your experience in your own words",
        placeholder="I know Excel, campaign analytics, and basic SQL…",
        height=100,
    )
    target_role = st.selectbox(
        "Target career role",
        options=list(role_labels.keys()),
        format_func=lambda x: role_labels[x],
    )
    hours = st.slider("Weekly study hours", 2, 40, 8)
    free_query = st.text_area("Optional notes", height=80)

    if st.button("Generate plan", type="primary"):
        st.session_state.final_plan = None
        st.session_state.thread_id = f"careerpath-{target_role}-{abs(hash(skills_text + background)) % 10_000_000}"
        st.session_state.planner_inputs = {
            "current_skill_ids": selected_skills,
            "current_skills_text": skills_text,
            "current_background": background,
            "target_role_id": target_role,
            "hours_per_week": float(hours),
            "free_text_query": free_query,
        }
        with st.spinner("Running LangGraph planner (MCP + RAG + sequencing)…"):
            result = _run(
                **st.session_state.planner_inputs,
                auto_approve=False,
            )
        if result.get("blocked"):
            st.error(result.get("block_reason") or "Blocked by guardrails.")
        elif result.get("error"):
            st.error(result["error"])
        else:
            st.session_state.draft = result
            st.session_state.page = "review"
            st.rerun()


def render_review() -> None:
    draft = st.session_state.draft
    if not draft:
        st.warning("No draft yet.")
        if st.button("Go to input"):
            go("input")
            st.rerun()
        return

    st.title("Review your transition plan")
    st.info(ADVISORY_DISCLAIMER)
    mode = "interrupt/resume" if draft.get("interrupted") or st.session_state.use_interrupt else "re-invoke"
    st.caption(f"Catalog source: {draft.get('catalog_source', 'n/a')} · Human review: {mode}")

    st.subheader("Skill gap analysis")
    gaps = draft.get("gaps") or []
    if gaps:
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
        st.bar_chart(df.set_index("Skill")["Severity"])
    else:
        st.success("No major gaps detected.")

    if draft.get("rag_documents"):
        with st.expander("RAG context (retrieved knowledge)"):
            for d in draft["rag_documents"][:6]:
                meta = d.get("metadata") or {}
                st.markdown(
                    f"- **{meta.get('doc_type', 'doc')}** "
                    f"`{meta.get('catalog_id') or meta.get('skill_id') or meta.get('role_id')}` "
                    f"— {(d.get('document') or '')[:160]}…"
                )

    st.subheader("Recommended learning roadmap")
    courses = draft.get("sequenced_courses") or []
    course_ids = [c["catalog_id"] for c in courses]
    keep = st.multiselect(
        "Courses to keep",
        options=course_ids,
        default=course_ids,
        format_func=lambda cid: next(
            (f"{c['order']}. {c['title']} [{c['catalog_id']}]" for c in courses if c["catalog_id"] == cid),
            cid,
        ),
    )

    for c in courses:
        if c["catalog_id"] not in keep:
            continue
        weeks = c.get("estimated_weeks", c.get("weeks", 0))
        with st.expander(f"{c['order']}. {c['title']} — `{c['catalog_id']}`"):
            st.write(c.get("description") or "")
            st.write(
                f"**Hours:** {c['estimated_hours']} | **Weeks:** {weeks} | "
                f"**Category:** {c.get('category') or '—'}"
            )
            st.write(f"**Closes gaps:** {', '.join(c.get('closes_gaps') or []) or '—'}")
            st.write(f"**Prerequisites:** {', '.join(c.get('prerequisites') or []) or 'none'}")

    st.subheader("Timeline")
    hours_default = float(draft.get("hours_per_week") or 8)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total hours", draft.get("total_learning_hours") or sum(c["estimated_hours"] for c in courses))
    c2.metric("Est. weeks", draft.get("estimated_weeks", 0))
    c3.metric("Est. months", draft.get("estimated_months", 0))
    c4.metric("hrs / week", hours_default)

    adj_hours = st.number_input("Adjust weekly study hours", 1.0, 60.0, hours_default, 1.0)
    reorder = st.text_area(
        "Optional reorder (comma-separated catalog IDs, dependencies still enforced)",
        value=", ".join(keep),
        height=68,
    )

    b1, b2 = st.columns(2)
    with b1:
        if st.button("Apply edits & recalculate"):
            dropped = [cid for cid in course_ids if cid not in keep]
            reordered = [x.strip() for x in reorder.split(",") if x.strip()]
            with st.spinner("Resequencing…"):
                if st.session_state.use_interrupt and draft.get("interrupted"):
                    result = _run(
                        resume={
                            "approved": False,
                            "resequence": True,
                            "dropped_catalog_ids": dropped,
                            "reordered_catalog_ids": reordered,
                            "adjusted_hours_per_week": float(adj_hours),
                        }
                    )
                else:
                    inputs = st.session_state.planner_inputs or {}
                    result = _run(
                        current_skill_ids=inputs.get("current_skill_ids") or draft.get("current_skill_ids") or [],
                        current_skills_text=inputs.get("current_skills_text") or "",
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
            elif result.get("error"):
                st.error(result["error"])
            else:
                st.session_state.draft = result
                st.rerun()
    with b2:
        if st.button("Approve plan", type="primary"):
            dropped = [cid for cid in course_ids if cid not in keep]
            reordered = [x.strip() for x in reorder.split(",") if x.strip()]
            with st.spinner("Finalizing…"):
                if st.session_state.use_interrupt and (draft.get("interrupted") or draft.get("awaiting_review")):
                    result = _run(
                        resume={
                            "approved": True,
                            "dropped_catalog_ids": dropped,
                            "reordered_catalog_ids": reordered,
                            "adjusted_hours_per_week": float(adj_hours),
                        }
                    )
                    # If resume resequenced into another interrupt, approve again
                    if result.get("interrupted") and not result.get("plan"):
                        result = _run(resume={"approved": True})
                else:
                    inputs = st.session_state.planner_inputs or {}
                    result = _run(
                        current_skill_ids=inputs.get("current_skill_ids") or draft.get("current_skill_ids") or [],
                        current_skills_text=inputs.get("current_skills_text") or "",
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
                st.session_state.page = "final"
                st.rerun()
            else:
                st.error(result.get("error") or result.get("block_reason") or "Could not finalize.")


def render_final() -> None:
    plan = st.session_state.final_plan
    if not plan:
        st.warning("No approved plan.")
        return
    st.title("Approved transition plan")
    st.warning(plan["disclaimer"])
    st.write(f"**Target role:** {plan['target_role']}")
    st.write(
        f"**Timeline:** ~{plan['estimated_weeks']} weeks "
        f"(~{plan.get('estimated_months', 0)} months) at "
        f"{plan.get('weekly_study_hours', plan.get('hours_per_week', 8))} hrs/week · "
        f"{plan.get('total_learning_hours', 0)} total hours"
    )

    st.subheader("Starting skills")
    st.write(", ".join(s["name"] for s in plan.get("current_skills") or []) or "—")

    st.subheader("Skill gaps")
    for g in plan.get("identified_gaps") or plan.get("gaps") or []:
        st.write(
            f"- {g['skill_name']}: {g['current_level']} → {g['required_level']} "
            f"(severity {g['severity']:.2f})"
        )

    st.subheader("Learning sequence")
    for c in plan.get("recommended_courses") or plan.get("sequenced_courses") or []:
        weeks = c.get("estimated_weeks", c.get("weeks", 0))
        st.markdown(
            f"{c['order']}. **{c['title']}** — `{c['catalog_id']}` "
            f"({c['estimated_hours']}h / {weeks} wks)"
        )

    with st.expander("Full plan JSON"):
        st.json(plan)

    if st.button("Start over"):
        st.session_state.draft = None
        st.session_state.final_plan = None
        go("home")
        st.rerun()


page = st.session_state.page
if page == "home":
    render_home()
elif page == "input":
    render_input()
elif page == "review":
    render_review()
elif page == "final":
    render_final()
else:
    render_home()
