import shutil
from pathlib import Path
from unittest.mock import patch

from app.graph.workflow import build_developer_workflow
from app.models.schemas import DeveloperDecision


FIXTURE_WORKSPACE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "developer_project"
)


def make_state(workspace_path: Path):
    return {
        "project_id": "developer-workflow-test",
        "user_request": "Fix the add function so that all calculator tests pass.",
        "workspace_path": str(workspace_path),
        "current_task": "Fix the add function",
        "iteration_count": 0,
        "max_iterations": 10,
        "max_repeated_actions": 2,
        "status": "running",
        "tool_calls": [],
        "implementation_plan": [{
            "task_id": "calculator-fix",
            "description": "Fix and validate the calculator add function.",
            "expected_output": "The calculator tests pass.",
            "status": "pending",
            "observations": [],
        }],
    }


def test_developer_workflow_fixes_project(tmp_path):
    workspace = tmp_path / "developer_project"

    shutil.copytree(FIXTURE_WORKSPACE, workspace)

    workflow = build_developer_workflow()

    decisions = [
        DeveloperDecision(
            action="tool_call",
            reasoning="Read the calculator implementation.",
            tool_call={
                "tool_name": "read_file",
                "arguments": {
                    "workspace_path": str(workspace),
                    "relative_path": "calculator.py",
                },
            },
        ),
        DeveloperDecision(
            action="tool_call",
            reasoning="Replace subtraction with addition.",
            tool_call={
                "tool_name": "edit_file",
                "arguments": {
                    "workspace_path": str(workspace),
                    "relative_path": "calculator.py",
                    "old_text": "return a - b",
                    "new_text": "return a + b",
                },
            },
        ),
        DeveloperDecision(
            action="tool_call",
            reasoning="Run the tests to validate the fix.",
            tool_call={
                "tool_name": "run_tests",
                "arguments": {
                    "workspace_path": str(workspace),
                },
            },
        ),
        DeveloperDecision(
            action="complete",
            reasoning="All tests pass after the fix.",
            message="The add function was fixed and all tests pass.",
            task_updates=[{
                "task_id": "calculator-fix",
                "status": "completed",
                "observation": "The test command passed after the fix.",
            }],
        ),
    ]

    class FakeAgent:
        calls = 0

        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            decision = decisions[FakeAgent.calls]
            FakeAgent.calls += 1
            return decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
    ):
        result = workflow.invoke(make_state(workspace))

    assert result["last_decision"]["action"] == "complete"
    assert result["iteration_count"] == 4

    assert len(result["tool_calls"]) == 3

    assert result["tool_calls"][0]["tool_name"] == "read_file"
    assert result["tool_calls"][1]["tool_name"] == "edit_file"
    assert result["tool_calls"][2]["tool_name"] == "run_tests"

    test_result = result["last_observation"]["result"]["data"]

    assert test_result["status"] == "passed"
    assert test_result["failed"] == 0
    assert test_result["passed"] == 2

    calculator = (workspace / "calculator.py").read_text()

    assert "return a + b" in calculator
