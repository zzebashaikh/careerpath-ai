"""LangGraph state machine for career transition planning.

Nodes:
  guard_input → parse_current_skills → parse_target_role → retrieve_relevant_knowledge
  → compute_skill_gap → lookup_role_requirements → search_relevant_courses
  → resolve_prerequisites → sequence_courses → estimate_timeline
  → validate_transition_plan → human_review → finalize
"""

from __future__ import annotations

import os
from typing import Any, Callable, Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

from src import catalog_cache
from src.agents.skill_extraction_agent import extract_skills_and_role
from src.timing import get_timings, reset_timings, summary_lines, timed_stage
from src.guardrails.disclaimers import (
    ADVISORY_DISCLAIMER,
    REFUSAL_JOB_GUARANTEE,
    requests_job_guarantee,
    strip_guarantee_language,
)
from src.guardrails.input_filter import filter_input
from src.guardrails.output_validator import filter_valid_courses, validate_transition_plan
from src.graph.state import PlannerState
from src.mcp_server import resources as R
from src.rag.retriever import retrieve_for_transition
from src.schemas import GapItem, PlanStatus, SequencedCourse, Skill, SkillLevel, TransitionPlan
from src.tools.course_search import search_courses_for_skills
from src.tools.course_sequencer import estimate_timeline_weeks, sequence_courses
from src.tools.prereq_resolver import PrerequisiteError, resolve_prerequisites
from src.tools.skill_gap import compute_gaps


def guard_input(state: PlannerState) -> dict[str, Any]:
    text_parts = [
        state.get("free_text_query", "") or "",
        state.get("current_skills_text", "") or "",
        state.get("target_role_text", "") or "",
        state.get("current_background", "") or "",
    ]
    combined = " ".join(text_parts).strip()

    if combined and requests_job_guarantee(combined):
        return {
            "blocked": True,
            "block_reason": REFUSAL_JOB_GUARANTEE,
            "messages": [REFUSAL_JOB_GUARANTEE],
        }

    result = filter_input(combined)
    if not result.allowed:
        return {
            "blocked": True,
            "block_reason": result.reason,
            "messages": [result.reason],
        }

    # Warm catalog if empty. Prefer existing MCP-warmed cache; else try MCP then local.
    if catalog_cache.cache_source() == "uninitialized" or not catalog_cache.list_courses():
        source = catalog_cache.warm_from_mcp()
    else:
        source = catalog_cache.cache_source()
    return {
        "blocked": False,
        "block_reason": "",
        "catalog_source": source,
        "messages": [f"Input accepted. Catalog source: {source}"],
    }


def parse_current_skills(state: PlannerState) -> dict[str, Any]:
    ids = list(state.get("current_skill_ids") or [])
    text = " ".join(
        filter(
            None,
            [
                state.get("current_skills_text") or "",
                state.get("current_background") or "",
                state.get("free_text_query") or "",
            ],
        )
    )
    hint = state.get("target_role_id") or state.get("target_role_text") or ""
    always_extract = os.getenv("CAREERPATH_ALWAYS_EXTRACT", "").lower() in {"1", "true", "yes"}

    # Avoid a second Ollama round-trip when the UI already confirmed taxonomy IDs.
    # Pydantic AI remains available via Setup "Extract skills" and when IDs are empty.
    if ids and not always_extract:
        from src.agents.skill_extraction_agent import _deterministic_extract

        extraction = _deterministic_extract(text, target_role_hint=hint)
        extraction.confidence_notes = (
            "skipped_ollama_confirmed_ids (+deterministic_union)"
        )
    else:
        extraction = extract_skills_and_role(text, target_role_hint=hint)

    for s in extraction.matched_skills:
        if s.id not in ids:
            ids.append(s.id)

    skills = []
    for sid in ids:
        meta = R.skill_by_id(sid)
        if meta:
            skills.append(
                Skill(
                    id=meta["id"],
                    name=meta["name"],
                    domain=meta.get("domain", ""),
                    level=SkillLevel.INTERMEDIATE,
                ).model_dump()
            )

    return {
        "current_skill_ids": ids,
        "current_skills": skills,
        "unmatched_skill_mentions": extraction.unmatched_mentions,
        "extraction_notes": extraction.confidence_notes,
        "messages": [
            f"Parsed {len(skills)} current skills "
            f"({extraction.confidence_notes})."
        ],
    }


def parse_target_role(state: PlannerState) -> dict[str, Any]:
    role_id = state.get("target_role_id") or ""
    role_text = state.get("target_role_text") or ""
    if not role_id:
        extraction = extract_skills_and_role(
            role_text or state.get("free_text_query") or "",
            target_role_hint=role_text,
        )
        role_id = extraction.inferred_role_id or ""

    if not role_id:
        role_id = R.match_role_from_text(role_text) or ""

    market = catalog_cache.get_role_market(role_id) if role_id else None
    if not market or market.get("error"):
        return {
            "error": f"Unknown target role: {role_id or role_text}",
            "messages": [f"Could not resolve target role: {role_id or role_text}"],
        }

    target_skills = []
    for item in market.get("job_market_skills", []):
        meta = R.skill_by_id(item["skill_id"]) or {}
        target_skills.append(
            Skill(
                id=item["skill_id"],
                name=item.get("skill_name") or meta.get("name", item["skill_id"]),
                domain=meta.get("domain", ""),
                level=SkillLevel(item["level"]),
            ).model_dump()
        )

    return {
        "target_role_id": role_id,
        "target_role_title": market.get("title") or role_id,
        "target_skills": target_skills,
        "role_requirements": market,
        "messages": [f"Target role: {market.get('title')} ({role_id})."],
    }


def retrieve_relevant_knowledge(state: PlannerState) -> dict[str, Any]:
    """RAG node — semantic retrieval from ChromaDB (keyword fallback)."""
    role = state.get("target_role_title") or state.get("target_role_id") or ""
    # provisional gaps from current vs role for retrieval query
    current = [Skill(**s) for s in state.get("current_skills") or []]
    role_id = state.get("target_role_id") or ""
    provisional = compute_gaps(current, role_id) if role_id else []
    gap_ids = [g.skill_id for g in provisional]
    background = state.get("current_background") or state.get("current_skills_text") or ""

    docs = retrieve_for_transition(
        target_role=role,
        gap_skills=gap_ids,
        background=background,
        n_results=10,
    )
    catalog_ids = []
    for d in docs:
        cid = (d.get("metadata") or {}).get("catalog_id")
        if cid and R.get_course(cid):
            catalog_ids.append(cid)

    return {
        "rag_documents": docs,
        "rag_catalog_ids": catalog_ids,
        "messages": [f"RAG retrieved {len(docs)} docs ({len(catalog_ids)} grounded courses)."],
    }


def compute_skill_gap(state: PlannerState) -> dict[str, Any]:
    current = [Skill(**s) for s in state.get("current_skills") or []]
    role_id = state.get("target_role_id") or ""
    gaps = compute_gaps(current, role_id)
    return {
        "gaps": [g.model_dump() for g in gaps],
        "messages": [f"Identified {len(gaps)} skill gaps."],
    }


def lookup_role_requirements(state: PlannerState) -> dict[str, Any]:
    role_id = state.get("target_role_id") or ""
    market = catalog_cache.get_role_market(role_id)
    return {
        "role_requirements": market or {},
        "messages": [f"Loaded role requirements for {role_id}."],
    }


def search_relevant_courses(state: PlannerState) -> dict[str, Any]:
    gap_ids = [g["skill_id"] for g in state.get("gaps") or []]
    courses = search_courses_for_skills(gap_ids)
    # Prefer RAG-grounded IDs first
    rag_ids = set(state.get("rag_catalog_ids") or [])
    courses.sort(key=lambda c: (0 if c.get("catalog_id") in rag_ids else 1, c.get("estimated_hours", 999)))
    return {
        "candidate_courses": courses,
        "messages": [f"Found {len(courses)} candidate courses for gaps."],
    }


def resolve_prerequisites_node(state: PlannerState) -> dict[str, Any]:
    candidates = state.get("candidate_courses") or []
    ids = [c["catalog_id"] for c in candidates if c.get("catalog_id")]
    # Also include RAG suggestions that teach gap skills
    gap_ids = {g["skill_id"] for g in state.get("gaps") or []}
    for cid in state.get("rag_catalog_ids") or []:
        course = R.get_course(cid)
        if course and set(course.get("skills_taught", [])) & gap_ids and cid not in ids:
            ids.append(cid)

    # Select a focused subset before full expand (avoid sequencing entire catalog)
    from src.tools.course_sequencer import select_courses_for_gaps

    gaps = [GapItem(**g) for g in state.get("gaps") or []]
    have = {s["id"] for s in state.get("current_skills") or []}
    selected = select_courses_for_gaps(gaps, already_have_skills=have)
    for cid in state.get("rag_catalog_ids") or []:
        if cid in selected:
            continue
        course = R.get_course(cid)
        if not course:
            continue
        taught = set(course.get("skills_taught", []))
        overlap = taught & gap_ids
        if overlap and len(overlap) >= max(1, len(taught) // 2):
            selected.append(cid)

    try:
        ordered = resolve_prerequisites(selected)
        return {
            "candidate_courses": [
                catalog_cache.get_course(cid) or {"catalog_id": cid} for cid in ordered
            ],
            "sequencing_error": "",
            "messages": [f"Resolved prerequisites for {len(ordered)} courses."],
        }
    except PrerequisiteError as exc:
        return {
            "sequencing_error": str(exc),
            "messages": [f"Prerequisite error: {exc}"],
        }


def sequence_courses_node(state: PlannerState) -> dict[str, Any]:
    if state.get("sequencing_error"):
        return {"messages": ["Skipping sequencing due to prerequisite error."]}

    gaps = [GapItem(**g) for g in state.get("gaps") or []]
    hours = float(state.get("adjusted_hours_per_week") or state.get("hours_per_week") or 8.0)
    have = {s["id"] for s in state.get("current_skills") or []}
    dropped = set(state.get("dropped_catalog_ids") or [])
    preferred = list(state.get("rag_catalog_ids") or [])

    # If user reordered, respect that order after filtering drops
    reordered = state.get("reordered_catalog_ids") or []
    if reordered:
        kept = [cid for cid in reordered if cid not in dropped and R.get_course(cid)]
        try:
            # Expand prereqs; preserve topological order (do not re-sort by user rank)
            ordered_ids = resolve_prerequisites(kept)
            sequenced = []
            gap_ids = {g.skill_id for g in gaps}
            for i, cid in enumerate(ordered_ids, start=1):
                course = R.get_course(cid)
                if not course:
                    continue
                hours_c = int(course["estimated_hours"])
                sequenced.append(
                    SequencedCourse(
                        catalog_id=cid,
                        title=course["title"],
                        order=i,
                        estimated_hours=hours_c,
                        estimated_weeks=round(hours_c / max(hours, 1.0), 2),
                        closes_gaps=[s for s in course.get("skills_taught", []) if s in gap_ids],
                        prerequisites=course.get("prerequisites", []),
                        description=course.get("description", ""),
                        category=course.get("category", ""),
                    )
                )
            sequenced = filter_valid_courses(sequenced)
            return {
                "sequenced_courses": [c.model_dump() for c in sequenced],
                "needs_resequence": False,
                "messages": [f"Applied human edits with prereq-safe order; {len(sequenced)} courses."],
            }
        except PrerequisiteError as exc:
            return {"sequencing_error": str(exc), "messages": [str(exc)]}

    sequenced, err = sequence_courses(
        gaps,
        hours_per_week=hours,
        already_have_skills=have,
        preferred_catalog_ids=preferred,
    )
    if err:
        return {"sequencing_error": err, "messages": [err]}

    if dropped:
        kept_ids = [c.catalog_id for c in sequenced if c.catalog_id not in dropped]
        try:
            # Re-expand prerequisites so dropping a required prereq cannot orphan dependents
            kept_ids = resolve_prerequisites(kept_ids)
        except PrerequisiteError as exc:
            return {"sequencing_error": str(exc), "messages": [str(exc)]}
        gap_ids = {g.skill_id for g in gaps}
        sequenced = []
        for i, cid in enumerate(kept_ids, start=1):
            course = R.get_course(cid)
            if not course:
                continue
            hours_c = int(course["estimated_hours"])
            sequenced.append(
                SequencedCourse(
                    catalog_id=cid,
                    title=course["title"],
                    order=i,
                    estimated_hours=hours_c,
                    estimated_weeks=round(hours_c / max(hours, 1.0), 2),
                    closes_gaps=[s for s in course.get("skills_taught", []) if s in gap_ids],
                    prerequisites=course.get("prerequisites", []),
                    description=course.get("description", ""),
                    category=course.get("category", ""),
                )
            )

    sequenced = filter_valid_courses(sequenced)
    return {
        "sequenced_courses": [c.model_dump() for c in sequenced],
        "needs_resequence": False,
        "messages": [f"Sequenced {len(sequenced)} courses (prereq-aware)."],
    }


def estimate_timeline(state: PlannerState) -> dict[str, Any]:
    courses = [SequencedCourse(**c) for c in state.get("sequenced_courses") or []]
    hours = float(state.get("adjusted_hours_per_week") or state.get("hours_per_week") or 8.0)
    weeks = estimate_timeline_weeks(courses, hours_per_week=hours)
    total_hours = sum(c.estimated_hours for c in courses)
    months = round(weeks / 4.345, 1)
    updated = []
    for c in courses:
        updated.append(
            c.model_copy(update={"estimated_weeks": round(c.estimated_hours / max(hours, 1.0), 2)}).model_dump()
        )
    return {
        "estimated_weeks": weeks,
        "estimated_months": months,
        "total_learning_hours": total_hours,
        "hours_per_week": hours,
        "sequenced_courses": updated,
        "messages": [f"Timeline ~{weeks} weeks ({months} months) at {hours} hrs/week."],
    }


def validate_transition_plan_node(state: PlannerState) -> dict[str, Any]:
    if state.get("sequencing_error"):
        return {
            "error": state["sequencing_error"],
            "messages": ["Validation failed due to sequencing error."],
        }
    courses = [SequencedCourse(**c) for c in state.get("sequenced_courses") or []]
    errors = []
    for c in courses:
        if not R.get_course(c.catalog_id):
            errors.append(f"Invalid catalog_id: {c.catalog_id}")
        for p in c.prerequisites:
            if p and not R.get_course(p):
                errors.append(f"Missing prerequisite ref {p} for {c.catalog_id}")
    # Order check: prereqs must appear earlier AND be present in the plan
    positions = {c.catalog_id: c.order for c in courses}
    for c in courses:
        for p in c.prerequisites:
            if not p:
                continue
            if p not in positions:
                errors.append(f"Required prerequisite {p} missing from plan for {c.catalog_id}")
            elif positions[p] >= c.order:
                errors.append(f"Prerequisite order violation: {p} before {c.catalog_id}")

    if errors:
        return {"error": "; ".join(errors), "messages": ["Output validation errors: " + "; ".join(errors)]}

    return {"messages": ["Transition plan structure validated."]}


def human_review(state: PlannerState) -> dict[str, Any]:
    if state.get("human_approved"):
        return {
            "awaiting_review": False,
            "interrupted": False,
            "messages": ["Human approved the plan."],
        }
    if state.get("needs_resequence"):
        return {
            "awaiting_review": False,
            "interrupted": False,
            "messages": ["Applying human tweaks — resequencing."],
        }

    # Checkpointed interrupt path (LangGraph interrupt + Command(resume=...))
    if state.get("use_interrupt"):
        payload = {
            "type": "human_review",
            "sequenced_courses": state.get("sequenced_courses") or [],
            "gaps": state.get("gaps") or [],
            "estimated_weeks": state.get("estimated_weeks"),
            "estimated_months": state.get("estimated_months"),
            "total_learning_hours": state.get("total_learning_hours"),
            "hours_per_week": state.get("hours_per_week"),
            "target_role_id": state.get("target_role_id"),
            "target_role_title": state.get("target_role_title"),
            "current_skills": state.get("current_skills") or [],
            "rag_catalog_ids": state.get("rag_catalog_ids") or [],
        }
        decision = interrupt(payload)
        # decision is provided by Command(resume=...)
        approved = bool((decision or {}).get("approved"))
        dropped = list((decision or {}).get("dropped_catalog_ids") or [])
        reordered = list((decision or {}).get("reordered_catalog_ids") or [])
        adj = (decision or {}).get("adjusted_hours_per_week")
        updates: dict[str, Any] = {
            "awaiting_review": False,
            "interrupted": False,
            "human_approved": approved,
            "dropped_catalog_ids": dropped,
            "reordered_catalog_ids": reordered,
            "human_feedback": (decision or {}).get("human_feedback") or "",
            "messages": ["Human review decision received via interrupt/resume."],
        }
        if adj is not None:
            updates["adjusted_hours_per_week"] = float(adj)
            updates["hours_per_week"] = float(adj)
        if not approved and (dropped or reordered or adj is not None or (decision or {}).get("resequence")):
            updates["needs_resequence"] = True
        return updates

    # Legacy soft-await path (re-invoke workflow) — preserved for eval/Streamlit fallback
    return {
        "awaiting_review": True,
        "interrupted": False,
        "messages": ["Plan ready for human review (approve / drop / reorder / adjust hours)."],
    }


def finalize_plan(state: PlannerState) -> dict[str, Any]:
    current = [Skill(**s) for s in state.get("current_skills") or []]
    target = [Skill(**s) for s in state.get("target_skills") or []]
    gaps = [GapItem(**g) for g in state.get("gaps") or []]
    courses = [SequencedCourse(**c) for c in state.get("sequenced_courses") or []]
    hours = float(state.get("hours_per_week") or 8.0)
    notes = strip_guarantee_language(state.get("human_feedback") or "")

    plan = TransitionPlan(
        current_skills=current,
        target_role=state.get("target_role_title") or state.get("target_role_id") or "",
        target_role_id=state.get("target_role_id") or "",
        target_skills=target,
        identified_gaps=gaps,
        recommended_courses=courses,
        estimated_weeks=float(state.get("estimated_weeks") or 0),
        estimated_months=float(state.get("estimated_months") or 0),
        total_learning_hours=int(state.get("total_learning_hours") or 0),
        weekly_study_hours=hours,
        disclaimer=ADVISORY_DISCLAIMER,
        status=PlanStatus.APPROVED,
        notes=notes or None,
        rag_context_ids=list(state.get("rag_catalog_ids") or []),
    )

    validation = validate_transition_plan(plan)
    if not validation.valid or validation.plan is None:
        return {
            "error": "; ".join(validation.errors) or "Plan validation failed",
            "messages": ["Final validation failed: " + "; ".join(validation.errors)],
        }

    return {
        "plan": validation.plan.model_dump(),
        "sequenced_courses": [c.model_dump() for c in validation.plan.recommended_courses],
        "messages": ["Transition plan finalized (advisory only)."],
    }


def blocked_end(state: PlannerState) -> dict[str, Any]:
    return {"messages": [state.get("block_reason") or state.get("error") or "Blocked."]}


def _route_after_guard(state: PlannerState) -> Literal["parse_current_skills", "blocked_end"]:
    return "blocked_end" if state.get("blocked") else "parse_current_skills"


def _route_after_role(state: PlannerState) -> Literal["retrieve_relevant_knowledge", "blocked_end"]:
    return "blocked_end" if state.get("error") else "retrieve_relevant_knowledge"


def _route_after_validate(state: PlannerState) -> Literal["human_review", "blocked_end"]:
    return "blocked_end" if state.get("error") else "human_review"


def _route_after_review(state: PlannerState) -> Literal["finalize", "sequence_courses", "wait"]:
    if state.get("human_approved"):
        return "finalize"
    if state.get("needs_resequence"):
        return "sequence_courses"
    if state.get("awaiting_review"):
        return "wait"
    return "finalize"


def _timed_node(name: str, fn: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    def _wrapped(state: PlannerState) -> dict[str, Any]:
        with timed_stage(f"langgraph.{name}"):
            return fn(state)

    _wrapped.__name__ = getattr(fn, "__name__", name)
    return _wrapped


def _assemble_graph(checkpointer=None):
    g = StateGraph(PlannerState)

    g.add_node("guard_input", _timed_node("guard_input", guard_input))
    g.add_node("parse_current_skills", _timed_node("parse_current_skills", parse_current_skills))
    g.add_node("parse_target_role", _timed_node("parse_target_role", parse_target_role))
    g.add_node(
        "retrieve_relevant_knowledge",
        _timed_node("retrieve_relevant_knowledge", retrieve_relevant_knowledge),
    )
    g.add_node("compute_skill_gap", _timed_node("compute_skill_gap", compute_skill_gap))
    g.add_node(
        "lookup_role_requirements",
        _timed_node("lookup_role_requirements", lookup_role_requirements),
    )
    g.add_node(
        "search_relevant_courses",
        _timed_node("search_relevant_courses", search_relevant_courses),
    )
    g.add_node(
        "resolve_prerequisites",
        _timed_node("resolve_prerequisites", resolve_prerequisites_node),
    )
    g.add_node("sequence_courses", _timed_node("sequence_courses", sequence_courses_node))
    g.add_node("estimate_timeline", _timed_node("estimate_timeline", estimate_timeline))
    g.add_node(
        "validate_transition_plan",
        _timed_node("validate_transition_plan", validate_transition_plan_node),
    )
    g.add_node("human_review", _timed_node("human_review", human_review))
    g.add_node("finalize", _timed_node("finalize", finalize_plan))
    g.add_node("blocked_end", _timed_node("blocked_end", blocked_end))

    g.set_entry_point("guard_input")
    g.add_conditional_edges(
        "guard_input",
        _route_after_guard,
        {"parse_current_skills": "parse_current_skills", "blocked_end": "blocked_end"},
    )
    g.add_edge("parse_current_skills", "parse_target_role")
    g.add_conditional_edges(
        "parse_target_role",
        _route_after_role,
        {
            "retrieve_relevant_knowledge": "retrieve_relevant_knowledge",
            "blocked_end": "blocked_end",
        },
    )
    g.add_edge("retrieve_relevant_knowledge", "compute_skill_gap")
    g.add_edge("compute_skill_gap", "lookup_role_requirements")
    g.add_edge("lookup_role_requirements", "search_relevant_courses")
    g.add_edge("search_relevant_courses", "resolve_prerequisites")
    g.add_edge("resolve_prerequisites", "sequence_courses")
    g.add_edge("sequence_courses", "estimate_timeline")
    g.add_edge("estimate_timeline", "validate_transition_plan")
    g.add_conditional_edges(
        "validate_transition_plan",
        _route_after_validate,
        {"human_review": "human_review", "blocked_end": "blocked_end"},
    )
    g.add_conditional_edges(
        "human_review",
        _route_after_review,
        {
            "finalize": "finalize",
            "sequence_courses": "sequence_courses",
            "wait": END,
        },
    )
    g.add_edge("finalize", END)
    g.add_edge("blocked_end", END)

    if checkpointer is not None:
        return g.compile(checkpointer=checkpointer)
    return g.compile()


def build_graph():
    """Compile graph without checkpointer (legacy re-invoke human review)."""
    return _assemble_graph(checkpointer=None)


_GRAPH = None
_CHECKPOINT_GRAPH = None
_MEMORY = MemorySaver()


def get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def get_checkpoint_graph():
    """Compile graph with MemorySaver for interrupt()/Command(resume=...)."""
    global _CHECKPOINT_GRAPH
    if _CHECKPOINT_GRAPH is None:
        _CHECKPOINT_GRAPH = _assemble_graph(checkpointer=_MEMORY)
    return _CHECKPOINT_GRAPH


def _extract_interrupt_payload(result: dict[str, Any]) -> dict[str, Any] | None:
    inter = result.get("__interrupt__")
    if not inter:
        return None
    # langgraph returns a tuple/list of Interrupt objects
    first = inter[0] if isinstance(inter, (list, tuple)) else inter
    value = getattr(first, "value", first)
    return value if isinstance(value, dict) else {"raw": value}


def run_planner(
    *,
    current_skill_ids: list[str] | None = None,
    current_skills_text: str = "",
    current_background: str = "",
    target_role_id: str = "",
    target_role_text: str = "",
    hours_per_week: float = 8.0,
    free_text_query: str = "",
    human_approved: bool = False,
    dropped_catalog_ids: list[str] | None = None,
    reordered_catalog_ids: list[str] | None = None,
    adjusted_hours_per_week: float | None = None,
    human_feedback: str = "",
    auto_approve: bool = False,
    needs_resequence: bool = False,
    prefer_mcp: bool = True,
    use_interrupt: bool = False,
    thread_id: str | None = None,
    resume: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Run the planner.

    - Default / eval: soft human-review + re-invoke (use_interrupt=False).
    - Checkpointed: use_interrupt=True with thread_id; resume via resume={...}.
    """
    reset_timings()
    if not prefer_mcp:
        catalog_cache.reset_cache()
        catalog_cache.warm_from_local()

    initial: PlannerState = {
        "current_skill_ids": current_skill_ids or [],
        "current_skills_text": current_skills_text,
        "current_background": current_background,
        "target_role_id": target_role_id,
        "target_role_text": target_role_text,
        "hours_per_week": hours_per_week,
        "free_text_query": free_text_query,
        "human_approved": human_approved or auto_approve,
        "dropped_catalog_ids": dropped_catalog_ids or [],
        "reordered_catalog_ids": reordered_catalog_ids or [],
        "needs_resequence": needs_resequence,
        "use_interrupt": bool(use_interrupt) and not auto_approve,
        "messages": [],
    }
    if adjusted_hours_per_week is not None:
        initial["adjusted_hours_per_week"] = adjusted_hours_per_week
    if human_feedback:
        initial["human_feedback"] = human_feedback

    def _attach_timings(result: dict[str, Any]) -> dict[str, Any]:
        out = dict(result) if isinstance(result, dict) else {"raw": result}
        out["stage_timings"] = get_timings()
        out["timing_summary"] = summary_lines()
        return out

    if use_interrupt and not auto_approve:
        graph = get_checkpoint_graph()
        tid = thread_id or "default-thread"
        config = {"configurable": {"thread_id": tid}}
        with timed_stage(
            "planner.invoke_interrupt",
            detail="resume" if resume is not None else "fresh",
        ):
            if resume is not None:
                result = graph.invoke(Command(resume=resume), config=config)
            else:
                result = graph.invoke(initial, config=config)
        payload = _extract_interrupt_payload(result)
        if payload is not None:
            # Surface draft fields for UI even while interrupted
            merged = dict(result)
            merged["awaiting_review"] = True
            merged["interrupted"] = True
            merged["interrupt_payload"] = payload
            for key in (
                "sequenced_courses",
                "gaps",
                "estimated_weeks",
                "estimated_months",
                "total_learning_hours",
                "hours_per_week",
                "target_role_id",
                "target_role_title",
                "current_skills",
                "rag_catalog_ids",
            ):
                if key in payload and not merged.get(key):
                    merged[key] = payload[key]
            return _attach_timings(merged)
        return _attach_timings(result)

    graph = get_graph()
    with timed_stage("planner.invoke"):
        result = graph.invoke(initial)

    if auto_approve and not result.get("plan") and not result.get("blocked") and not result.get("error"):
        with timed_stage("planner.invoke_auto_approve"):
            result = graph.invoke({**result, "human_approved": True, "awaiting_review": False})

    return _attach_timings(result)

