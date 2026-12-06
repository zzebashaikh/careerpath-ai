"""Gamification layer — separate from TransitionPlan / LangGraph core."""

from app.game.achievements import ACHIEVEMENTS, evaluate_achievements
from app.game.progress import CourseStatus, set_course_status
from app.game.quests import build_quests_from_plan
from app.game.skill_tree import build_skill_tree
from app.game.streak import record_learning_day
from app.game.xp import XP_REWARDS, award_xp, level_from_xp

__all__ = [
    "ACHIEVEMENTS",
    "CourseStatus",
    "XP_REWARDS",
    "award_xp",
    "build_quests_from_plan",
    "build_skill_tree",
    "evaluate_achievements",
    "level_from_xp",
    "record_learning_day",
    "set_course_status",
]
