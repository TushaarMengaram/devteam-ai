from pathlib import Path

from app.tools.filesystem import list_files
from app.tools.filesystem import read_file
from app.tools.filesystem import (
    list_files,
    read_file,
    search_files,
)
from app.tools.filesystem import (
    list_files,
    read_file,
    search_files,
    write_file,
)
from app.tools.filesystem import (
    edit_file,
    list_files,
    read_file,
    search_files,
    write_file,
)


def test_list_files(tmp_path: Path):
    (tmp_path / "app.py").write_text(
        "print('hello')",
        encoding="utf-8",
    )

    (tmp_path / "src").mkdir()

    result = list_files(str(tmp_path))

    assert result["success"] is True
    assert result["tool_name"] == "list_files"

    names = {
        entry["name"]
        for entry in result["data"]["entries"]
    }

    assert "app.py" in names
    assert "src" in names


def test_list_files_nonexistent_path(tmp_path: Path):
    result = list_files(
        str(tmp_path),
        "does-not-exist",
    )

    assert result["success"] is False
    assert result["tool_name"] == "list_files"


def test_write_file_reports_existing_identical_content_as_unchanged(tmp_path: Path):
    target = tmp_path / "calculator.py"
    content = "def add(a, b):\n    return a + b\n"
    target.write_text(content, encoding="utf-8")

    result = write_file(str(tmp_path), "calculator.py", content)

    assert result["success"] is True
    assert result["data"]["unchanged"] is True
    assert result["data"]["bytes_written"] == 0
    assert target.read_text(encoding="utf-8") == content


def test_list_files_rejects_path_traversal(tmp_path: Path):
    result = list_files(
        str(tmp_path),
        "../../outside",
    )

    assert result["success"] is False
    assert result["tool_name"] == "list_files"

def test_read_file(tmp_path: Path):
    file = tmp_path / "app.py"

    file.write_text(
        "line 1\n"
        "line 2\n"
        "line 3\n"
        "line 4\n"
        "line 5\n",
        encoding="utf-8",
    )

    result = read_file(
        str(tmp_path),
        "app.py",
    )

    assert result["success"] is True
    assert result["tool_name"] == "read_file"
    assert result["data"]["content"] == (
        "line 1\n"
        "line 2\n"
        "line 3\n"
        "line 4\n"
        "line 5"
    )


def test_read_file_bounded(tmp_path: Path):
    file = tmp_path / "app.py"

    file.write_text(
        "line 1\n"
        "line 2\n"
        "line 3\n"
        "line 4\n"
        "line 5\n",
        encoding="utf-8",
    )

    result = read_file(
        str(tmp_path),
        "app.py",
        start_line=2,
        max_lines=2,
    )

    assert result["success"] is True
    assert result["data"]["start_line"] == 2
    assert result["data"]["end_line"] == 3
    assert result["data"]["content"] == "line 2\nline 3"


def test_read_file_nonexistent(tmp_path: Path):
    result = read_file(
        str(tmp_path),
        "missing.py",
    )

    assert result["success"] is False


def test_read_file_rejects_directory(tmp_path: Path):
    (tmp_path / "src").mkdir()

    result = read_file(
        str(tmp_path),
        "src",
    )

    assert result["success"] is False


def test_read_file_rejects_path_traversal(tmp_path: Path):
    result = read_file(
        str(tmp_path),
        "../../outside.txt",
    )

    assert result["success"] is False

def test_search_files(tmp_path: Path):
    (tmp_path / "app.py").write_text(
        "def login():\n"
        "    return True\n",
        encoding="utf-8",
    )

    (tmp_path / "utils.py").write_text(
        "def helper():\n"
        "    return False\n",
        encoding="utf-8",
    )

    result = search_files(
        str(tmp_path),
        "login",
    )

    assert result["success"] is True
    assert result["tool_name"] == "search_files"

    matches = result["data"]["results"]

    assert len(matches) == 1
    assert matches[0]["path"] == "app.py"
    assert matches[0]["line_number"] == 1
    assert "login" in matches[0]["line"]

def test_search_files_rejects_empty_query(tmp_path: Path):
    result = search_files(
        str(tmp_path),
        "   ",
    )

    assert result["success"] is False

def test_search_files_respects_max_results(tmp_path: Path):
    (tmp_path / "app.py").write_text(
        "TODO\n"
        "TODO\n"
        "TODO\n"
        "TODO\n",
        encoding="utf-8",
    )

    result = search_files(
        str(tmp_path),
        "TODO",
        max_results=2,
    )

    assert result["success"] is True
    assert len(result["data"]["results"]) == 2
    assert result["data"]["truncated"] is True

def test_write_file(tmp_path: Path):
    result = write_file(
        str(tmp_path),
        "src/app.py",
        "print('hello')",
    )

    assert result["success"] is True
    assert result["tool_name"] == "write_file"

    created_file = tmp_path / "src" / "app.py"

    assert created_file.exists()
    assert created_file.read_text(
        encoding="utf-8"
    ) == "print('hello')"

def test_write_file_replaces_existing_file(tmp_path: Path):
    file = tmp_path / "app.py"

    file.write_text(
        "old content",
        encoding="utf-8",
    )

    result = write_file(
        str(tmp_path),
        "app.py",
        "new content",
    )

    assert result["success"] is True
    assert file.read_text(
        encoding="utf-8"
    ) == "new content"

def test_write_file_rejects_directory(tmp_path: Path):
    (tmp_path / "src").mkdir()

    result = write_file(
        str(tmp_path),
        "src",
        "some content",
    )

    assert result["success"] is False

def test_write_file_rejects_path_traversal(tmp_path: Path):
    result = write_file(
        str(tmp_path),
        "../../outside.py",
        "malicious content",
    )

    assert result["success"] is False

def test_edit_file(tmp_path: Path):
    file = tmp_path / "app.py"

    file.write_text(
        "def add(a, b):\n"
        "    return a + b\n",
        encoding="utf-8",
    )

    result = edit_file(
        str(tmp_path),
        "app.py",
        "return a + b",
        "return a + b + 1",
    )

    assert result["success"] is True
    assert result["data"]["replacements"] == 1

    assert file.read_text(
        encoding="utf-8"
    ) == (
        "def add(a, b):\n"
        "    return a + b + 1\n"
    )

def test_edit_file_target_not_found(tmp_path: Path):
    file = tmp_path / "app.py"

    file.write_text(
        "return a + b",
        encoding="utf-8",
    )

    result = edit_file(
        str(tmp_path),
        "app.py",
        "return x + y",
        "return x - y",
    )

    assert result["success"] is False

def test_edit_file_rejects_ambiguous_match(tmp_path: Path):
    file = tmp_path / "app.py"

    file.write_text(
        "return a + b\n"
        "return a + b\n",
        encoding="utf-8",
    )

    result = edit_file(
        str(tmp_path),
        "app.py",
        "return a + b",
        "return a - b",
    )

    assert result["success"] is False
    assert "occurs 2 times" in result["error"]

def test_edit_file_nonexistent(tmp_path: Path):
    result = edit_file(
        str(tmp_path),
        "missing.py",
        "old",
        "new",
    )

    assert result["success"] is False

def test_edit_file_rejects_path_traversal(tmp_path: Path):
    result = edit_file(
        str(tmp_path),
        "../../outside.py",
        "old",
        "new",
    )

    assert result["success"] is False
