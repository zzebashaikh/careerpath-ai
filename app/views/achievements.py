"""Achievements gallery — compact grid."""

from __future__ import annotations

import streamlit as st

from app.game.achievements import ACHIEVEMENTS


def render_achievements() -> None:
    st.markdown(
        """
        <div class="cp-page-head">
          <div class="cp-kicker">Achievements</div>
          <h1 class="cp-display" style="margin:0;">Milestones</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

    game = st.session_state.game or {}
    unlocked = set(game.get("achievements") or [])
    st.caption(f"{len(unlocked)} / {len(ACHIEVEMENTS)} unlocked · session-scoped")

    cols = st.columns(2)
    for i, (aid, meta) in enumerate(ACHIEVEMENTS.items()):
        locked = aid not in unlocked
        with cols[i % 2]:
            st.markdown(
                f"""
                <div class="cp-achievement {'locked' if locked else ''}">
                  <div class="glyph">{'·' if locked else '✓'}</div>
                  <div>
                    <strong>{meta['title']}</strong>
                    <p class="cp-meta" style="margin:0;">{meta['blurb']}</p>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
