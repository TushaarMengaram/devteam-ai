from pathlib import Path
import pytest

from app.tools.common import (
    WorkspaceSecurityError,
    resolve_workspace_path,
)


def test_valid_workspace_path(tmp_path: Path):
    result = resolve_workspace_path(
        str(tmp_path),
        "src/app.py",
    )

    assert result == (tmp_path / "src/app.py").resolve()


def test_current_workspace_is_allowed(tmp_path: Path):
    result = resolve_workspace_path(
        str(tmp_path),
        ".",
    )

    assert result == tmp_path.resolve()


def test_path_traversal_is_rejected(tmp_path: Path):
    with pytest.raises(WorkspaceSecurityError):
        resolve_workspace_path(
            str(tmp_path),
            "../../outside.txt",
        )


def test_absolute_path_outside_workspace_is_rejected(tmp_path: Path):
    outside_path = Path(tmp_path.anchor) / "outside.txt"

    with pytest.raises(WorkspaceSecurityError):
        resolve_workspace_path(
            str(tmp_path),
            str(outside_path),
        )