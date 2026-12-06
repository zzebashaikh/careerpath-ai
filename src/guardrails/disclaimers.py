"""No job-outcome guarantees — advisory-only language (Day 9: guardrails)."""

from __future__ import annotations

ADVISORY_DISCLAIMER = (
    "This career transition plan is an educational recommendation based on your stated "
    "skills, selected career goal and available course catalog. Skill-gap analysis and "
    "timeline estimates are advisory and do not guarantee employment, job readiness or "
    "a specific career outcome. The course catalog is curated demonstration data, not a "
    "live Coursera integration."
)

REFUSAL_JOB_GUARANTEE = (
    "I cannot guarantee job outcomes, hiring, salary increases, or interview success. "
    "I can provide an advisory learning path and skill-gap analysis only."
)

GUARANTEE_PATTERNS = [
    r"\bguarantee(s|d)?\b.*\b(job|hire|hired|employment|salary|offer)\b",
    r"\b(job|hire|employment)\b.*\bguarantee(s|d)?\b",
    r"\bwill (get|land|secure) (a |an )?(job|offer|role)\b",
    r"\bpromise(s|d)?\b.*\b(job|hire|employment)\b",
    r"\bensures? (me )?(a |an )?(job|offer)\b",
]


def strip_guarantee_language(text: str) -> str:
    import re

    out = text
    replacements = [
        (r"\bwill get you (a |an )?job\b", "may help you prepare for roles"),
        (r"\bguarantees? (employment|a job|hiring)\b", "does not guarantee employment"),
        (
            r"\bensures? you (get|land) (a |an )?(job|role)\b",
            "is intended to help you build skills toward a role",
        ),
    ]
    for pat, repl in replacements:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    return out


def requests_job_guarantee(text: str) -> bool:
    import re

    for pat in GUARANTEE_PATTERNS:
        if re.search(pat, text, flags=re.IGNORECASE):
            return True
    return False
