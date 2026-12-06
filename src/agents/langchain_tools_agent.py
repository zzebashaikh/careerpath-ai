"""Day 5 — LangChain tool-calling agent over career catalog tools.

This module is the genuine agent/tool-calling execution loop required by the
assignment. It binds the LangChain ``@tool`` definitions in ``src.tools``
(role lookup, skill-gap analysis, course search/sequencing, prerequisite
resolver) and runs them through ``langchain.agents.create_agent``.

Architecture note
-----------------
* **LangGraph planner** (``src.graph.workflow``) remains the primary
  deterministic orchestrator for TransitionPlan generation.
* **This agent** demonstrates LLM-driven tool selection/calling for the same
  Day-5 tool surface. It does **not** replace LangGraph nodes and does not
  invent a second planner pipeline.

Requires Ollama (ChatOllama) for live runs. Tests may inject a fake chat model.
"""

from __future__ import annotations

import os
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from src.tools import AGENT_TOOLS
from src.timing import timed_stage

SYSTEM_PROMPT = (
    "You are CareerPath AI's catalog tools agent. "
    "Use ONLY the provided tools to look up roles, analyze skill gaps, "
    "search/sequence courses, and resolve prerequisites. "
    "Never invent catalog IDs or skill IDs. "
    "Prefer short tool-backed answers. "
    "Plans are advisory — never guarantee jobs or salaries."
)

# Required Day-5 tool surface (names must match @tool definitions)
REQUIRED_TOOL_NAMES = {
    "role_lookup",
    "skill_gap_analysis",
    "course_search",
    "course_sequencer",
    "prerequisite_resolver",
}


def build_tools_agent(
    *,
    model: BaseChatModel | None = None,
    tools: list | None = None,
):
    """Compile a LangChain tool-calling agent bound to Day-5 catalog tools."""
    from langchain.agents import create_agent

    if model is None:
        from src.llm import get_chat_model, llm_available

        if not llm_available():
            raise RuntimeError(
                "Ollama is not reachable. Start Ollama (llama3.2) to run the "
                "LangChain tools agent, or inject a chat model in tests."
            )
        model = get_chat_model()

    bound_tools = list(tools if tools is not None else AGENT_TOOLS)
    if not bound_tools:
        raise ValueError("AGENT_TOOLS is empty — Day-5 tools are required")

    names = {getattr(t, "name", "") for t in bound_tools}
    missing = REQUIRED_TOOL_NAMES - names
    if missing:
        raise ValueError(f"Day-5 AGENT_TOOLS missing required tools: {sorted(missing)}")

    return create_agent(
        model,
        bound_tools,
        system_prompt=SYSTEM_PROMPT,
        name="careerpath-tools-agent",
    )


def _tool_names_from_messages(messages: list[BaseMessage]) -> list[str]:
    names: list[str] = []
    for msg in messages:
        if isinstance(msg, ToolMessage):
            # ToolMessage.name is set by ToolNode
            if getattr(msg, "name", None):
                names.append(str(msg.name))
        elif isinstance(msg, AIMessage) and getattr(msg, "tool_calls", None):
            for tc in msg.tool_calls or []:
                name = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", None)
                if name:
                    names.append(str(name))
    # Preserve order, unique
    seen: set[str] = set()
    ordered: list[str] = []
    for n in names:
        if n not in seen:
            seen.add(n)
            ordered.append(n)
    return ordered


def run_career_tools_agent(
    query: str,
    *,
    model: BaseChatModel | None = None,
    recursion_limit: int = 12,
) -> dict[str, Any]:
    """Run the Day-5 LangChain tools agent on a natural-language query.

    Returns:
        final_text, tools_called, messages, model_name
    """
    text = (query or "").strip()
    if not text:
        raise ValueError("query is required for the LangChain tools agent")

    with timed_stage("langchain.tools_agent") as stage:
        agent = build_tools_agent(model=model)
        result = agent.invoke(
            {"messages": [HumanMessage(content=text)]},
            config={"recursion_limit": recursion_limit},
        )
        messages: list[BaseMessage] = list(result.get("messages") or [])
        tools_called = _tool_names_from_messages(messages)
        final = ""
        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and msg.content and not getattr(msg, "tool_calls", None):
                final = msg.content if isinstance(msg.content, str) else str(msg.content)
                break
            if isinstance(msg, AIMessage) and msg.content and getattr(msg, "tool_calls", None) == []:
                final = msg.content if isinstance(msg.content, str) else str(msg.content)
                break
        if not final and messages:
            last = messages[-1]
            final = getattr(last, "content", "") or str(last)

        stage.detail = f"tools={tools_called or ['(none)']}"
        return {
            "final_text": final,
            "tools_called": tools_called,
            "message_count": len(messages),
            "model": os.getenv("OLLAMA_MODEL", "llama3.2"),
            "agent": "careerpath-tools-agent",
        }


def agent_tool_names() -> list[str]:
    """Canonical Day-5 tool names bound into the agent."""
    return [t.name for t in AGENT_TOOLS]
