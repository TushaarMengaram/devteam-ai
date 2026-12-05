from pathlib import Path

from app.tools.testing import run_tests


def test_run_tests_success(tmp_path: Path):
    (tmp_path / "test_example.py").write_text(
        """
def test_add():
    assert 1 + 1 == 2
""",
        encoding="utf-8",
    )

    result = run_tests(str(tmp_path))

    assert result["success"] is True
    assert result["tool_name"] == "run_tests"

    data = result["data"]

    assert data["status"] == "passed"
    assert data["passed"] == 1
    assert data["failed"] == 0
    assert data["return_code"] == 0

def test_run_tests_failure(tmp_path: Path):
    (tmp_path / "test_example.py").write_text(
        """
def test_failure():
    assert 1 == 2
""",
        encoding="utf-8",
    )

    result = run_tests(str(tmp_path))

    assert result["success"] is True

    data = result["data"]

    assert data["status"] == "failed"
    assert data["failed"] == 1
    assert data["return_code"] != 0

def test_run_tests_no_tests(tmp_path: Path):
    result = run_tests(str(tmp_path))

    assert result["success"] is True

    data = result["data"]

    assert data["status"] == "failed"
    assert data["total"] == 0