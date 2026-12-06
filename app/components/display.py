"""HTML helpers for metrics, chips, cards, and course stages."""

from __future__ import annotations

from html import escape
from typing import Any

import streamlit as st

from src.mcp_server import resources as R


def feature_card_html(icon_class: str, glyph: str, title: str, body: str) -> str:
    return f"""
    <div class="cp-card">
      <div class="cp-card-icon {escape(icon_class)}">{escape(glyph)}</div>
      <h3>{escape(title)}</h3>
      <p>{escape(body)}</p>
    </div>
    """


def metric_strip_html(items: list[tuple[str, str]]) -> str:
    cells = "".join(
        f'<div class="cp-metric"><div class="label">{escape(label)}</div>'
        f'<div class="value">{escape(str(value))}</div></div>'
        for label, value in items
    )
    return f'<div class="cp-metrics">{cells}</div>'


def render_chips(labels: list[str], variant: str = "") -> None:
    if not labels:
        st.caption("None yet.")
        return
    cls = f"cp-chip {variant}".strip()
    html = '<div class="cp-chips">' + "".join(
        f'<span class="{cls}">{escape(label)}</span>' for label in labels
    ) + "</div>"
    st.markdown(html, unsafe_allow_html=True)


def stage_label(course: dict[str, Any], index: int, total: int) -> str:
    """Map catalog difficulty / sequence position to a display stage.

    Uses existing course ``difficulty`` when present; otherwise neutral thirds.
    """
    difficulty = (course.get("difficulty") or "").lower()
    if difficulty in {"beginner", "foundation", "intro", "introductory"}:
        return "Foundation"
    if difficulty in {"intermediate"}:
        return "Intermediate"
    if difficulty in {"advanced", "expert"}:
        return "Advanced"
    # Fall back to sequence thirds using only ordering — not invented scores
    if total <= 1:
        return f"Step {index}"
    third = max(total // 3, 1)
    if index <= third:
        return "Foundation"
    if index <= 2 * third:
        return "Intermediate"
    return "Advanced"


def enrich_course(course: dict[str, Any]) -> dict[str, Any]:
    """Attach catalog difficulty / description when the draft row is sparse."""
    cid = course.get("catalog_id")
    meta = R.get_course(cid) if cid else None
    merged = dict(course)
    if meta:
        merged.setdefault("description", meta.get("description") or "")
        merged.setdefault("category", meta.get("category") or "")
        merged["difficulty"] = meta.get("difficulty") or merged.get("difficulty") or ""
        if not merged.get("prerequisites"):
            merged["prerequisites"] = meta.get("prerequisites") or []
    return merged


def course_card_html(course: dict[str, Any], *, stage: str, gap_skills: set[str] | None = None) -> str:
    gap_skills = gap_skills or set()
    closes = list(course.get("closes_gaps") or [])
    prereqs = list(course.get("prerequisites") or [])
    is_gap_focus = bool(set(closes) & gap_skills) if gap_skills else bool(closes)
    badge = "Direct gap coverage" if is_gap_focus else "Prerequisite / foundation"
    badge_cls = "cp-badge-gap" if is_gap_focus else "cp-badge-prereq"
    closes_txt = ", ".join(closes) if closes else "—"
    prereq_txt = ", ".join(prereqs) if prereqs else "none"
    weeks = course.get("estimated_weeks", course.get("weeks", 0))
    desc = (course.get("description") or "").strip()
    if len(desc) > 220:
        desc = desc[:217] + "…"
    return f"""
    <div class="cp-course">
      <div class="cp-course-head">
        <div>
          <div class="cp-badge">{escape(stage)}</div>
          <h3 style="margin:0.55rem 0 0.25rem 0;font-size:1.2rem;">
            {escape(str(course.get('order', '')))}. {escape(course.get('title') or 'Course')}
          </h3>
          <div class="cp-id">{escape(course.get('catalog_id') or '')}</div>
        </div>
        <div class="cp-badge {badge_cls}">{escape(badge)}</div>
      </div>
      <p class="cp-meta">{escape(desc)}</p>
      <p class="cp-meta">
        <strong>{escape(str(course.get('estimated_hours', '—')))} hours</strong>
        · ~{escape(str(weeks))} weeks
        · Skills: {escape(closes_txt)}
        · Prerequisites: {escape(prereq_txt)}
      </p>
    </div>
    """
