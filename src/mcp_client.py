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

ROOT = Path(__file__).resolve().parents[1]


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


def _run_async(coro):
    try:
        return asyncio.run(coro)
    except RuntimeError as exc:
        if "running event loop" in str(exc).lower():
            loop = asyncio.new_event_loop()
            try:
                return loop.run_until_complete(coro)
            finally:
                loop.close()
        raise


def call_mcp_tool_sync(name: str, arguments: Optional[dict[str, Any]] = None) -> Any:
    """Single tool call (spawns one MCP server process)."""

    async def _run() -> Any:
        async with MCPCatalogClient() as client:
            return await client.call_tool(name, arguments)

    return _run_async(_run())


def call_mcp_tools_batch(calls: list[tuple[str, dict[str, Any]]]) -> list[Any]:
    """Multiple tool calls in one MCP session (one subprocess)."""

    async def _run() -> list[Any]:
        async with MCPCatalogClient() as client:
            out = []
            for name, args in calls:
                out.append(await client.call_tool(name, args))
            return out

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
