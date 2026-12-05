from pathlib import Path
from typing import Any

class WorkspaceSecurityError(Exception):
    """Raised when a path escapes the project workspace."""


def resolve_workspace_path(
    workspace_path: str,
    requested_path: str = ".",
) -> Path:
    """
    Resolve a requested path and ensure it remains inside
    the configured project workspace.
    """

    workspace = Path(workspace_path).resolve()

    requested = Path(requested_path)

    if requested.is_absolute():
        candidate = requested.resolve()
    else:
        candidate = (workspace / requested).resolve()

    try:
        candidate.relative_to(workspace)
    except ValueError as exc:
        raise WorkspaceSecurityError(
            f"Path '{requested_path}' is outside the workspace."
        ) from exc

    return candidate

from typing import Any


def tool_success(
    tool_name: str,
    data: Any = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "success": True,
        "tool_name": tool_name,
        "data": data,
        "error": None,
        "metadata": metadata or {},
    }


def tool_failure(
    tool_name: str,
    error: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "success": False,
        "tool_name": tool_name,
        "data": None,
        "error": error,
        "metadata": metadata or {},
    }