from pathlib import Path

from app.tools.terminal import run_command


def test_run_python_command(tmp_path: Path):
    result = run_command(
        str(tmp_path),
        [
            "python",
            "-c",
            "print('hello')",
        ],
    )

    assert result["success"] is True
    assert result["tool_name"] == "run_command"

    assert result["data"]["return_code"] == 0
    assert "hello" in result["data"]["stdout"]

def test_rejects_disallowed_executable(tmp_path: Path):
    result = run_command(
        str(tmp_path),
        [
            "powershell",
            "-Command",
            "Write-Host hello",
        ],
    )

    assert result["success"] is False
    assert "not allowed" in result["error"]

def test_rejects_empty_command(tmp_path: Path):
    result = run_command(
        str(tmp_path),
        [],
    )

    assert result["success"] is False

def test_command_timeout(tmp_path: Path):
    result = run_command(
        str(tmp_path),
        [
            "python",
            "-c",
            "import time; time.sleep(5)",
        ],
        timeout=1,
    )

    assert result["success"] is False
    assert "timed out" in result["error"]