from typing import Any

from app.tools.registry import get_tool


class ToolExecutionError(Exception):
    """Raised when a requested tool cannot be executed."""


def execute_tool(
    tool_name: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """
    Execute a registered tool using validated arguments.
    """

    tool = get_tool(tool_name)

    if tool is None:
        raise ToolExecutionError(
            f"Unknown tool: {tool_name}"
        )

    try:
        result = tool(**arguments)
    except TypeError as exc:
        raise ToolExecutionError(
            f"Invalid arguments for tool "
            f"'{tool_name}': {exc}"
        ) from exc

    return result