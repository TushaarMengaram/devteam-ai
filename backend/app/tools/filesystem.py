from pathlib import Path

from app.tools.common import (
    resolve_workspace_path,
    tool_failure,
    tool_success,
)


def list_files(
    workspace_path: str,
    relative_path: str = ".",
) -> dict:
    """
    List files and directories inside the project workspace.
    """

    try:
        target = resolve_workspace_path(
            workspace_path,
            relative_path,
        )

        if not target.exists():
            return tool_failure(
                "list_files",
                f"Path does not exist: {relative_path}",
            )

        if not target.is_dir():
            return tool_failure(
                "list_files",
                f"Path is not a directory: {relative_path}",
            )

        entries = []

        for entry in sorted(target.iterdir()):
            entries.append(
                {
                    "name": entry.name,
                    "type": "directory" if entry.is_dir() else "file",
                }
            )

        return tool_success(
            "list_files",
            data={
                "path": relative_path,
                "entries": entries,
            },
        )

    except Exception as exc:
        return tool_failure(
            "list_files",
            str(exc),
        )

def read_file(
    workspace_path: str,
    relative_path: str,
    start_line: int = 1,
    max_lines: int = 200,
) -> dict:
    """
    Read a bounded section of a file inside the project workspace.
    """

    try:
        if start_line < 1:
            return tool_failure(
                "read_file",
                "start_line must be greater than or equal to 1.",
            )

        if max_lines < 1:
            return tool_failure(
                "read_file",
                "max_lines must be greater than or equal to 1.",
            )

        target = resolve_workspace_path(
            workspace_path,
            relative_path,
        )

        if not target.exists():
            return tool_failure(
                "read_file",
                f"File does not exist: {relative_path}",
            )

        if not target.is_file():
            return tool_failure(
                "read_file",
                f"Path is not a file: {relative_path}",
            )

        lines = target.read_text(
            encoding="utf-8"
        ).splitlines()

        start_index = start_line - 1
        selected_lines = lines[
            start_index:start_index + max_lines
        ]

        end_line = (
            start_line + len(selected_lines) - 1
        )

        return tool_success(
            "read_file",
            data={
                "path": relative_path,
                "start_line": start_line,
                "end_line": end_line,
                "total_lines": len(lines),
                "content": "\n".join(selected_lines),
            },
        )

    except UnicodeDecodeError:
        return tool_failure(
            "read_file",
            f"File is not valid UTF-8 text: {relative_path}",
        )

    except Exception as exc:
        return tool_failure(
            "read_file",
            str(exc),
        )

def search_files(
    workspace_path: str,
    query: str,
    relative_path: str = ".",
    max_results: int = 50,
) -> dict:
    """
    Search text files inside the workspace for a literal query.

    Returns matching file paths, line numbers, and matching lines.
    """

    try:
        if not query.strip():
            return tool_failure(
                "search_files",
                "Search query cannot be empty.",
            )

        if max_results < 1:
            return tool_failure(
                "search_files",
                "max_results must be greater than or equal to 1.",
            )

        search_root = resolve_workspace_path(
            workspace_path,
            relative_path,
        )

        if not search_root.exists():
            return tool_failure(
                "search_files",
                f"Path does not exist: {relative_path}",
            )

        if not search_root.is_dir():
            return tool_failure(
                "search_files",
                f"Path is not a directory: {relative_path}",
            )

        results = []

        for file_path in sorted(search_root.rglob("*")):
            if not file_path.is_file():
                continue

            try:
                content = file_path.read_text(
                    encoding="utf-8"
                )
            except (UnicodeDecodeError, OSError):
                continue

            for line_number, line in enumerate(
                content.splitlines(),
                start=1,
            ):
                if query in line:
                    results.append(
                        {
                            "path": str(
                                file_path.relative_to(
                                    Path(workspace_path).resolve()
                                )
                            ),
                            "line_number": line_number,
                            "line": line.strip(),
                        }
                    )

                    if len(results) >= max_results:
                        return tool_success(
                            "search_files",
                            data={
                                "query": query,
                                "results": results,
                                "truncated": True,
                            },
                        )

        return tool_success(
            "search_files",
            data={
                "query": query,
                "results": results,
                "truncated": False,
            },
        )

    except Exception as exc:
        return tool_failure(
            "search_files",
            str(exc),
        )

def write_file(
    workspace_path: str,
    relative_path: str,
    content: str,
) -> dict:
    """
    Create or replace a text file inside the project workspace.
    """

    try:
        target = resolve_workspace_path(
            workspace_path,
            relative_path,
        )

        if target.exists() and target.is_dir():
            return tool_failure(
                "write_file",
                f"Path is a directory: {relative_path}",
            )

        if target.is_file() and target.read_text(encoding="utf-8") == content:
            return tool_success(
                "write_file",
                data={
                    "path": relative_path,
                    "bytes_written": 0,
                    "unchanged": True,
                },
            )

        target.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        target.write_text(
            content,
            encoding="utf-8",
        )

        return tool_success(
            "write_file",
            data={
                "path": relative_path,
                "bytes_written": len(
                    content.encode("utf-8")
                ),
                "unchanged": False,
            },
        )

    except Exception as exc:
        return tool_failure(
            "write_file",
            str(exc),
        )

def edit_file(
    workspace_path: str,
    relative_path: str,
    old_text: str,
    new_text: str,
) -> dict:
    """
    Replace exactly one occurrence of old_text in an existing file.
    """

    try:
        target = resolve_workspace_path(
            workspace_path,
            relative_path,
        )

        if not target.exists():
            return tool_failure(
                "edit_file",
                f"File does not exist: {relative_path}",
            )

        if not target.is_file():
            return tool_failure(
                "edit_file",
                f"Path is not a file: {relative_path}",
            )

        content = target.read_text(
            encoding="utf-8"
        )

        occurrence_count = content.count(old_text)

        if occurrence_count == 0:
            return tool_failure(
                "edit_file",
                "The specified old_text was not found.",
            )

        if occurrence_count > 1:
            return tool_failure(
                "edit_file",
                (
                    "The specified old_text occurs "
                    f"{occurrence_count} times. "
                    "Edit was rejected because the "
                    "target is ambiguous."
                ),
            )

        updated_content = content.replace(
            old_text,
            new_text,
            1,
        )

        target.write_text(
            updated_content,
            encoding="utf-8",
        )

        return tool_success(
            "edit_file",
            data={
                "path": relative_path,
                "replacements": 1,
            },
        )

    except UnicodeDecodeError:
        return tool_failure(
            "edit_file",
            f"File is not valid UTF-8 text: {relative_path}",
        )

    except Exception as exc:
        return tool_failure(
            "edit_file",
            str(exc),
        )
