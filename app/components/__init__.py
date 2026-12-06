"""Reusable Streamlit UI building blocks."""

from app.components.chrome import inject_theme, render_sidebar
from app.components.display import (
    course_card_html,
    feature_card_html,
    metric_strip_html,
    render_chips,
    stage_label,
)

__all__ = [
    "inject_theme",
    "render_sidebar",
    "course_card_html",
    "feature_card_html",
    "metric_strip_html",
    "render_chips",
    "stage_label",
]
