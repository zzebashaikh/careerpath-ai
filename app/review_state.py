"""Pure helpers for review-page course edit state (Streamlit-safe).

Widget keys like ``review_keep_courses`` must never be written *after* the
corresponding widget is instantiated in the same script run. Instead, store
pending values under non-widget keys and apply them *before* widgets render
on the next run.
"""

from __future__ import annotations

from typing import Any


WIDGET_KEYS = (
    "review_keep_courses",
    "review_reorder",
    "review_hours",
)

PENDING_KEEP = "review_pending_keep"
PENDING_REORDER = "review_pending_reorder"
PENDING_HOURS = "review_pending_hours"


def course_ids_from_draft(draft: dict[str, Any] | None) -> list[str]:
    courses = (draft or {}).get("sequenced_courses") or []
    return [c["catalog_id"] for c in courses if c.get("catalog_id")]


def filter_keep_to_available(keep: list[str] | None, available: list[str]) -> list[str]:
    """Drop stale catalog IDs; fall back to full available list if empty."""
    avail = list(available or [])
    if not avail:
        return []
    filtered = [cid for cid in (keep or []) if cid in avail]
    return filtered or list(avail)


def prepare_pending_after_resequence(
    *,
    new_course_ids: list[str],
    adjusted_hours: float,
) -> dict[str, Any]:
    """Build pending (non-widget) keys to apply on the next script run."""
    ids = list(new_course_ids)
    return {
        PENDING_KEEP: ids,
        PENDING_REORDER: ", ".join(ids),
        PENDING_HOURS: float(adjusted_hours),
    }


def apply_pending_to_widget_seeds(session: dict[str, Any], available_ids: list[str]) -> None:
    """Move pending values into widget keys *before* widgets are created.

    Safe to call at the top of ``render_review`` prior to any ``st.multiselect`` /
    ``st.number_input`` / ``st.text_area`` that uses those keys.
    """
    if PENDING_KEEP in session:
        session["review_keep_courses"] = filter_keep_to_available(
            session.pop(PENDING_KEEP),
            available_ids,
        )
    if PENDING_REORDER in session:
        session["review_reorder"] = session.pop(PENDING_REORDER)
    if PENDING_HOURS in session:
        session["review_hours"] = float(session.pop(PENDING_HOURS))

    # Always drop IDs that no longer exist in the current draft
    if "review_keep_courses" in session:
        session["review_keep_courses"] = filter_keep_to_available(
            session.get("review_keep_courses"),
            available_ids,
        )
    elif available_ids:
        session["review_keep_courses"] = list(available_ids)

    if "review_reorder" not in session and session.get("review_keep_courses"):
        session["review_reorder"] = ", ".join(session["review_keep_courses"])


def clear_review_widget_keys(session: dict[str, Any]) -> None:
    """Remove widget keys so the next run reseeds from draft / pending."""
    for key in WIDGET_KEYS:
        session.pop(key, None)
