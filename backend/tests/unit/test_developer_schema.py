import pytest
from pydantic import ValidationError

from app.models.schemas import DeveloperDecision


def test_tool_call_decision():
    decision = DeveloperDecision(
        action="tool_call",
        reasoning="I need to inspect the repository.",
        tool_call={
            "tool_name": "list_files",
            "arguments": {"workspace_path": "C:/workspace/project"},
        },
    )

    assert decision.action == "tool_call"
    assert decision.tool_call.tool_name == "list_files"


def test_complete_decision():
    decision = DeveloperDecision(
        action="complete",
        reasoning="The implementation is complete.",
        message="Task completed successfully.",
    )

    assert decision.action == "complete"


def test_needs_clarification_decision():
    decision = DeveloperDecision(
        action="needs_clarification",
        reasoning="The requested behavior is ambiguous.",
        message="Which output format should the calculator use?",
    )

    assert decision.action == "needs_clarification"
    assert decision.tool_call is None


def test_fail_decision():
    decision = DeveloperDecision(
        action="fail",
        reasoning="The task cannot be completed safely.",
        message="Unable to continue.",
    )

    assert decision.action == "fail"


def test_invalid_action_rejected():
    with pytest.raises(ValidationError):
        DeveloperDecision(
            action="do_something",
            reasoning="Invalid action.",
        )


@pytest.mark.parametrize("include_tool_call", [False, True])
def test_tool_call_action_requires_non_null_tool_call(include_tool_call):
    payload = {
        "action": "tool_call",
        "reasoning": "Inspect the workspace.",
    }
    if include_tool_call:
        payload["tool_call"] = None

    with pytest.raises(ValidationError, match="tool_call"):
        DeveloperDecision.model_validate(payload)


def test_tool_call_requires_registered_tool_and_required_arguments():
    valid = DeveloperDecision(
        action="tool_call",
        reasoning="List the project files.",
        tool_call={
            "tool_name": "list_files",
            "arguments": {"workspace_path": "C:/workspace/project"},
        },
    )
    assert valid.tool_call.tool_name == "list_files"

    with pytest.raises(ValidationError, match="Unknown tool"):
        DeveloperDecision(
            action="tool_call",
            reasoning="Request an unregistered action.",
            tool_call={"tool_name": "delete_everything", "arguments": {}},
        )

    with pytest.raises(ValidationError, match="workspace_path"):
        DeveloperDecision(
            action="tool_call",
            reasoning="List files without the workspace.",
            tool_call={"tool_name": "list_files", "arguments": {}},
        )


def test_tool_call_arguments_reject_unknown_fields_and_invalid_types():
    with pytest.raises(ValidationError, match="unsupported fields"):
        DeveloperDecision(
            action="tool_call",
            reasoning="Use only the list_files arguments.",
            tool_call={
                "tool_name": "list_files",
                "arguments": {"workspace_path": "C:/workspace/project", "bogus": True},
            },
        )

    with pytest.raises(ValidationError, match="arguments.workspace_path"):
        DeveloperDecision(
            action="tool_call",
            reasoning="Pass a valid workspace path.",
            tool_call={"tool_name": "list_files", "arguments": {"workspace_path": 12}},
        )


@pytest.mark.parametrize("action", ["complete", "needs_clarification", "fail"])
def test_non_tool_actions_reject_tool_call(action):
    with pytest.raises(ValidationError, match="must be null"):
        DeveloperDecision(
            action=action,
            reasoning="This decision does not dispatch a tool.",
            tool_call={
                "tool_name": "list_files",
                "arguments": {"workspace_path": "C:/workspace/project"},
            },
        )
