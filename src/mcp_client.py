"""MCP client that talks to the Coursera catalog FastMCP server over stdio.

Uses one subprocess session per context manager so multiple tool calls
share a single MCP connection.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

from src.timing import timed_stage

ROOT = Path(__file__).resolve().parents[1]

# MCP subprocess startup + tool round-trip budget (seconds)
MCP_SESSION_TIMEOUT_S = float(os.getenv("CAREERPATH_MCP_TIMEOUT", "90"))


class MCPCatalogClient:
    """Async wrapper around the official MCP Python SDK stdio client."""

    def __init__(self, server_script: Optional[Path] = None):
        self.server_script = server_script or (ROOT / "scripts" / "run_mcp.py")
        self._session = None
        self._cm = None

    async def __aenter__(self) -> "MCPCatalogClient":
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        params = StdioServerParameters(
            command=sys.executable,
            args=[str(self.server_script)],
            env={**os.environ, "PYTHONPATH": str(ROOT)},
        )
        self._cm = stdio_client(params)
        read, write = await self._cm.__aenter__()
        self._session = ClientSession(read, write)
        await self._session.__aenter__()
        await self._session.initialize()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._session is not None:
            await self._session.__aexit__(exc_type, exc, tb)
        if self._cm is not None:
            await self._cm.__aexit__(exc_type, exc, tb)

    async def call_tool(self, name: str, arguments: Optional[dict[str, Any]] = None) -> Any:
        if self._session is None:
            raise RuntimeError("MCP session not started")
        result = await self._session.call_tool(name, arguments or {})
        texts: list[str] = []
        for block in result.content:
            text = getattr(block, "text", None)
            if text:
                texts.append(text)
        raw = "\n".join(texts).strip()
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw

    async def list_tools(self) -> list[str]:
        if self._session is None:
            raise RuntimeError("MCP session not started")
        listed = await self._session.list_tools()
        return [t.name for t in listed.tools]


def _run_async(coro, *, timeout_s: float | None = None):
    timeout_s = MCP_SESSION_TIMEOUT_S if timeout_s is None else timeout_s

    async def _with_timeout():
        return await asyncio.wait_for(coro, timeout=timeout_s)

    try:
        return asyncio.run(_with_timeout())
    except asyncio.TimeoutError as exc:
        raise TimeoutError(
            f"MCP operation exceeded {timeout_s:.0f}s. "
            "Check that scripts/run_mcp.py starts cleanly and is not blocked."
        ) from exc
    except RuntimeError as exc:
        if "running event loop" in str(exc).lower():
            loop = asyncio.new_event_loop()
            try:
                return loop.run_until_complete(asyncio.wait_for(coro, timeout=timeout_s))
            except asyncio.TimeoutError as te:
                raise TimeoutError(
                    f"MCP operation exceeded {timeout_s:.0f}s."
                ) from te
            finally:
                loop.close()
        raise


def call_mcp_tool_sync(name: str, arguments: Optional[dict[str, Any]] = None) -> Any:
    """Single tool call (spawns one MCP server process)."""

    async def _run() -> Any:
        async with MCPCatalogClient() as client:
            return await client.call_tool(name, arguments)

    with timed_stage("mcp.tool", detail=name):
        return _run_async(_run())


def call_mcp_tools_batch(calls: list[tuple[str, dict[str, Any]]]) -> list[Any]:
    """Multiple tool calls in one MCP session (one subprocess)."""

    async def _run() -> list[Any]:
        async with MCPCatalogClient() as client:
            out = []
            for name, args in calls:
                out.append(await client.call_tool(name, args))
            return out

    with timed_stage("mcp.batch", detail=f"{len(calls)} calls"):
        return _run_async(_run())


def warm_catalog_via_mcp() -> dict[str, Any]:
    """List + hydrate courses/roles in a single MCP subprocess (avoids reconnect storms)."""

    async def _run() -> dict[str, Any]:
        async with MCPCatalogClient() as client:
            courses = await client.call_tool("list_courses", {})
            roles = await client.call_tool("list_roles", {})
            skills = await client.call_tool("list_skills", {})
            by_id: dict[str, dict] = {}
            if isinstance(courses, list):
                for c in courses:
                    cid = c.get("catalog_id")
                    if not cid:
                        continue
                    full = await client.call_tool("get_course", {"catalog_id": cid})
                    if isinstance(full, dict) and full.get("catalog_id") and not full.get("error"):
                        by_id[full["catalog_id"]] = full
            role_map: dict[str, Any] = {}
            if isinstance(roles, list):
                for r in roles:
                    rid = r.get("id")
                    if not rid:
                        continue
                    req = await client.call_tool("get_job_market_skills", {"role_id": rid})
                    role_map[rid] = req if isinstance(req, dict) else r
            return {
                "courses_by_id": by_id,
                "roles": role_map,
                "skills": skills if isinstance(skills, list) else [],
            }

    with timed_stage("mcp.warm_catalog_single_session"):
        return _run_async(_run())


def mcp_or_local(tool_name: str, arguments: Optional[dict[str, Any]] = None, local_fn=None) -> Any:
    """Prefer real MCP; fall back to local_fn without inventing catalog data."""
    try:
        return call_mcp_tool_sync(tool_name, arguments)
    except Exception as mcp_err:
        if local_fn is None:
            raise RuntimeError(f"MCP tool '{tool_name}' failed: {mcp_err}") from mcp_err
        data = local_fn()
        if isinstance(data, dict):
            data = {**data, "_source": "local_fallback", "_mcp_error": str(mcp_err)}
        return data
