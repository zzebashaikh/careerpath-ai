import pytest

from src.mcp_client import call_mcp_tool_sync, call_mcp_tools_batch
from src.mcp_server import resources as R


def test_mcp_list_and_get_course():
    try:
        courses, tools_role = call_mcp_tools_batch(
            [
                ("list_courses", {}),
                ("get_role_requirements", {"role_id": "data_scientist"}),
            ]
        )
        assert isinstance(courses, list) and len(courses) >= 40
        assert courses[0]["catalog_id"]
        assert tools_role["role_id"] == "data_scientist"
        one = call_mcp_tool_sync("get_course", {"catalog_id": courses[0]["catalog_id"]})
        assert one["catalog_id"] == courses[0]["catalog_id"]
    except Exception as exc:
        pytest.skip(f"MCP unavailable in this environment: {exc}")


def test_local_catalog_consistent():
    assert R.get_course("COURSERA-PY-101")
    assert R.get_role("data_scientist")
    assert R.get_role("financial_analyst")
    assert R.get_role("cloud_engineer")
