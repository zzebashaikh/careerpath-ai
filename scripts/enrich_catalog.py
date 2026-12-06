#!/usr/bin/env python3
"""One-shot enrichment: add description/category to courses; align roles with master prompt."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

CATEGORY_BY_PREFIX = {
    "PY": "Programming",
    "SQL": "Data Analysis",
    "STAT": "Statistics",
    "PANDAS": "Data Analysis",
    "VIZ": "Data Analysis",
    "ML": "Machine Learning",
    "UNSUP": "Machine Learning",
    "DL": "Machine Learning",
    "NLP": "Machine Learning",
    "MLOPS": "Machine Learning",
    "GIT": "Programming",
    "API": "Programming",
    "DOCKER": "Cloud Computing",
    "K8S": "Cloud Computing",
    "AWS": "Cloud Computing",
    "CICD": "Cloud Computing",
    "LINUX": "Cloud Computing",
    "DE": "Data Engineering",
    "UX": "UX Design",
    "WIRE": "UX Design",
    "PROTO": "UX Design",
    "UI": "UX Design",
    "USAB": "UX Design",
    "DSYS": "UX Design",
    "PM": "Product Management",
    "METRICS": "Product Management",
    "AB": "Statistics",
    "COMM": "Communication",
    "MKT": "Marketing",
    "SEO": "Marketing",
    "CONTENT": "Marketing",
    "JS": "Programming",
    "FE": "Programming",
    "R": "Statistics",
    "PROJ": "Project Management",
    "CRIT": "Communication",
    "TEACH": "Communication",
    "FEATURE": "Machine Learning",
    "WRANGLE": "Data Analysis",
    "GROWTH": "Product Management",
    "STORIES": "Product Management",
    "FIN": "Finance",
    "ACCT": "Finance",
    "BI": "Business Intelligence",
}


def category_for(catalog_id: str) -> str:
    body = catalog_id.replace("COURSERA-", "")
    code = body.rsplit("-", 1)[0]
    return CATEGORY_BY_PREFIX.get(code, "General")


def describe(course: dict) -> str:
    skills = ", ".join(course.get("skills_taught") or [])
    prereq = course.get("prerequisites") or []
    prereq_txt = (
        f" Prerequisites: {', '.join(prereq)}."
        if prereq
        else " No prerequisites."
    )
    return (
        f"{course['title']} is a curated demonstration course "
        f"(difficulty: {course.get('difficulty', 'beginner')}) that teaches: {skills}."
        f"{prereq_txt} Estimated learning time: {course['estimated_hours']} hours. "
        f"Provider (demo label): {course.get('provider', 'Demo Catalog')}."
    )


def main() -> None:
    courses_path = DATA / "courses.json"
    data = json.loads(courses_path.read_text(encoding="utf-8"))
    for c in data["courses"]:
        c["description"] = describe(c)
        c["category"] = category_for(c["catalog_id"])
        c.setdefault("course_url", None)
    # Extra finance / BI courses if missing
    extra = [
        {
            "catalog_id": "COURSERA-FIN-101",
            "title": "Financial Markets and Analysis Foundations",
            "description": "",
            "skills_taught": ["financial_analysis", "accounting_basics"],
            "prerequisites": [],
            "estimated_hours": 28,
            "difficulty": "beginner",
            "provider": "Yale (demo label)",
            "category": "Finance",
            "course_url": None,
        },
        {
            "catalog_id": "COURSERA-FIN-201",
            "title": "Corporate Finance Essentials",
            "description": "",
            "skills_taught": ["financial_analysis", "excel_finance"],
            "prerequisites": ["COURSERA-FIN-101"],
            "estimated_hours": 24,
            "difficulty": "intermediate",
            "provider": "University of Illinois (demo label)",
            "category": "Finance",
            "course_url": None,
        },
        {
            "catalog_id": "COURSERA-BI-101",
            "title": "Business Intelligence and Dashboards",
            "description": "",
            "skills_taught": ["business_intelligence", "data_viz"],
            "prerequisites": ["COURSERA-SQL-101"],
            "estimated_hours": 22,
            "difficulty": "beginner",
            "provider": "Tableau Learning (demo label)",
            "category": "Business Intelligence",
            "course_url": None,
        },
        {
            "catalog_id": "COURSERA-ACCT-101",
            "title": "Introduction to Financial Accounting",
            "description": "",
            "skills_taught": ["accounting_basics"],
            "prerequisites": [],
            "estimated_hours": 30,
            "difficulty": "beginner",
            "provider": "University of Pennsylvania (demo label)",
            "category": "Finance",
            "course_url": None,
        },
        {
            "catalog_id": "COURSERA-SWE-101",
            "title": "Software Engineering Foundations",
            "description": "",
            "skills_taught": ["software_engineering", "git", "python"],
            "prerequisites": ["COURSERA-PY-101", "COURSERA-GIT-101"],
            "estimated_hours": 32,
            "difficulty": "beginner",
            "provider": "Duke University (demo label)",
            "category": "Programming",
            "course_url": None,
        },
        {
            "catalog_id": "COURSERA-BA-101",
            "title": "Business Analysis Essentials",
            "description": "",
            "skills_taught": ["business_analysis", "requirements_gathering", "communication"],
            "prerequisites": [],
            "estimated_hours": 20,
            "difficulty": "beginner",
            "provider": "IIBA (demo label)",
            "category": "Business Analysis",
            "course_url": None,
        },
    ]
    existing = {c["catalog_id"] for c in data["courses"]}
    for e in extra:
        if e["catalog_id"] not in existing:
            e["description"] = describe(e)
            data["courses"].append(e)

    courses_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Enriched {len(data['courses'])} courses → {courses_path}")


if __name__ == "__main__":
    main()
