"""LangGraph shared state for the career transition planner."""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class PlannerState(TypedDict, total=False):
    # Raw inputs
    current_skill_ids: list[str]
    current_skills_text: str
    current_background: str
    target_role_id: str
    target_role_text: str
    hours_per_week: float
    free_text_query: str

    # Guardrails
    blocked: bool
    block_reason: str

    # Parsed / extracted
    current_skills: list[dict[str, Any]]
    unmatched_skill_mentions: list[str]
    extraction_notes: str
    target_role_title: str
    target_skills: list[dict[str, Any]]

    # RAG
    rag_documents: list[dict[str, Any]]
    rag_catalog_ids: list[str]

    # Analysis
    role_requirements: dict[str, Any]
    gaps: list[dict[str, Any]]
    candidate_courses: list[dict[str, Any]]
    sequenced_courses: list[dict[str, Any]]
    estimated_weeks: float
    estimated_months: float
    total_learning_hours: int
    sequencing_error: str

    # Human review
    awaiting_review: bool
    human_approved: bool
    human_feedback: str
    dropped_catalog_ids: list[str]
    reordered_catalog_ids: list[str]
    adjusted_hours_per_week: float
    needs_resequence: bool
    use_interrupt: bool  # True → LangGraph interrupt(); False → soft await + re-invoke

    # Output
    plan: dict[str, Any]
    catalog_source: str
    messages: Annotated[list[str], operator.add]
    error: str
    interrupted: bool
    interrupt_payload: dict[str, Any]
