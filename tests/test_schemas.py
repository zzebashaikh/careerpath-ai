from src.schemas import Course, GapItem, PlanStatus, Skill, SkillLevel, TransitionPlan


def test_skill_and_course_models():
    s = Skill(id="python", name="Python", domain="programming", level=SkillLevel.INTERMEDIATE)
    c = Course(
        catalog_id="COURSERA-PY-101",
        title="Python for Everybody",
        description="demo",
        skills_taught=["python"],
        estimated_hours=40,
        category="Programming",
    )
    assert s.id == "python"
    assert c.catalog_id.startswith("COURSERA-")


def test_transition_plan_requires_disclaimer_and_ids():
    plan = TransitionPlan(
        current_skills=[],
        target_role="Data Scientist",
        identified_gaps=[],
        recommended_courses=[],
        estimated_weeks=1,
        disclaimer="This plan is advisory and does not guarantee employment.",
        status=PlanStatus.DRAFT,
    )
    assert plan.status == PlanStatus.DRAFT
    assert "advisory" in plan.disclaimer.lower()


def test_gap_item():
    g = GapItem(
        skill_id="python",
        skill_name="Python",
        current_level=SkillLevel.NONE,
        required_level=SkillLevel.INTERMEDIATE,
        severity=0.8,
    )
    assert g.severity == 0.8
