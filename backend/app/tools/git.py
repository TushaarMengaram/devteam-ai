import subprocess

from app.tools.common import (
    resolve_workspace_path,
    tool_failure,
    tool_success,
)


def git_diff(
    workspace_path: str,
) -> dict:
    """
    Return the current uncommitted Git diff for the workspace.
    """

    try:
        workspace = resolve_workspace_path(
            workspace_path,
            ".",
        )

        result = subprocess.run(
            ["git", "diff", "--no-ext-diff"],
            cwd=workspace,
            capture_output=True,
            text=True,
            timeout=30,
            shell=False,
        )

        if result.returncode != 0:
            return tool_failure(
                "git_diff",
                result.stderr.strip()
                or "Git diff failed.",
                metadata={
                    "return_code": result.returncode,
                },
            )

        return tool_success(
            "git_diff",
            data={
                "diff": result.stdout,
                "has_changes": bool(result.stdout.strip()),
            },
        )

    except subprocess.TimeoutExpired:
        return tool_failure(
            "git_diff",
            "Git diff timed out after 30 seconds.",
        )

    except FileNotFoundError:
        return tool_failure(
            "git_diff",
            "Git executable was not found.",
        )

    except Exception as exc:
        return tool_failure(
            "git_diff",
            str(exc),
        )