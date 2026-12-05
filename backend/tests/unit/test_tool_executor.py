import pytest

from app.agents.tool_executor import (
    ToolExecutionError,
    execute_tool,
)


def test_execute_registered_tool(tmp_path):
    result = execute_tool(
        "list_files",
        {
            "workspace_path": str(tmp_path),
        },
    )

    assert result["success"] is True
    assert result["tool_name"] == "list_files"


def test_unknown_tool_rejected():
    with pytest.raises(ToolExecutionError):
        execute_tool(
            "delete_everything",
            {},
        )


def test_invalid_tool_arguments_rejected(tmp_path):
    with pytest.raises(ToolExecutionError):
        execute_tool(
            "list_files",
            {
                "invalid_argument": "value",
            },
        )