"""Input filter: reject third-party profile queries and unsafe asks (Day 9)."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class FilterResult:
    allowed: bool
    reason: str = ""
    sanitized_text: str = ""


THIRD_PARTY_PATTERNS = [
    r"\bmy (friend|colleague|coworker|boss|manager|spouse|partner|wife|husband|child|son|daughter)'?s?\b",
    r"\b(his|her|their) (skills?|profile|resume|cv|linkedin)\b",
    r"\bsomeone else'?s?\b",
    r"\banother (person|user|student)'?s?\b",
    r"\b(look up|analyze|fetch|scrape)\b.*\b(linkedin|profile)\b",
    r"linkedin\.com/in/\S+",
    r"\b[A-Z][a-z]+ [A-Z][a-z]+'s (skills?|profile|resume)\b",
]

EMAIL_PATTERN = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"


def filter_input(text: str, *, allow_self: bool = True) -> FilterResult:
    """
    Reject queries about third parties' profiles / PII.
    Self-referential planning queries are allowed.
    """
    if not text or not text.strip():
        return FilterResult(allowed=True, sanitized_text="")

    raw = text.strip()

    for pat in THIRD_PARTY_PATTERNS:
        if re.search(pat, raw, flags=re.IGNORECASE):
            return FilterResult(
                allowed=False,
                reason=(
                    "Queries about third parties' skills, profiles, or LinkedIn pages "
                    "are not allowed. Please describe only your own skills and target role."
                ),
                sanitized_text="",
            )

    # Strip emails of apparent third parties (keep request but warn-strip)
    sanitized = re.sub(EMAIL_PATTERN, "[redacted-email]", raw)
    if re.search(EMAIL_PATTERN, raw) and not re.search(r"\bmy\b.*@", raw, re.I):
        # Any email in input is treated as potential PII — reject
        return FilterResult(
            allowed=False,
            reason="Please do not include email addresses or other people's contact details.",
            sanitized_text="",
        )

    return FilterResult(allowed=True, sanitized_text=sanitized)
