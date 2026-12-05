from pathlib import Path
import subprocess

from app.tools.common import (
    resolve_workspace_path,
    tool_failure,
    tool_success,
)


ALLOWED_EXECUTABLES = {
    "python",
    "pytest",
}

def run_command(
    workspace_path: str,
    command: list[str],
    timeout: int = 30,
) -> dict:
    """
    Execute an allowlisted command inside the project workspace.

    Commands must be provided as an argument list rather than
    a shell command string.
    """

    try:
        if not command:
            return tool_failure(
                "run_command",
                "Command cannot be empty.",
            )

        if timeout < 1:
            return tool_failure(
                "run_command",
                "Timeout must be greater than or equal to 1 second.",
            )

        executable = Path(command[0]).name.lower()

        if executable.endswith(".exe"):
            executable = executable[:-4]

        if executable not in ALLOWED_EXECUTABLES:
            return tool_failure(
                "run_command",
                f"Executable is not allowed: {command[0]}",
            )

        workspace = resolve_workspace_path(
            workspace_path,
            ".",
        )

        if not workspace.is_dir():
            return tool_failure(
                "run_command",
                f"Workspace does not exist or is not a directory: {workspace}",
            )

        completed = subprocess.run(
            command,
            cwd=workspace,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )

        return tool_success(
            "run_command",
            data={
                "command": command,
                "return_code": completed.returncode,
                "stdout": completed.stdout,
                "stderr": completed.stderr,
            },
        )

    except subprocess.TimeoutExpired as exc:
        return tool_failure(
            "run_command",
            f"Command timed out after {timeout} seconds.",
            metadata={
                "command": command,
                "timeout": timeout,
                "stdout": exc.stdout or "",
                "stderr": exc.stderr or "",
            },
        )

    except FileNotFoundError:
        return tool_failure(
            "run_command",
            f"Executable was not found: {command[0]}",
        )

    except Exception as exc:
        return tool_failure(
            "run_command",
            str(exc),
        )
