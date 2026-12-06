from src import catalog_cache
from src.graph.workflow import run_planner
from src.guardrails.input_filter import filter_input


def setup_module():
    catalog_cache.reset_cache()
    catalog_cache.warm_from_local()


def test_end_to_end_marketing_to_ds():
    result = run_planner(
        current_skill_ids=["digital_marketing", "sql", "communication"],
        current_skills_text="marketing manager with basic SQL",
        target_role_id="data_scientist",
        hours_per_week=8,
        auto_approve=True,
        prefer_mcp=False,
    )
    assert not result.get("blocked")
    assert result.get("plan"), result.get("error") or result.get("messages")
    plan = result["plan"]
    courses = plan.get("recommended_courses") or []
    assert courses
    assert all(c.get("catalog_id") for c in courses)
    assert "advisory" in plan["disclaimer"].lower()
    # Timeline should shrink with more hours
    result2 = run_planner(
        current_skill_ids=["digital_marketing", "sql", "communication"],
        target_role_id="data_scientist",
        hours_per_week=20,
        auto_approve=True,
        prefer_mcp=False,
    )
    assert result2["plan"]["estimated_weeks"] < plan["estimated_weeks"]


def test_blocked_third_party():
    assert filter_input("analyze my colleague's resume").allowed is False
    result = run_planner(
        free_text_query="analyze my friend's LinkedIn profile",
        target_role_id="data_scientist",
        auto_approve=True,
        prefer_mcp=False,
    )
    assert result.get("blocked") is True
