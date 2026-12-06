from src.tools.course_search import course_search
from src.tools.course_sequencer import course_sequencer, estimate_timeline_weeks, sequence_courses
from src.tools.prereq_resolver import prerequisite_resolver, resolve_prerequisites
from src.tools.role_lookup import role_lookup
from src.tools.skill_gap import compute_gaps, skill_gap_analysis

AGENT_TOOLS = [
    role_lookup,
    skill_gap_analysis,
    course_search,
    course_sequencer,
    prerequisite_resolver,
]

__all__ = [
    "role_lookup",
    "skill_gap_analysis",
    "course_search",
    "course_sequencer",
    "prerequisite_resolver",
    "compute_gaps",
    "sequence_courses",
    "estimate_timeline_weeks",
    "resolve_prerequisites",
    "AGENT_TOOLS",
]
