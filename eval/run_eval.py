#!/usr/bin/env python3
"""Evaluate the planner against 10 ground-truth transition scenarios."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import catalog_cache
from src.graph.workflow import run_planner
from src.mcp_server import resources as R


def skill_coverage(predicted_courses: list[dict], must_cover: list[str]) -> dict:
    taught: set[str] = set()
    for c in predicted_courses:
        meta = R.get_course(c["catalog_id"])
        if meta:
            taught.update(meta.get("skills_taught", []))
        taught.update(c.get("closes_gaps") or [])
    must = set(must_cover)
    tp = len(taught & must)
    precision = tp / len(taught) if taught else 0.0
    recall = tp / len(must) if must else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "missing_skills": sorted(must - taught),
    }


def sequence_overlap(predicted_ids: list[str], optimal_ids: list[str], extras: list[str]) -> dict:
    pred = set(predicted_ids)
    opt = set(optimal_ids)
    allowed = opt | set(extras)
    overlap = pred & opt
    recall = len(overlap) / len(opt) if opt else 0.0
    unexpected = sorted(pred - allowed)
    pos = {cid: i for i, cid in enumerate(predicted_ids)}
    pairs_ok = pairs_total = 0
    for a, b in zip(optimal_ids, optimal_ids[1:]):
        if a in pos and b in pos:
            pairs_total += 1
            if pos[a] < pos[b]:
                pairs_ok += 1
    # If no overlapping adjacent pairs exist, do not penalize order
    order_score = pairs_ok / pairs_total if pairs_total else 1.0
    return {
        "optimal_recall": round(recall, 3),
        "order_agreement": round(order_score, 3),
        "unexpected_courses": unexpected,
    }


def timeline_ok(weeks: float, week_range: list[float]) -> bool:
    lo, hi = week_range
    return lo <= weeks <= hi


def main() -> None:
    catalog_cache.reset_cache()
    catalog_cache.warm_from_local()

    scenarios = json.loads((Path(__file__).parent / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]
    rows = []
    print("=" * 72)
    print("Career Transition Planner — Eval (10 scenarios)")
    print("=" * 72)

    for sc in scenarios:
        gt = sc["ground_truth"]
        result = run_planner(
            current_skill_ids=sc["current_skill_ids"],
            current_skills_text=sc.get("current_skills_text", ""),
            target_role_id=sc["target_role_id"],
            hours_per_week=float(sc.get("hours_per_week", 8)),
            auto_approve=True,
            prefer_mcp=False,
        )
        plan = result.get("plan") or {}
        courses = plan.get("recommended_courses") or plan.get("sequenced_courses") or result.get("sequenced_courses") or []
        pred_ids = [c["catalog_id"] for c in courses]
        weeks = float(plan.get("estimated_weeks") or result.get("estimated_weeks") or 0)

        # Course ID validity
        invalid_ids = [cid for cid in pred_ids if not R.get_course(cid)]

        cov = skill_coverage(courses, gt["must_cover_skills"])
        seq = sequence_overlap(pred_ids, gt["optimal_course_ids"], gt.get("acceptable_extra_courses", []))
        time_ok = timeline_ok(weeks, gt["week_range"])
        prereq_ok = True
        pos = {c["catalog_id"]: c.get("order", i) for i, c in enumerate(courses)}
        for c in courses:
            for p in c.get("prerequisites") or []:
                if p in pos and pos[p] >= pos[c["catalog_id"]]:
                    prereq_ok = False

        passed = (
            cov["recall"] >= 0.7
            and seq["order_agreement"] >= 0.5
            and time_ok
            and prereq_ok
            and not invalid_ids
        )

        row = {
            "id": sc["id"],
            "name": sc["name"],
            "passed": passed,
            "skill_f1": cov["f1"],
            "skill_precision": cov["precision"],
            "skill_recall": cov["recall"],
            "optimal_recall": seq["optimal_recall"],
            "order_agreement": seq["order_agreement"],
            "weeks": weeks,
            "timeline_ok": time_ok,
            "prereq_ok": prereq_ok,
            "invalid_ids": invalid_ids,
            "n_courses": len(pred_ids),
            "missing_skills": cov["missing_skills"],
            "unexpected_courses": seq["unexpected_courses"],
            "predicted_ids": pred_ids,
        }
        rows.append(row)
        status = "PASS" if passed else "FAIL"
        print(f"\n[{status}] {sc['name']}")
        print(
            f"  precision={cov['precision']:.2f} recall={cov['recall']:.2f} f1={cov['f1']:.2f}  "
            f"opt_recall={seq['optimal_recall']:.2f} order={seq['order_agreement']:.2f}  "
            f"weeks={weeks} prereq_ok={prereq_ok}"
        )
        if cov["missing_skills"]:
            print(f"  missing skills: {cov['missing_skills']}")
        if invalid_ids:
            print(f"  INVALID IDS: {invalid_ids}")

    n_pass = sum(1 for r in rows if r["passed"])
    avg_f1 = sum(r["skill_f1"] for r in rows) / len(rows)
    avg_recall = sum(r["skill_recall"] for r in rows) / len(rows)
    avg_precision = sum(r.get("skill_precision", 0) for r in rows) / len(rows)
    print("\n" + "=" * 72)
    print(
        f"Summary: {n_pass}/{len(rows)} passed | "
        f"avg precision={avg_precision:.3f} | avg recall={avg_recall:.3f} | avg F1={avg_f1:.3f}"
    )
    print("=" * 72)

    out_path = Path(__file__).parent / "last_results.json"
    out_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"Wrote {out_path}")
    if n_pass < len(rows) * 0.6:
        sys.exit(1)


if __name__ == "__main__":
    main()
