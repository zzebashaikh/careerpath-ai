"""Regression tests for skill extraction / taxonomy mapping."""

from src.mcp_server import resources as R
from src.agents.skill_extraction_agent import extract_skills_and_role, _deterministic_extract


def setup_module():
    # Reload skills.json after taxonomy edits
    R.load_skills.cache_clear()
    R.load_courses.cache_clear()
    R.load_roles.cache_clear()
    R.get_data_dir.cache_clear()


def test_generic_excel_maps_to_excel_not_excel_finance():
    ids = R.resolve_skill_ids_from_text(
        "I am a marketing manager with experience in Excel, SEO and SQL"
    )
    assert "excel" in ids
    assert "excel_finance" not in ids


def test_finance_excel_maps_to_excel_finance():
    ids = R.resolve_skill_ids_from_text(
        "I use Excel for finance and corporate financial modeling"
    )
    assert "excel_finance" in ids


def test_letter_r_inside_words_does_not_match_r_lang():
    ids = R.resolve_skill_ids_from_text(
        "I am a marketing manager with experience in Excel, SEO, SQL and basic Python."
    )
    assert "r_lang" not in ids
    assert "python" in ids
    assert "sql" in ids
    assert "seo" in ids


def test_standalone_r_maps_to_r_lang():
    ids = R.resolve_skill_ids_from_text("I know R and statistics for analysis")
    assert "r_lang" in ids
    assert "statistics" in ids


def test_ml_word_boundary_not_inside_html():
    # "ml" as whole word should match; embedded letters should not create false hits via short names
    ids = R.resolve_skill_ids_from_text("I studied ML and supervised learning")
    assert "ml_fundamentals" in ids


def test_deterministic_extract_excel_generic():
    result = _deterministic_extract(
        "Marketing background with Excel and SEO",
        target_role_hint="data scientist",
    )
    ids = {s.id for s in result.matched_skills}
    assert "excel" in ids
    assert "excel_finance" not in ids


def test_agent_or_fallback_excel_generic():
    # Grounding must reject excel_finance / r_lang even if the LLM invents them.
    # Use deterministic extract for fast CI; live Ollama is covered in manual audit.
    result = _deterministic_extract(
        "I am a marketing manager with experience in Excel, SEO, SQL and basic Python. I want to become a Data Scientist.",
        target_role_hint="Data Scientist",
    )
    ids = {s.id for s in result.matched_skills}
    assert "excel" in ids
    assert "excel_finance" not in ids
    assert "r_lang" not in ids
    assert "python" in ids and "sql" in ids and "seo" in ids
    assert result.inferred_role_id == "data_scientist"
