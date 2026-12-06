"""Interactive skill tree from role requirements + profile."""

from __future__ import annotations

import streamlit as st

from app.game.skill_tree import build_skill_tree
from app.ui_state import go
from src.mcp_server import resources as R


def render_skill_tree() -> None:
    st.markdown(
        """
        <div class="cp-page-head">
          <div class="cp-kicker">Skill Tree</div>
          <h1 class="cp-display" style="margin:0;">Role skill map</h1>
        </div>
        <p class="cp-meta" style="margin:0.35rem 0 0.75rem 0;">
          Acquired · Improve · Locked — connections only from catalog data.
        </p>
        """,
        unsafe_allow_html=True,
    )

    role_id = st.session_state.form_target_role or (
        (st.session_state.final_plan or {}).get("target_role_id")
        or (st.session_state.draft or {}).get("target_role_id")
    )
    if not role_id:
        st.markdown(
            '<div class="cp-empty"><h3>No target role</h3>'
            "<p>Complete setup to choose a destination role.</p></div>",
            unsafe_allow_html=True,
        )
        if st.button("Open Setup", type="primary"):
            go("onboard")
            st.rerun()
        return

    role = R.get_role(role_id) or {}
    plan = st.session_state.final_plan or st.session_state.draft or {}
    current_ids = list(st.session_state.confirmed_skill_ids or [])
    if plan.get("current_skills"):
        current_ids = list({*(current_ids), *[s["id"] for s in plan["current_skills"]]})
    gaps = plan.get("identified_gaps") or plan.get("gaps") or []

    nodes = build_skill_tree(
        required_skills=role.get("required_skills") or [],
        current_skill_ids=current_ids,
        gaps=gaps,
        skill_name_fn=R.skill_name,
    )

    st.markdown(f"**Role:** {role.get('title', role_id)}")
    html = ['<div class="cp-tree">']
    for n in nodes:
        status = n["status"]
        cls = f"cp-node cp-node-{status}"
        label = {"have": "Acquired", "improve": "Improve", "unlock": "Locked"}.get(status, status)
        deps = n.get("depends_on") or []
        dep_txt = f"Depends on: {', '.join(deps)}" if deps else "No catalog dependencies"
        html.append(
            f'<div class="{cls}"><span>{label}</span><strong>{n["name"]}</strong>'
            f'<p class="cp-meta">{dep_txt}</p></div>'
        )
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)

    with st.expander("Node details"):
        for n in nodes:
            st.markdown(
                f"- **{n['name']}** (`{n['id']}`) — `{n['status']}` · "
                f"required `{n.get('required_level')}`"
            )
