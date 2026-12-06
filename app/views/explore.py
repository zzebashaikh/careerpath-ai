"""Course discovery — curated demo catalog (not live Coursera)."""

from __future__ import annotations

import streamlit as st

from src.mcp_server import resources as R


def render_explore() -> None:
    st.markdown(
        """
        <div class="cp-page-head">
          <div class="cp-kicker">Explore</div>
          <h1 class="cp-display" style="margin:0;">Course catalog</h1>
        </div>
        <p class="cp-meta" style="margin:0.35rem 0 0.85rem 0;">
          Curated demonstration data — not live Coursera offerings.
        </p>
        """,
        unsafe_allow_html=True,
    )

    courses = R.list_courses()
    categories = sorted({c.get("category") or "Other" for c in courses})
    difficulties = sorted({(c.get("difficulty") or "unknown").lower() for c in courses})
    all_skills = sorted({sid for c in courses for sid in (c.get("skills_taught") or [])})

    f1, f2, f3, f4 = st.columns([1.4, 1, 1, 1.2])
    with f1:
        query = st.text_input("Search", placeholder="Title, skill, or catalog ID", label_visibility="collapsed")
    with f2:
        cat = st.selectbox("Category", options=["All"] + categories, label_visibility="collapsed")
    with f3:
        diff = st.selectbox("Difficulty", options=["All"] + difficulties, label_visibility="collapsed")
    with f4:
        skill = st.selectbox(
            "Skill",
            options=["All"] + all_skills,
            format_func=lambda s: "All skills" if s == "All" else R.skill_name(s),
            label_visibility="collapsed",
        )

    filtered = []
    q = (query or "").strip().lower()
    for c in courses:
        if cat != "All" and (c.get("category") or "Other") != cat:
            continue
        if diff != "All" and (c.get("difficulty") or "").lower() != diff:
            continue
        if skill != "All" and skill not in (c.get("skills_taught") or []):
            continue
        blob = " ".join(
            [
                c.get("title") or "",
                c.get("catalog_id") or "",
                " ".join(c.get("skills_taught") or []),
                c.get("category") or "",
            ]
        ).lower()
        if q and q not in blob:
            continue
        filtered.append(c)

    st.caption(f"{len(filtered)} courses · demo catalog")

    # Responsive grid via columns
    cols = st.columns(3)
    for i, c in enumerate(filtered):
        with cols[i % 3]:
            skills = ", ".join(c.get("skills_taught") or []) or "—"
            prereqs = ", ".join(c.get("prerequisites") or []) or "none"
            st.markdown(
                f"""
                <div class="cp-course-card">
                  <div class="cp-id">{c.get('catalog_id')}</div>
                  <strong>{c.get('title')}</strong>
                  <p class="cp-meta" style="margin:0.3rem 0 0 0;">
                    {c.get('estimated_hours')}h · {(c.get('difficulty') or '—').title()} ·
                    {c.get('category') or '—'}
                  </p>
                  <p class="cp-meta" style="margin:0.2rem 0 0 0;">Skills: {skills}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.expander("Details"):
                st.markdown(f"**Provider (demo):** {c.get('provider') or '—'}")
                st.markdown(f"**Prerequisites:** `{prereqs}`")
                st.caption((c.get("description") or "")[:280])
