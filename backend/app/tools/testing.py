import re

from app.tools.common import tool_failure, tool_success
from app.tools.terminal import run_command


def run_tests(
    workspace_path: str,
    test_command: list[str] | None = None,
    timeout: int = 60,
) -> dict:
    """
    Run the project's test suite and return structured test results.
    """

    command = test_command or ["pytest", "-q"]

    result = run_command(
        workspace_path=workspace_path,
        command=command,
        timeout=timeout,
    )

    if not result["success"]:
        return result

    data = result["data"]

    stdout = data["stdout"]
    stderr = data["stderr"]
    return_code = data["return_code"]

    passed = 0
    failed = 0
    skipped = 0
    total = 0

    passed_match = re.search(
        r"(\d+)\s+passed",
        stdout,
    )

    failed_match = re.search(
        r"(\d+)\s+failed",
        stdout,
    )

    skipped_match = re.search(
        r"(\d+)\s+skipped",
        stdout,
    )

    if passed_match:
        passed = int(passed_match.group(1))

    if failed_match:
        failed = int(failed_match.group(1))

    if skipped_match:
        skipped = int(skipped_match.group(1))

    total = passed + failed + skipped

    status = "passed" if return_code == 0 else "failed"

    return tool_success(
        "run_tests",
        data={
            "status": status,
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "return_code": return_code,
            "stdout": stdout,
            "stderr": stderr,
            "failures": (
                "\n".join(part for part in (stdout, stderr) if part).strip()
                if return_code != 0
                else ""
            ),
        },
    )
