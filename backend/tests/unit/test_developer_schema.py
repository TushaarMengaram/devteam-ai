import pytest
from pydantic import ValidationError

from app.models.schemas import DeveloperDecision


def test_tool_call_decision():
    decision = DeveloperDecision(
        action="tool_call",
        reasoning="I need to inspect the repository.",
        tool_call={
            "tool_name": "list_files",
            "arguments": {},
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