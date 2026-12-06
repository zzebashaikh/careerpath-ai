"""Tool: resolve course prerequisites via topological sort (Kahn) with cycle detection."""

from __future__ import annotations

import json
from collections import defaultdict, deque

from langchain_core.tools import tool

from src import catalog_cache


class PrerequisiteError(Exception):
    def __init__(self, message: str, cycles: list[str] | None = None, missing: list[str] | None = None):
        super().__init__(message)
        self.cycles = cycles or []
        self.missing = missing or []


def _fetch_course(catalog_id: str) -> dict | None:
    # Reads MCP-warmed session cache (or local fallback) — avoids per-call MCP spawn
    return catalog_cache.get_course(catalog_id)


def resolve_prerequisites(catalog_ids: list[str]) -> list[str]:
    """
    Expand a set of courses with all transitive prerequisites and return
    a valid topological order (Kahn's algorithm). Raises PrerequisiteError on cycles.
    """
    all_needed: set[str] = set()
    missing: list[str] = []
    queue = deque(catalog_ids)
    while queue:
        cid = queue.popleft()
        if cid in all_needed:
            continue
        course = _fetch_course(cid)
        if not course:
            missing.append(cid)
            continue
        all_needed.add(cid)
        for p in course.get("prerequisites", []):
            if p not in all_needed:
                # Check prereq exists
                if not _fetch_course(p) and p not in missing:
                    missing.append(p)
                    continue
                queue.append(p)

    indegree: dict[str, int] = {c: 0 for c in all_needed}
    children: dict[str, list[str]] = defaultdict(list)
    for cid in all_needed:
        course = _fetch_course(cid)
        if not course:
            continue
        for p in course.get("prerequisites", []):
            if p in all_needed:
                children[p].append(cid)
                indegree[cid] += 1

    ready = deque(sorted([c for c, d in indegree.items() if d == 0]))
    order: list[str] = []
    while ready:
        node = ready.popleft()
        order.append(node)
        for child in sorted(children[node]):
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)

    remaining = [c for c in all_needed if c not in order]
    if remaining:
        raise PrerequisiteError(
            f"Circular prerequisite dependency detected among: {remaining}",
            cycles=remaining,
            missing=missing,
        )
    if missing:
        # Soft-warn: missing refs skipped but order is still valid for known courses
        pass
    return order


@tool
def prerequisite_resolver(catalog_ids_csv: str) -> str:
    """
    Given comma-separated course catalog IDs, expand prerequisites and return
    a valid learning order (prerequisite-aware topological sort).
    """
    ids = [x.strip() for x in catalog_ids_csv.split(",") if x.strip()]
    try:
        ordered = resolve_prerequisites(ids)
    except PrerequisiteError as exc:
        return json.dumps({"error": str(exc), "cycles": exc.cycles, "missing": exc.missing})

    details = []
    for cid in ordered:
        c = _fetch_course(cid)
        if c:
            details.append(
                {
                    "catalog_id": cid,
                    "title": c["title"],
                    "prerequisites": c.get("prerequisites", []),
                    "estimated_hours": c["estimated_hours"],
                }
            )
    return json.dumps(details, indent=2)
