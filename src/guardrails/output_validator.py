"""Output validator: every course recommendation must cite a real catalog ID."""

from __future__ import annotations

from dataclasses import dataclass, field

from src.mcp_server.resources import catalog_ids, get_course
from src.schemas import SequencedCourse, TransitionPlan


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    plan: TransitionPlan | None = None


def validate_course_ids(courses: list[SequencedCourse]) -> list[str]:
    known = catalog_ids()
    errors: list[str] = []
    for c in courses:
        if not c.catalog_id or not c.catalog_id.strip():
            errors.append(f"Course '{c.title}' has empty catalog_id")
            continue
        if c.catalog_id not in known:
            errors.append(f"Unknown catalog_id '{c.catalog_id}' for course '{c.title}'")
    return errors


def filter_valid_courses(courses: list[SequencedCourse]) -> list[SequencedCourse]:
    known = catalog_ids()
    kept: list[SequencedCourse] = []
    for c in courses:
        if c.catalog_id in known:
            meta = get_course(c.catalog_id)
            title = c.title or (meta["title"] if meta else c.catalog_id)
            desc = c.description or (meta.get("description", "") if meta else "")
            kept.append(c.model_copy(update={"title": title, "description": desc}))
    for i, c in enumerate(kept, start=1):
        kept[i - 1] = c.model_copy(update={"order": i})
    return kept


def validate_transition_plan(plan: TransitionPlan) -> ValidationResult:
    courses = plan.recommended_courses
    errors = validate_course_ids(courses)
    disclaimer = plan.disclaimer or ""
    if "advisory" not in disclaimer.lower() and "does not guarantee" not in disclaimer.lower():
        errors.append("Plan must include an advisory / no-guarantee disclaimer.")
    if errors:
        repaired_courses = filter_valid_courses(courses)
        if not repaired_courses and courses:
            return ValidationResult(valid=False, errors=errors, plan=None)
        repaired = plan.model_copy(update={"recommended_courses": repaired_courses})
        remaining = validate_course_ids(repaired.recommended_courses)
        disc_ok = "advisory" in (repaired.disclaimer or "").lower() or "does not guarantee" in (
            repaired.disclaimer or ""
        ).lower()
        if remaining or not disc_ok:
            return ValidationResult(valid=False, errors=errors + remaining, plan=None)
        return ValidationResult(valid=True, errors=errors, plan=repaired)
    return ValidationResult(valid=True, errors=[], plan=plan)
