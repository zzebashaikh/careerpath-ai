"""Optional knowledge challenges — practice only, not Coursera exams."""

from __future__ import annotations

import streamlit as st

from app.game.achievements import ACHIEVEMENTS, evaluate_achievements
from app.game.quiz_bank import quiz_for_skill, score_quiz
from app.game.streak import record_learning_day
from app.game.xp import award_xp
from app.ui_state import go, toast
from src.mcp_server import resources as R


def render_quiz() -> None:
    st.markdown(
        """
        <div class="cp-page-head">
          <div class="cp-kicker">Challenges</div>
          <h1 class="cp-display" style="margin:0;">Knowledge challenge</h1>
        </div>
        <p class="cp-meta" style="margin:0.35rem 0 0.75rem 0;">
          Optional practice — not an official Coursera assessment.
        </p>
        """,
        unsafe_allow_html=True,
    )

    skills = R.all_skills_flat()
    skill_ids = [s["id"] for s in skills]
    labels = {s["id"]: s["name"] for s in skills}

    plan = st.session_state.final_plan or st.session_state.draft
    gap_ids = []
    if plan:
        gap_ids = [
            g.get("skill_id")
            for g in (plan.get("identified_gaps") or plan.get("gaps") or [])
            if g.get("skill_id")
        ]

    default = st.session_state.quiz_skill or (gap_ids[0] if gap_ids else (skill_ids[0] if skill_ids else "statistics"))
    if default not in skill_ids and skill_ids:
        options = [default] + skill_ids
    else:
        options = skill_ids or [default]

    skill = st.selectbox(
        "Skill focus",
        options=options,
        index=options.index(default) if default in options else 0,
        format_func=lambda sid: labels.get(sid, sid.replace("_", " ").title()),
        key="quiz_skill_select",
    )
    st.session_state.quiz_skill = skill

    questions = quiz_for_skill(skill)
    st.caption(f"{len(questions)} questions · Multiple choice · Practice only")

    answers: list[int] = []
    for i, q in enumerate(questions):
        st.markdown(f"**Q{i + 1}. {q['q']}**")
        choice = st.radio(
            f"q_{skill}_{i}",
            options=list(range(len(q["choices"]))),
            format_func=lambda idx, choices=q["choices"]: choices[idx],
            key=f"quiz_ans_{skill}_{i}",
            label_visibility="collapsed",
        )
        answers.append(int(choice))

    if st.button("Submit challenge", type="primary"):
        correct, total, detail = score_quiz(questions, answers)
        st.session_state.quiz_last_result = {
            "correct": correct,
            "total": total,
            "detail": detail,
            "skill": skill,
        }
        game = dict(st.session_state.game)
        game, amount, msg = award_xp(game, "complete_quiz", unique_key=f"quiz:{skill}")
        game, _, _ = record_learning_day(game)
        passed = list(game.get("quizzes_passed") or [])
        if correct >= max(1, total // 2) and skill not in passed:
            passed.append(skill)
        game["quizzes_passed"] = passed
        game, newly = evaluate_achievements(game, context={"quiz_done": True})
        st.session_state.game = game
        toast(f"Score {correct}/{total}. {msg}" if amount else f"Score {correct}/{total}.")
        if newly:
            titles = [ACHIEVEMENTS.get(a, {}).get("title", a) for a in newly]
            toast(f"Achievement unlocked: {', '.join(titles)}")
        st.rerun()

    result = st.session_state.get("quiz_last_result")
    if result and result.get("skill") == skill:
        st.markdown(
            f'<div class="cp-callout">Score: <strong>{result["correct"]}/{result["total"]}</strong></div>',
            unsafe_allow_html=True,
        )
        for d in result.get("detail") or []:
            mark = "✓" if d["correct"] else "✗"
            st.markdown(f"{mark} **{d['q']}**  \n_{d['explain']}_")

    if st.button("Back to learning roadmap"):
        go("quests")
        st.rerun()
