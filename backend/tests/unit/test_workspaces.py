from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.workspaces import (
    WorkspaceUnavailableError,
    create_project_workspace,
    get_project_workspace,
)
from app.tools.common import WorkspaceSecurityError


def test_project_workspaces_are_created_under_configured_root(tmp_path, monkeypatch):
    root = tmp_path / "projects"
    monkeypatch.setenv("PROJECT_WORKSPACE_ROOT", str(root))
    project_id = uuid4()

    workspace = create_project_workspace(project_id)

    project = SimpleNamespace(project_id=project_id, workspace_path=str(project_id))
    assert workspace == root / str(project_id)
    assert workspace.is_dir()
    assert get_project_workspace(project) == workspace


def test_project_workspace_rejects_tampered_assignment(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECT_WORKSPACE_ROOT", str(tmp_path / "projects"))
    project = SimpleNamespace(project_id=uuid4(), workspace_path="../outside")

    with pytest.raises(WorkspaceSecurityError, match="assignment is invalid"):
        get_project_workspace(project)


def test_project_workspace_reports_missing_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECT_WORKSPACE_ROOT", str(tmp_path / "projects"))
    project_id = uuid4()
    project = SimpleNamespace(project_id=project_id, workspace_path=str(project_id))

    with pytest.raises(WorkspaceUnavailableError, match="workspace is missing"):
        get_project_workspace(project)
