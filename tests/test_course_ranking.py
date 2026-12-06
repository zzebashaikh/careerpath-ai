from src import catalog_cache
from src.mcp_server import resources as R
from src.schemas import GapItem, SkillLevel
from src.tools.course_sequencer import select_courses_for_gaps, sequence_courses


def setup_module():
    R.load_skills.cache_clear()
    R.load_courses.cache_clear()
    catalog_cache.reset_cache()
    catalog_cache.warm_from_local()


def test_statistics_gap_prefers_stat_over_r():
    gaps = [
        GapItem(
            skill_id="statistics",
            skill_name="Statistics",
            current_level=SkillLevel.NONE,
            required_level=SkillLevel.INTERMEDIATE,
            severity=1.0,
        )
    ]
    selected = select_courses_for_gaps(gaps, already_have_skills={"python"})
    assert "COURSERA-STAT-101" in selected
    assert "COURSERA-R-101" not in selected


def test_sequence_marketing_to_ds_avoids_r_course():
    gaps = [
        GapItem(skill_id=s, skill_name=s, current_level=SkillLevel.NONE, required_level=SkillLevel.INTERMEDIATE, severity=0.8)
        for s in ["statistics", "pandas", "ml_fundamentals", "data_viz", "data_wrangling", "model_eval"]
    ]
    seq, err = sequence_courses(gaps, hours_per_week=8, already_have_skills={"python", "sql", "seo"})
    assert err is None
    ids = [c.catalog_id for c in seq]
    assert "COURSERA-R-101" not in ids
    assert "COURSERA-STAT-101" in ids or "COURSERA-ML-101" in ids
    # prereq order still valid
    pos = {c.catalog_id: c.order for c in seq}
    for c in seq:
        for p in c.prerequisites:
            if p in pos:
                assert pos[p] < c.order
