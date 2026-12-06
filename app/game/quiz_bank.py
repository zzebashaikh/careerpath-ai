"""Optional knowledge checks grounded in skill topics — not Coursera exams."""

from __future__ import annotations

from typing import Any

# Minimal bank keyed by skill_id. Keep short and accurate.
_QUIZ: dict[str, list[dict[str, Any]]] = {
    "statistics": [
        {
            "q": "What does a p-value help you reason about?",
            "choices": [
                "Whether a result is practically useful",
                "Evidence against a null hypothesis under a model",
                "The exact probability the alternative is true",
                "How big the effect size is",
            ],
            "answer": 1,
            "explain": "A p-value quantifies compatibility with the null under assumptions — not practical significance alone.",
        },
        {
            "q": "Mean vs median: when is the median often preferred?",
            "choices": [
                "When data are perfectly symmetric only",
                "When outliers may skew the mean",
                "When you need every value equally weighted always",
                "When n is less than 3",
            ],
            "answer": 1,
            "explain": "The median is more robust to extreme values than the mean.",
        },
        {
            "q": "Correlation close to 0 suggests…",
            "choices": [
                "A strong linear relationship",
                "Little linear association (not necessarily independence)",
                "Causation without association",
                "Measurement error only",
            ],
            "answer": 1,
            "explain": "Near-zero correlation implies weak linear association; nonlinear dependence can still exist.",
        },
    ],
    "sql": [
        {
            "q": "What does INNER JOIN return?",
            "choices": [
                "All rows from both tables",
                "Only matching rows based on the join condition",
                "Only rows unique to the left table",
                "A cartesian product always",
            ],
            "answer": 1,
            "explain": "INNER JOIN keeps rows that match on the join predicate.",
        },
        {
            "q": "GROUP BY is typically paired with…",
            "choices": ["ORDER BY only", "Aggregate functions like COUNT/SUM", "DROP TABLE", "PRIMARY KEY"],
            "answer": 1,
            "explain": "Grouping collapses rows so aggregates can be computed per group.",
        },
        {
            "q": "WHERE filters rows…",
            "choices": [
                "After aggregation",
                "Before aggregation (row-level)",
                "Only on indexes",
                "Only on joined columns",
            ],
            "answer": 1,
            "explain": "WHERE applies to rows before GROUP BY; HAVING filters groups after aggregation.",
        },
    ],
    "python": [
        {
            "q": "Which structure is mutable?",
            "choices": ["tuple", "str", "list", "frozenset"],
            "answer": 2,
            "explain": "Lists can be changed in place; tuples and strings cannot.",
        },
        {
            "q": "What does a list comprehension return?",
            "choices": ["A generator always", "A new list", "None", "A dict"],
            "answer": 1,
            "explain": "List comprehensions eagerly build a new list.",
        },
        {
            "q": "Best practice for reusable logic?",
            "choices": [
                "Copy-paste everywhere",
                "Define functions (and modules) with clear names",
                "One giant script with no names",
                "Only use global variables",
            ],
            "answer": 1,
            "explain": "Functions keep logic testable and reusable.",
        },
    ],
    "excel": [
        {
            "q": "VLOOKUP traditionally looks up values…",
            "choices": [
                "To the left of the key by default",
                "In the first column of a range, returning a column to the right",
                "Only across workbooks",
                "Using fuzzy NLP",
            ],
            "answer": 1,
            "explain": "Classic VLOOKUP searches the leftmost column and returns a value from a column index to the right.",
        },
        {
            "q": "A pivot table is best for…",
            "choices": [
                "Writing VBA only",
                "Summarizing and slicing tabular data interactively",
                "Replacing all databases",
                "Rendering 3D charts exclusively",
            ],
            "answer": 1,
            "explain": "Pivots aggregate and reorient tables for exploration.",
        },
        {
            "q": "Absolute references use…",
            "choices": ["A1", "$A$1", "A$1 only", "#REF!"],
            "answer": 1,
            "explain": "$ locks row/column so references do not shift when filled.",
        },
    ],
}


def quiz_for_skill(skill_id: str) -> list[dict[str, Any]]:
    if skill_id in _QUIZ:
        return list(_QUIZ[skill_id])
    # Generic fallback for any gap skill — still educational, not fabricated as Coursera
    label = skill_id.replace("_", " ")
    return [
        {
            "q": f"When learning {label}, what is a solid first move?",
            "choices": [
                "Skip fundamentals and jump to advanced tools",
                "Practice core concepts with small, concrete examples",
                "Memorize jargon without practice",
                "Ignore prerequisites entirely",
            ],
            "answer": 1,
            "explain": "Small concrete practice beats skipping fundamentals.",
        },
        {
            "q": f"How should you treat {label} progress in CareerPath AI?",
            "choices": [
                "As an official Coursera grade",
                "As user-reported learning progress (advisory)",
                "As a job guarantee",
                "As a live employer assessment",
            ],
            "answer": 1,
            "explain": "Progress here is self-reported and advisory — not employment certification.",
        },
        {
            "q": "Best way to verify understanding?",
            "choices": [
                "Never check your work",
                "Explain the idea simply and solve a small problem",
                "Collect certificates only",
                "Avoid feedback",
            ],
            "answer": 1,
            "explain": "Explaining concepts and solving small problems reveal gaps quickly.",
        },
    ]


def score_quiz(questions: list[dict[str, Any]], answers: list[int]) -> tuple[int, int, list[dict[str, Any]]]:
    correct = 0
    detail = []
    for i, q in enumerate(questions):
        chosen = answers[i] if i < len(answers) else -1
        ok = chosen == q["answer"]
        if ok:
            correct += 1
        detail.append(
            {
                "q": q["q"],
                "correct": ok,
                "explain": q["explain"],
                "chosen": chosen,
                "answer": q["answer"],
            }
        )
    return correct, len(questions), detail
