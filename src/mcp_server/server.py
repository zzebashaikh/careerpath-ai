"""Custom MCP server exposing curated course catalog, skill taxonomy, and roles.

Syllabus Day 8: MCP + LangGraph.
"""

from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer

from src.mcp_server import resources as R

# MCP SDK 2.x: FastMCP was renamed to MCPServer
mcp = MCPServer(
    "coursera-career-catalog",
    instructions=(
        "Curated demonstration Coursera-style catalog MCP. "
        "Exposes courses, skill taxonomy, role requirements, and job-market skills. "
        "All course recommendations must cite catalog_id. "
        "This is mock academic data, not a live Coursera API."
    ),
)


@mcp.tool()
def list_courses() -> str:
    """List all courses in the curated catalog."""
    courses = [
        {
            "catalog_id": c["catalog_id"],
            "title": c["title"],
            "skills_taught": c["skills_taught"],
            "estimated_hours": c["estimated_hours"],
            "difficulty": c["difficulty"],
            "category": c.get("category"),
            "prerequisites": c.get("prerequisites", []),
        }
        for c in R.list_courses()
    ]
    return json.dumps(courses, indent=2)


@mcp.tool()
def get_course(catalog_id: str) -> str:
    """Get a single course by catalog_id."""
    course = R.get_course(catalog_id)
    if not course:
        return json.dumps({"error": f"Course not found: {catalog_id}"})
    return json.dumps(course, indent=2)


@mcp.tool()
def search_courses_by_skill(skill_id: str) -> str:
    """Find courses that teach a given skill_id."""
    return json.dumps(R.search_courses_by_skill(skill_id), indent=2)


@mcp.tool()
def search_courses(query: str) -> str:
    """Keyword search across course titles, descriptions, categories, and skills."""
    q = (query or "").lower().strip()
    tokens = [t for t in q.replace(",", " ").split() if len(t) > 2]
    hits = []
    for c in R.list_courses():
        blob = " ".join(
            [
                c.get("title", ""),
                c.get("description", ""),
                c.get("category", ""),
                " ".join(c.get("skills_taught", [])),
            ]
        ).lower()
        if not q:
            continue
        if q in blob:
            hits.append(c)
            continue
        if tokens and any(t in blob for t in tokens):
            hits.append(c)
    # Prefer courses matching more tokens
    if tokens:
        hits.sort(key=lambda c: -sum(
            1 for t in tokens
            if t in f"{c.get('title','')} {c.get('description','')} {' '.join(c.get('skills_taught',[]))}".lower()
        ))
    return json.dumps(hits, indent=2)


@mcp.tool()
def get_course_prerequisites(catalog_id: str) -> str:
    """Return direct prerequisites for a course."""
    course = R.get_course(catalog_id)
    if not course:
        return json.dumps({"error": f"Course not found: {catalog_id}"})
    return json.dumps(
        {
            "catalog_id": catalog_id,
            "prerequisites": course.get("prerequisites", []),
        },
        indent=2,
    )


@mcp.tool()
def list_skills() -> str:
    """List all skills in the taxonomy (flat)."""
    return json.dumps(R.all_skills_flat(), indent=2)


@mcp.tool()
def get_skill(skill_id: str) -> str:
    """Get a single skill by id."""
    skill = R.skill_by_id(skill_id)
    if not skill:
        return json.dumps({"error": f"Skill not found: {skill_id}"})
    return json.dumps(skill, indent=2)


@mcp.tool()
def get_skill_taxonomy() -> str:
    """Return the full skill taxonomy grouped by domain."""
    return json.dumps(R.get_skill_taxonomy(), indent=2)


@mcp.tool()
def list_roles() -> str:
    """List target career roles available for transition planning."""
    roles = [
        {
            "id": r["id"],
            "title": r["title"],
            "seniority": r.get("seniority"),
            "description": r.get("description"),
        }
        for r in R.list_roles()
    ]
    return json.dumps(roles, indent=2)


@mcp.tool()
def get_role_requirements(role_id: str) -> str:
    """Get required skills and levels for a target role."""
    req = R.get_role_requirements(role_id)
    if not req:
        return json.dumps({"error": f"Role not found: {role_id}"})
    return json.dumps(req, indent=2)


@mcp.tool()
def get_job_market_skills(role_id: str) -> str:
    """Get job-market skill requirements with importance weights for a role."""
    data = R.get_job_market_skills(role_id)
    if not data:
        return json.dumps({"error": f"Role not found: {role_id}"})
    return json.dumps(data, indent=2)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
