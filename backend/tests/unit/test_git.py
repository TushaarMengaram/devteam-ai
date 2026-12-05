from pathlib import Path
import subprocess

from app.tools.git import git_diff


def initialize_git_repo(path: Path) -> None:
    subprocess.run(
        ["git", "init"],
        cwd=path,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=path,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=path,
        check=True,
        capture_output=True,
        text=True,
    )


def test_git_diff_detects_changes(tmp_path: Path):
    initialize_git_repo(tmp_path)

    file = tmp_path / "app.py"

    file.write_text(
        "print('hello')\n",
        encoding="utf-8",
    )

    subprocess.run(
        ["git", "add", "app.py"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        ["git", "commit", "-m", "initial commit"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )

    file.write_text(
        "print('hello world')\n",
        encoding="utf-8",
    )

    result = git_diff(str(tmp_path))

    assert result["success"] is True
    assert result["tool_name"] == "git_diff"
    assert result["data"]["has_changes"] is True
    assert "hello world" in result["data"]["diff"]


def test_git_diff_no_changes(tmp_path: Path):
    initialize_git_repo(tmp_path)

    file = tmp_path / "app.py"

    file.write_text(
        "print('hello')\n",
        encoding="utf-8",
    )

    subprocess.run(
        ["git", "add", "app.py"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        ["git", "commit", "-m", "initial commit"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )

    result = git_diff(str(tmp_path))

    assert result["success"] is True
    assert result["data"]["has_changes"] is False
    assert result["data"]["diff"] == ""


def test_git_diff_non_repository(tmp_path: Path):
    result = git_diff(str(tmp_path))

    assert result["success"] is False