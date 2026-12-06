#!/usr/bin/env python3
"""Timed roadmap generation benchmark (MCP + optional Ollama)."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    os.environ.setdefault("CAREERPATH_MCP_TIMEOUT", "120")
    force_det = os.getenv("CAREERPATH_FORCE_DETERMINISTIC", "").lower() in {"1", "true", "yes"}
    prefer_mcp = os.getenv("CAREERPATH_BENCH_MCP", "1").lower() not in {"0", "false", "no"}

    from src import catalog_cache
    from src.graph.workflow import run_planner
    from src.rag.embeddings import embedding_backend, embedding_model_cached
    from src.timing import summary_lines

    catalog_cache.reset_cache()

    print("=== CareerPath generation benchmark ===")
    print(f"prefer_mcp={prefer_mcp} force_deterministic={force_det}")
    print(f"embedding_backend={embedding_backend()} cached={embedding_model_cached()}")

    t0 = time.perf_counter()
    result = run_planner(
        current_skill_ids=["excel", "python", "sql"],
        current_skills_text="excel python sql marketing analytics",
        current_background="Marketing analyst with Excel and some Python/SQL",
        target_role_id="data_analyst",
        hours_per_week=8.0,
        auto_approve=True,
        prefer_mcp=prefer_mcp,
    )
    wall = time.perf_counter() - t0

    print(f"\nwall_clock={wall:.3f}s")
    print(f"blocked={result.get('blocked')} error={result.get('error')}")
    print(f"catalog_source={result.get('catalog_source')}")
    print(f"courses={len(result.get('sequenced_courses') or [])}")
    print(f"extraction_notes={result.get('extraction_notes')}")
    print(f"embedding_cached_after={embedding_model_cached()}")
    print("\n--- stage timings ---")
    for line in result.get("timing_summary") or summary_lines():
        print(line)

    # Second invoke should skip MCP warm + reuse embedding model
    print("\n=== Second invoke (warm caches) ===")
    t1 = time.perf_counter()
    result2 = run_planner(
        current_skill_ids=["excel", "python", "sql"],
        current_skills_text="excel python sql marketing analytics",
        current_background="Marketing analyst with Excel and some Python/SQL",
        target_role_id="data_analyst",
        hours_per_week=8.0,
        auto_approve=True,
        prefer_mcp=prefer_mcp,
    )
    wall2 = time.perf_counter() - t1
    print(f"wall_clock={wall2:.3f}s")
    for line in result2.get("timing_summary") or []:
        print(line)

    # Aggregate top stages from first run
    stages = result.get("stage_timings") or []
    ranked = sorted(
        [s for s in stages if s.get("duration_s") is not None],
        key=lambda s: s["duration_s"],
        reverse=True,
    )
    print("\n=== Bottleneck ranking (first run) ===")
    for s in ranked[:12]:
        print(f"{s['duration_s']:.3f}s  {s['stage']}  [{ 'OK' if s.get('success') else 'FAIL' }] {s.get('detail') or ''}")

    out = ROOT / "artifacts" / "bench_generation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "wall_first_s": wall,
                "wall_second_s": wall2,
                "timings_first": stages,
                "timings_second": result2.get("stage_timings"),
                "summary_first": result.get("timing_summary"),
                "summary_second": result2.get("timing_summary"),
            },
            indent=2,
        )
    )
    print(f"\nWrote {out}")
    return 0 if not result.get("error") and not result.get("blocked") else 1


if __name__ == "__main__":
    raise SystemExit(main())
