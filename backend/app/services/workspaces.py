import os
from pathlib import Path
from uuid import UUID

from app.db.models import Project
from app.llm.config import settings
from app.tools.common import WorkspaceSecurityError, resolve_workspace_path
from app.tools.filesystem import list_files, read_file


class WorkspaceUnavailableError(Exception):
    """The project's assigned workspace cannot be used."""


class WorkspaceFileNotFoundError(Exception):
    """A requested workspace file does not exist."""


def get_workspace_root() -> Path:
    configured_root = os.getenv("PROJECT_WORKSPACE_ROOT") or settings.project_workspace_root
    if configured_root:
        return Path(configured_root).expanduser().resolve()
    repository_root = Path(__file__).resolve().parents[3]
    return (repository_root / "workspace" / "generated_projects").resolve()


def create_project_workspace(project_id: UUID) -> Path:
    root = get_workspace_root()
    root.mkdir(parents=True, exist_ok=True)
    workspace = resolve_workspace_path(str(root), str(project_id))
    workspace.mkdir()
    return workspace


def get_project_workspace(project: Project, *, require_existing: bool = True) -> Path:
    project_id = str(project.project_id)
    if project.workspace_path != project_id:
        raise WorkspaceSecurityError("Project workspace assignment is invalid.")

    root = get_workspace_root()
    workspace = resolve_workspace_path(str(root), project.workspace_path)
    if workspace.parent != root or workspace.name != project_id:
        raise WorkspaceSecurityError("Project workspace is outside its assigned directory.")

    if require_existing:
        if not workspace.exists() or not workspace.is_dir():
            raise WorkspaceUnavailableError("Project workspace is missing.")
        if not os.access(workspace, os.R_OK | os.W_OK):
            raise WorkspaceUnavailableError("Project workspace is not accessible.")

    return workspace


def list_workspace_files(project: Project, relative_path: str = ".") -> dict:
    workspace = get_project_workspace(project)
    result = list_files(str(workspace), relative_path=relative_path)
    if not result["success"]:
        if "outside the workspace" in result["error"]:
            raise WorkspaceSecurityError(result["error"])
        raise WorkspaceUnavailableError(result["error"])
    return result["data"]


def read_workspace_file(
    project: Project,
    relative_path: str,
    *,
    start_line: int = 1,
    max_lines: int = 200,
) -> dict:
    workspace = get_project_workspace(project)
    result = read_file(
        str(workspace),
        relative_path,
        start_line=start_line,
        max_lines=max_lines,
    )
    if result["success"]:
        return result["data"]
    error = result["error"]
    if "outside the workspace" in error:
        raise WorkspaceSecurityError(error)
    if "does not exist" in error:
        raise WorkspaceFileNotFoundError(error)
    raise WorkspaceUnavailableError(error)
