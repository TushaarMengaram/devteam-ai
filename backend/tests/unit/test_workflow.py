from unittest.mock import patch

from app.graph.workflow import build_developer_workflow
from app.models.schemas import DeveloperDecision


def make_state():
    return {
        "project_id": "test-project",
        "user_request": "Build a todo application.",
        "workspace_path": "tests/fixtures/workspace",
        "current_task": "Implement todo functionality.",
        "iteration_count": 0,
        "qa_retry_count": 0,
        "max_iterations": 3,
        "status": "running",
        "tool_calls": [],
    }


def test_tool_call_loops_back_to_developer():
    workflow = build_developer_workflow()

    decisions = [
        DeveloperDecision(
            action="tool_call",
            reasoning="Inspect the workspace first.",
            tool_call={
                "tool_name": "list_files",
                "arguments": {
                    "workspace_path": "tests/fixtures/workspace"
                },
            },
        ),
        DeveloperDecision(
            action="complete",
            reasoning="Task is complete.",
            message="Done.",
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
        result = workflow.invoke(make_state())

    assert result["iteration_count"] == 2
    assert len(result["tool_calls"]) == 1
    assert result["tool_calls"][0]["tool_name"] == "list_files"
    assert result["last_decision"]["action"] == "complete"


def test_complete_ends_workflow():
    workflow = build_developer_workflow()

    decision = DeveloperDecision(
        action="complete",
        reasoning="Nothing else is required.",
        message="Completed.",
    )

    class FakeAgent:
        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            return decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
    ):
        result = workflow.invoke(make_state())

    assert result["iteration_count"] == 1
    assert result["last_decision"]["action"] == "complete"


def test_fail_ends_workflow():
    workflow = build_developer_workflow()

    decision = DeveloperDecision(
        action="fail",
        reasoning="The task cannot be completed.",
        message="Unable to complete.",
    )

    class FakeAgent:
        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            return decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
    ):
        result = workflow.invoke(make_state())

    assert result["iteration_count"] == 1
    assert result["last_decision"]["action"] == "fail"


def test_max_iterations_stops_tool_loop():
    workflow = build_developer_workflow()

    state = make_state()
    state["max_iterations"] = 1

    decision = DeveloperDecision(
        action="tool_call",
        reasoning="Inspect workspace.",
        tool_call={
            "tool_name": "list_files",
            "arguments": {
                "workspace_path": "tests/fixtures/workspace"
            },
        },
    )

    class FakeAgent:
        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            return decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
    ):
        result = workflow.invoke(state)

    assert result["iteration_count"] == 1
    assert result["last_error"] == "Maximum iteration limit reached."


def test_tool_failure_becomes_observation():
    workflow = build_developer_workflow()

    decisions = [
        DeveloperDecision(
            action="tool_call",
            reasoning="Try an invalid tool.",
            tool_call={
                "tool_name": "does_not_exist",
                "arguments": {},
            },
        ),
        DeveloperDecision(
            action="complete",
            reasoning="Handled the failure.",
            message="Completed.",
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
        result = workflow.invoke(make_state())

    assert result["last_observation"]["success"] is False
    assert "Unknown tool" in result["last_observation"]["error"]
    assert len(result["tool_calls"]) == 0
    assert result["last_decision"]["action"] == "complete"
