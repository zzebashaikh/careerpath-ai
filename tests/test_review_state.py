"""Regression tests for review-page Streamlit-safe state updates."""

from app.review_state import (
    PENDING_HOURS,
    PENDING_KEEP,
    PENDING_REORDER,
    apply_pending_to_widget_seeds,
    clear_review_widget_keys,
    course_ids_from_draft,
    filter_keep_to_available,
    prepare_pending_after_resequence,
)


def test_filter_keep_drops_stale_and_falls_back():
    available = ["A", "B", "C"]
    assert filter_keep_to_available(["A", "Z"], available) == ["A"]
    assert filter_keep_to_available(["Z"], available) == ["A", "B", "C"]
    assert filter_keep_to_available([], available) == ["A", "B", "C"]


def test_prepare_pending_does_not_use_widget_keys():
    pending = prepare_pending_after_resequence(
        new_course_ids=["COURSERA-PY-101", "COURSERA-STAT-101"],
        adjusted_hours=13,
    )
    assert PENDING_KEEP in pending
    assert pending[PENDING_KEEP] == ["COURSERA-PY-101", "COURSERA-STAT-101"]
    assert pending[PENDING_REORDER] == "COURSERA-PY-101, COURSERA-STAT-101"
    assert pending[PENDING_HOURS] == 13.0
    assert "review_keep_courses" not in pending
    assert "review_reorder" not in pending
    assert "review_hours" not in pending


def test_apply_pending_before_widgets_seeds_keys():
    session: dict = {
        PENDING_KEEP: ["A", "GONE"],
        PENDING_REORDER: "A, GONE",
        PENDING_HOURS: 12.0,
        # Stale widget values from previous draft — should be overwritten by pending
        "review_keep_courses": ["OLD"],
    }
    apply_pending_to_widget_seeds(session, ["A", "B"])
    assert session["review_keep_courses"] == ["A"]
    assert session["review_reorder"] == "A, GONE"
    assert session["review_hours"] == 12.0
    assert PENDING_KEEP not in session
    assert PENDING_REORDER not in session
    assert PENDING_HOURS not in session


def test_clear_widget_keys_leaves_pending_intact():
    session = {
        "review_keep_courses": ["A"],
        "review_reorder": "A",
        "review_hours": 8,
        PENDING_KEEP: ["B"],
    }
    clear_review_widget_keys(session)
    assert "review_keep_courses" not in session
    assert PENDING_KEEP in session


def test_course_ids_from_draft():
    draft = {
        "sequenced_courses": [
            {"catalog_id": "COURSERA-PY-101"},
            {"catalog_id": "COURSERA-STAT-101"},
        ]
    }
    assert course_ids_from_draft(draft) == ["COURSERA-PY-101", "COURSERA-STAT-101"]
    assert course_ids_from_draft(None) == []
