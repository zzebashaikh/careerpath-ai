"""Tool: look up target role requirements via MCP."""

from __future__ import annotations

import json
from typing import Optional

from langchain_core.tools import tool

from src.mcp_client import mcp_or_local
from src.mcp_server import resources as R


@tool
def role_lookup(role_id_or_name: str) -> str:
    """Look up a career role by id or name and return required skills with levels (via MCP)."""
    role_id = role_id_or_name.strip().lower().replace(" ", "_")
    if not R.get_role(role_id):
        matched = R.match_role_from_text(role_id_or_name)
        if matched:
            role_id = matched

    def local():
        market = R.get_job_market_skills(role_id)
        if not market:
            available = [{"id": r["id"], "title": r["title"]} for r in R.list_roles()]
            return {"error": "Role not found", "available_roles": available}
        return market

    data = mcp_or_local("get_job_market_skills", {"role_id": role_id}, local_fn=local)
    return json.dumps(data, indent=2)


def lookup_role_dict(role_id: str) -> Optional[dict]:
    def local():
        return R.get_job_market_skills(role_id)

    data = mcp_or_local("get_job_market_skills", {"role_id": role_id}, local_fn=local)
    if isinstance(data, dict) and data.get("error"):
        return None
    return data
