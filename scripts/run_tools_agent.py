#!/usr/bin/env python3
"""Demo the Day-5 LangChain tools agent (does not replace LangGraph planning)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run CareerPath LangChain tools agent")
    parser.add_argument(
        "query",
        nargs="?",
        default=(
            "Look up the data_scientist role, then compute skill gaps for "
            "excel,sql toward that role, and suggest a course sequence."
        ),
    )
    args = parser.parse_args()

    from src import catalog_cache
    from src.agents.langchain_tools_agent import agent_tool_names, run_career_tools_agent

    catalog_cache.ensure_warm(prefer_mcp=True)
    print("Bound:", ", ".join(agent_tool_names()))
    result = run_career_tools_agent(args.query)
    print(json.dumps({k: result[k] for k in ("agent", "model", "tools_called", "final_text")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
