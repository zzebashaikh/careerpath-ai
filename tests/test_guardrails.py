from src.guardrails.disclaimers import ADVISORY_DISCLAIMER, requests_job_guarantee
from src.guardrails.input_filter import filter_input
from src.guardrails.output_validator import validate_course_ids
from src.schemas import SequencedCourse


def test_third_party_rejected():
    r = filter_input("Please analyze my friend's LinkedIn profile skills")
    assert r.allowed is False


def test_self_query_allowed():
    r = filter_input("I want to transition from marketing to data science")
    assert r.allowed is True


def test_job_guarantee_detected():
    assert requests_job_guarantee("guarantee me a job after these courses")


def test_disclaimer_present():
    assert "advisory" in ADVISORY_DISCLAIMER.lower()
    assert "guarantee" in ADVISORY_DISCLAIMER.lower()


def test_invalid_catalog_id_caught():
    courses = [
        SequencedCourse(
            catalog_id="FAKE-999",
            title="Hallucinated",
            order=1,
            estimated_hours=10,
            estimated_weeks=1,
        )
    ]
    errors = validate_course_ids(courses)
    assert errors
