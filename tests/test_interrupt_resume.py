"""Checkpointed LangGraph interrupt()/Command(resume=...) human review."""

from src import catalog_cache
from src.graph.workflow import run_planner


def setup_module():
    catalog_cache.reset_cache()
    catalog_cache.warm_from_local()


def test_interrupt_then_approve_resume():
    thread = "test-interrupt-approve"
    draft = run_planner(
        current_skill_ids=["digital_marketing", "sql", "communication"],
        target_role_id="data_scientist",
        hours_per_week=8,
        prefer_mcp=False,
        use_interrupt=True,
        thread_id=thread,
    )
    assert draft.get("interrupted") is True
    assert draft.get("awaiting_review") is True
    assert draft.get("sequenced_courses")
    assert not draft.get("plan")

    final = run_planner(
        prefer_mcp=False,
        use_interrupt=True,
        thread_id=thread,
        resume={"approved": True},
    )
    assert final.get("plan")
    assert final["plan"].get("recommended_courses")
    assert not final.get("interrupted")


def test_interrupt_resequence_then_approve():
    thread = "test-interrupt-reseq"
    draft = run_planner(
        current_skill_ids=["teaching", "communication"],
        target_role_id="ux_designer",
        hours_per_week=10,
        prefer_mcp=False,
        use_interrupt=True,
        thread_id=thread,
    )
    assert draft.get("interrupted")
    courses = draft.get("sequenced_courses") or []
    keep = [c["catalog_id"] for c in courses[1:]]  # drop first if any
    dropped = [c["catalog_id"] for c in courses[:1]]

    mid = run_planner(
        prefer_mcp=False,
        use_interrupt=True,
        thread_id=thread,
        resume={
            "approved": False,
            "resequence": True,
            "dropped_catalog_ids": dropped,
            "reordered_catalog_ids": keep,
            "adjusted_hours_per_week": 12,
        },
    )
    # After resequence, graph hits human_review again → another interrupt
    assert mid.get("interrupted") is True or mid.get("plan"), mid.get("error") or mid.get("messages")

    if mid.get("interrupted"):
        # prereq order must remain valid in the new draft
        courses = mid.get("sequenced_courses") or []
        pos = {c["catalog_id"]: c.get("order", i) for i, c in enumerate(courses)}
        for c in courses:
            for p in c.get("prerequisites") or []:
                if p in pos:
                    assert pos[p] < pos[c["catalog_id"]]
        final = run_planner(
            prefer_mcp=False,
            use_interrupt=True,
            thread_id=thread,
            resume={"approved": True},
        )
        assert final.get("plan")
    else:
        assert mid.get("plan")


def test_legacy_reinvoke_still_works():
    draft = run_planner(
        current_skill_ids=["digital_marketing"],
        target_role_id="data_scientist",
        hours_per_week=8,
        auto_approve=False,
        prefer_mcp=False,
        use_interrupt=False,
    )
    assert draft.get("awaiting_review") is True
    assert not draft.get("plan")
    final = run_planner(
        current_skill_ids=["digital_marketing"],
        target_role_id="data_scientist",
        hours_per_week=8,
        auto_approve=True,
        prefer_mcp=False,
        use_interrupt=False,
    )
    assert final.get("plan")
