from collections.abc import Callable
from typing import Any

from app.tools.filesystem import (
    edit_file,
    list_files,
    read_file,
    search_files,
    write_file,
)
from app.tools.git import git_diff
from app.tools.terminal import run_command
from app.tools.testing import run_tests


ToolFunction = Callable[..., dict[str, Any]]


TOOLS: dict[str, ToolFunction] = {
    "list_files": list_files,
    "read_file": read_file,
    "search_files": search_files,
    "write_file": write_file,
    "edit_file": edit_file,
    "run_command": run_command,
    "run_tests": run_tests,
    "git_diff": git_diff,
}


def get_tool(tool_name: str) -> ToolFunction | None:
    """Return a registered tool by name."""

    return TOOLS.get(tool_name)


def list_tool_names() -> list[str]:
    """Return the names of all registered tools."""

    return list(TOOLS.keys())