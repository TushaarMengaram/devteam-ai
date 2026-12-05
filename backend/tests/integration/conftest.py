import pytest


@pytest.fixture
def project_workspace_root(tmp_path, monkeypatch):
    root = tmp_path / "project-workspaces"
    monkeypatch.setenv("PROJECT_WORKSPACE_ROOT", str(root))
    return root
