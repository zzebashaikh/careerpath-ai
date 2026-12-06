"""Day 5 compliance: LangChain agent actually calls catalog tools."""

from __future__ import annotations

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from src import catalog_cache
from src.agents.langchain_tools_agent import (
    REQUIRED_TOOL_NAMES,
    agent_tool_names,
    build_tools_agent,
    run_career_tools_agent,
)
from src.tools import AGENT_TOOLS


def setup_module():
    catalog_cache.reset_cache()
    catalog_cache.warm_from_local()


class ScriptedToolModel(BaseChatModel):
    """Chat model that emits one tool call, then a final answer."""

    calls: int = 0
    tool_name: str = "role_lookup"
    tool_args: dict[str, Any] = {"role_id_or_name": "data_scientist"}

    @property
    def _llm_type(self) -> str:
        return "scripted-tool"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls += 1
        if self.calls == 1:
            msg = AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": self.tool_name,
                        "args": dict(self.tool_args),
                        "id": "call_scripted_1",
                        "type": "tool_call",
                    }
                ],
            )
        else:
            msg = AIMessage(content=f"Used tool {self.tool_name}. Advisory only.")
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def bind_tools(self, tools, **kwargs):
        return self


def test_agent_tools_export_covers_day5_surface():
    names = set(agent_tool_names())
    assert REQUIRED_TOOL_NAMES <= names
    assert len(AGENT_TOOLS) >= 5


def test_each_day5_tool_invokes_without_agent():
    """Tools are real LangChain StructuredTools with working invoke()."""
    out = AGENT_TOOLS[0].invoke({"role_id_or_name": "data_analyst"})
    assert "data_analyst" in out or "Data Analyst" in out

    gap = next(t for t in AGENT_TOOLS if t.name == "skill_gap_analysis")
    gap_out = gap.invoke({"current_skill_ids": "excel,sql", "role_id": "data_analyst"})
    assert "skill_id" in gap_out

    search = next(t for t in AGENT_TOOLS if t.name == "course_search")
    search_out = search.invoke({"query": "python"})
    assert "COURSERA" in search_out

    prereq = next(t for t in AGENT_TOOLS if t.name == "prerequisite_resolver")
    prereq_out = prereq.invoke({"catalog_ids_csv": "COURSERA-PANDAS-101"})
    assert "COURSERA-PY-101" in prereq_out or "COURSERA-PANDAS-101" in prereq_out

    seq = next(t for t in AGENT_TOOLS if t.name == "course_sequencer")
    seq_out = seq.invoke({"gap_skill_ids": "python,sql", "hours_per_week": 8.0})
    assert "sequenced_courses" in seq_out or "catalog_id" in seq_out


def test_tools_agent_loop_calls_role_lookup():
    model = ScriptedToolModel(
        tool_name="role_lookup",
        tool_args={"role_id_or_name": "data_scientist"},
    )
    result = run_career_tools_agent(
        "Look up the data scientist role requirements",
        model=model,
    )
    assert "role_lookup" in result["tools_called"]
    assert result["agent"] == "careerpath-tools-agent"
    assert "Advisory" in result["final_text"] or result["final_text"]


def test_tools_agent_loop_calls_skill_gap_analysis():
    model = ScriptedToolModel(
        tool_name="skill_gap_analysis",
        tool_args={"current_skill_ids": "excel,sql", "role_id": "data_analyst"},
    )
    agent = build_tools_agent(model=model)
    out = agent.invoke(
        {"messages": [HumanMessage(content="Compute skill gaps for excel+sql toward data analyst")]}
    )
    tool_names = [
        m.name
        for m in out["messages"]
        if type(m).__name__ == "ToolMessage" and getattr(m, "name", None)
    ]
    assert "skill_gap_analysis" in tool_names


def test_tools_agent_loop_calls_prerequisite_resolver():
    model = ScriptedToolModel(
        tool_name="prerequisite_resolver",
        tool_args={"catalog_ids_csv": "COURSERA-ML-101"},
    )
    result = run_career_tools_agent(
        "Resolve prerequisites for COURSERA-ML-101",
        model=model,
    )
    assert "prerequisite_resolver" in result["tools_called"]
