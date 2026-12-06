"""Theme injection and compact product sidebar."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from app.game.xp import level_from_xp
from app.ui_state import go
from src.llm import llm_available
from src.rag.embeddings import embedding_backend

_THEME = Path(__file__).resolve().parents[1] / "styles" / "theme.css"


def inject_theme() -> None:
    css = _THEME.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_sidebar() -> None:
    game = st.session_state.game or {}
    level, title = level_from_xp(int(game.get("xp") or 0))
    name = (st.session_state.player_name or "").strip() or "Welcome"

    with st.sidebar:
        st.markdown(
            """
            <div class="cp-brand">
              <div class="cp-mark">CP</div>
              <div>
                <div class="cp-brand-name">CareerPath AI</div>
                <div class="cp-brand-tag">Build your next career move.</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption(f"{name} · L{level} · {title}")
        st.caption(f"{int(game.get('xp') or 0)} XP · {int(game.get('streak') or 0)}d streak")

        nav: list[tuple[str, str]] = [
            ("overview", "Overview"),
            ("onboard", "Setup"),
            ("roadmap", "My Roadmap"),
            ("skill_tree", "Skill Tree"),
            ("explore", "Explore Courses"),
            ("progress", "Progress"),
            ("achievements", "Achievements"),
        ]
        if st.session_state.draft and not st.session_state.final_plan:
            nav.insert(2, ("review", "Review"))
        # Challenges stays accessible but secondary
        nav.append(("quiz", "Challenges"))
        nav.append(("about", "How it works"))

        page = st.session_state.page
        # Alias active states for older page keys
        active_aliases = {
            "home": "overview",
            "dashboard": "overview",
            "quests": "roadmap",
            "final": "roadmap",
            "career_map": "roadmap",
            "build": "onboard",
        }
        current = active_aliases.get(page, page)

        for key, label in nav:
            active = current == key
            if st.button(
                label,
                key=f"nav_{key}",
                use_container_width=True,
                type="primary" if active else "secondary",
            ):
                go(key)
                st.rerun()

        st.markdown('<div class="cp-divider"></div>', unsafe_allow_html=True)
        ollama = llm_available()
        st.markdown(
            f'<span class="cp-status-dot {"cp-ok" if ollama else "cp-off"}"></span>'
            f'{"Ollama ready" if ollama else "Deterministic mode"}',
            unsafe_allow_html=True,
        )
        st.caption(f"{embedding_backend()} · session progress")
        st.session_state.use_interrupt = st.toggle(
            "Interrupt / resume",
            value=bool(st.session_state.use_interrupt),
            help="LangGraph checkpointed human review.",
        )
