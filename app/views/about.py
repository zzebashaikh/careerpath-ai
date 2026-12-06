"""How it works — accurate, accessible technology explanation."""

from __future__ import annotations

import streamlit as st

from app.ui_state import go


def render_about() -> None:
    st.markdown(
        """
        <div class="cp-kicker">About</div>
        <h1 class="cp-display" style="margin-top:0;">How CareerPath AI works</h1>
        <p class="cp-lead">
          An academic demonstration of LLMs, retrieval, and agentic workflows —
          presented as a focused product experience. Not a live Coursera service.
        </p>
        """,
        unsafe_allow_html=True,
    )

    sections = [
        (
            "AI skill extraction",
            "A Pydantic AI agent reads your natural-language description and maps it "
            "to taxonomy skill IDs. Invented IDs are rejected. If the local model is "
            "unavailable, a deterministic keyword matcher is used instead.",
        ),
        (
            "Retrieval-augmented guidance",
            "Course, skill, and role documents live in ChromaDB. At plan time, the "
            "workflow retrieves relevant passages so recommendations stay grounded "
            "in the catalog.",
        ),
        (
            "MCP catalog access",
            "A custom MCP server exposes catalog tools over stdio. The app starts that "
            "server as a subprocess and warms a session cache. Local JSON is only a fallback.",
        ),
        (
            "LangGraph orchestration",
            "A state machine coordinates guardrails, skill parsing, retrieval, gap analysis, "
            "course search, prerequisite sequencing, timeline estimation, validation, "
            "and human review.",
        ),
        (
            "Guardrails & human review",
            "Inputs that request job guarantees are refused. Outputs must cite real catalog "
            "IDs. You can edit courses and hours before approving — via checkpointed "
            "interrupt/resume when enabled.",
        ),
    ]

    for title, body in sections:
        st.markdown(
            f'<div class="cp-card" style="margin-bottom:0.85rem;">'
            f'<p class="cp-section-label" style="margin-bottom:0.35rem;">Capability</p>'
            f"<h3>{title}</h3><p>{body}</p></div>",
            unsafe_allow_html=True,
        )

    st.markdown('<p class="cp-section-label" style="margin-top:1.5rem;">Limits</p>', unsafe_allow_html=True)
    st.markdown('<h2 class="cp-section-title">What this demo does not claim</h2>', unsafe_allow_html=True)
    st.markdown(
        """
        - Catalog entries are curated demonstration data, not a live Coursera API.
        - Roadmaps and progress are session-scoped in Streamlit.
        - Completing recommended courses does not guarantee employment.
        """
    )

    if st.button("Get started", type="primary"):
        go("onboard")
        st.rerun()
