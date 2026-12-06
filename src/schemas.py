"""Pydantic data models for the Career Transition Planner.

Note: This file defines Pydantic models (validation/schemas).
The Pydantic AI *agent* lives in src/agents/skill_extraction_agent.py.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class SkillLevel(str, Enum):
    NONE = "none"
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


LEVEL_RANK = {
    SkillLevel.NONE: 0,
    SkillLevel.BEGINNER: 1,
    SkillLevel.INTERMEDIATE: 2,
    SkillLevel.ADVANCED: 3,
}


class PlanStatus(str, Enum):
    DRAFT = "draft"
    AWAITING_REVIEW = "awaiting_review"
    APPROVED = "approved"
    BLOCKED = "blocked"
    ERROR = "error"


class Skill(BaseModel):
    id: str
    name: str
    domain: str
    level: SkillLevel = SkillLevel.BEGINNER


class Course(BaseModel):
    catalog_id: str = Field(..., description="Stable catalog ID from curated demo catalog")
    title: str
    description: str = ""
    skills_taught: list[str]
    prerequisites: list[str] = Field(default_factory=list)
    estimated_hours: int = Field(..., ge=1)
    difficulty: str = "beginner"
    category: str = "General"
    course_url: Optional[str] = None
    provider: Optional[str] = None

    @field_validator("catalog_id")
    @classmethod
    def catalog_id_nonempty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("catalog_id is required")
        return v.strip()


class GapItem(BaseModel):
    skill_id: str
    skill_name: str
    current_level: SkillLevel
    required_level: SkillLevel
    severity: float = Field(..., ge=0.0, le=1.0, description="Importance-weighted gap severity")


class SequencedCourse(BaseModel):
    catalog_id: str
    title: str
    order: int = Field(..., ge=1)
    estimated_hours: int = Field(..., ge=1)
    estimated_weeks: float = Field(..., ge=0)
    closes_gaps: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    description: str = ""
    category: str = ""

    # Backward-compatible alias used by earlier UI code
    @property
    def weeks(self) -> float:
        return self.estimated_weeks


class TransitionPlan(BaseModel):
    """Typed career transition plan — advisory only, not a job guarantee."""

    current_skills: list[Skill]
    target_role: str
    target_role_id: str = ""
    target_skills: list[Skill] = Field(default_factory=list)
    identified_gaps: list[GapItem] = Field(default_factory=list)
    recommended_courses: list[SequencedCourse] = Field(default_factory=list)
    estimated_weeks: float = Field(..., ge=0)
    estimated_months: float = Field(default=0.0, ge=0)
    total_learning_hours: int = Field(default=0, ge=0)
    weekly_study_hours: float = Field(default=8.0, ge=1)
    disclaimer: str
    status: PlanStatus = PlanStatus.DRAFT
    notes: Optional[str] = None
    rag_context_ids: list[str] = Field(default_factory=list)

    # Compatibility aliases for earlier field names
    @property
    def gaps(self) -> list[GapItem]:
        return self.identified_gaps

    @property
    def sequenced_courses(self) -> list[SequencedCourse]:
        return self.recommended_courses

    @property
    def hours_per_week(self) -> float:
        return self.weekly_study_hours

    @field_validator("recommended_courses")
    @classmethod
    def every_course_has_catalog_id(cls, courses: list[SequencedCourse]) -> list[SequencedCourse]:
        for c in courses:
            if not c.catalog_id or not c.catalog_id.strip():
                raise ValueError(f"Course '{c.title}' missing catalog_id")
        return courses


class SkillExtractionResult(BaseModel):
    """Structured output from the Pydantic AI extraction agent."""

    matched_skills: list[Skill] = Field(default_factory=list)
    unmatched_mentions: list[str] = Field(
        default_factory=list,
        description="Skill phrases that could not be mapped to taxonomy IDs",
    )
    inferred_role_id: Optional[str] = None
    inferred_role_title: Optional[str] = None
    confidence_notes: str = ""


class PlannerInput(BaseModel):
    """Validated user input for the planner."""

    current_skill_ids: list[str] = Field(default_factory=list)
    current_skills_text: str = ""
    target_role_id: str
    weekly_study_hours: float = Field(default=8.0, ge=1, le=60)
    free_text_query: str = ""
    current_background: str = ""
