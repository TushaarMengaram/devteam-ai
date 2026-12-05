from app.tools.registry import (
    get_tool,
    list_tool_names,
)


def test_registered_tools():
    expected_tools = {
        "list_files",
        "read_file",
        "search_files",
        "write_file",
        "edit_file",
        "run_command",
        "run_tests",
        "git_diff",
    }

    assert set(list_tool_names()) == expected_tools


def test_get_registered_tool():
    tool = get_tool("list_files")

    assert tool is not None
    assert tool.__name__ == "list_files"


def test_unknown_tool_is_rejected():
    tool = get_tool("delete_everything")

    assert tool is None