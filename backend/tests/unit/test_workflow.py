from unittest.mock import patch

from app.agents.tool_executor import ToolExecutionError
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
        "max_repeated_actions": 2,
        "status": "running",
        "tool_calls": [],
        "implementation_plan": [
            {
                "task_id": "implementation",
                "description": "Implement the requested functionality.",
                "related_requirement": None,
                "expected_output": "Working implementation.",
                "status": "pending",
                "observations": [],
            }
        ],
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
            task_updates=[{
                "task_id": "implementation",
                "status": "completed",
                "observation": "Implementation verified.",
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
        task_updates=[{
            "task_id": "implementation",
            "status": "completed",
            "observation": "No implementation changes were needed.",
        }],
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


def test_needs_clarification_ends_workflow_with_actionable_error():
    workflow = build_developer_workflow()
    decision = DeveloperDecision(
        action="needs_clarification",
        reasoning="The requested calculation format is unspecified.",
        message="Should the calculator accept integers or decimals?",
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

    assert result["status"] == "failed"
    assert result["last_error"] == "Should the calculator accept integers or decimals?"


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
        patch("app.graph.nodes.execute_tool") as execute,
    ):
        result = workflow.invoke(state)

    assert result["iteration_count"] == 1
    assert result["last_error"] == "Maximum iteration limit reached."
    assert result["tool_calls"] == []
    execute.assert_not_called()


def test_tool_failure_becomes_observation():
    workflow = build_developer_workflow()

    decisions = [
        DeveloperDecision(
            action="tool_call",
            reasoning="List files; the tool may report an availability issue.",
            tool_call={
                "tool_name": "list_files",
                "arguments": {"workspace_path": "tests/fixtures/workspace"},
            },
        ),
        DeveloperDecision(
            action="complete",
            reasoning="Handled the failure.",
            message="Completed.",
            task_updates=[{
                "task_id": "implementation",
                "status": "completed",
                "observation": "Handled the tool failure.",
            }],
        ),
    ]

    class FakeAgent:
        calls = 0
        observations = []

        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            FakeAgent.observations.append(kwargs.get("previous_observation", ""))
            decision = decisions[FakeAgent.calls]
            FakeAgent.calls += 1
            return decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
        patch(
            "app.graph.nodes.execute_tool",
            side_effect=ToolExecutionError("Workspace is temporarily unavailable."),
        ),
    ):
        result = workflow.invoke(make_state())

    assert result["last_observation"]["success"] is False
    assert "Workspace is temporarily unavailable" in result["last_observation"]["error"]
    assert (
        "Workspace is temporarily unavailable"
        in FakeAgent.observations[1]["tool_observation"]["error"]
    )
    assert len(result["tool_calls"]) == 1
    assert result["tool_calls"][0]["result"]["success"] is False
    assert result["last_decision"]["action"] == "complete"


def test_repeated_equivalent_write_calls_are_rejected_before_global_limit():
    workflow = build_developer_workflow()
    arguments = {
        "workspace_path": "tests/fixtures/workspace",
        "relative_path": "calculator.py",
        "content": "def add(a, b): return a + b\n",
    }
    decisions = [
        DeveloperDecision(
            action="tool_call",
            reasoning="Write the implementation.",
            task_id="implementation",
            tool_call={"tool_name": "write_file", "arguments": arguments},
        ),
        DeveloperDecision(
            action="tool_call",
            reasoning="Repeat the same write with reordered argument keys.",
            task_id="implementation",
            tool_call={
                "tool_name": "write_file",
                "arguments": dict(reversed(list(arguments.items()))),
            },
        ),
        DeveloperDecision(
            action="tool_call",
            reasoning="Request the same write again.",
            task_id="implementation",
            tool_call={"tool_name": "write_file", "arguments": arguments},
        ),
    ]

    class FakeAgent:
        calls = 0

        def __init__(self, _llm):
            pass

        def decide(self, **_kwargs):
            decision = decisions[FakeAgent.calls]
            FakeAgent.calls += 1
            return decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
        patch(
            "app.graph.nodes.execute_tool",
            return_value={"success": True, "data": {"unchanged": False}},
        ) as execute,
    ):
        state = make_state()
        state["max_iterations"] = 10
        result = workflow.invoke(state)

    assert result["status"] == "terminated"
    assert result["termination_reason"] == "repeated_action_detected"
    assert result["iteration_count"] == 3
    assert execute.call_count == 1
    assert result["tool_calls"][1]["duplicate"] is True
    assert result["tool_calls"][2]["executed"] is False
    assert "Redundant tool action rejected" in result["last_observation"]["error"]


def test_write_with_changed_content_is_allowed():
    workflow = build_developer_workflow()
    first = {
        "workspace_path": "tests/fixtures/workspace",
        "relative_path": "calculator.py",
        "content": "def add(a, b): return a + b\n",
    }
    second = {**first, "content": "def add(a, b):\n    return a + b\n"}
    decisions = [
        DeveloperDecision(
            action="tool_call",
            reasoning="Write initial source.",
            task_id="implementation",
            tool_call={"tool_name": "write_file", "arguments": first},
        ),
        DeveloperDecision(
            action="tool_call",
            reasoning="Improve the content with formatting.",
            task_id="implementation",
            tool_call={"tool_name": "write_file", "arguments": second},
        ),
        DeveloperDecision(
            action="complete",
            reasoning="The implementation task is complete.",
            task_updates=[{
                "task_id": "implementation",
                "status": "completed",
                "observation": "The changed source content is present.",
            }],
        ),
    ]

    class FakeAgent:
        calls = 0

        def __init__(self, _llm):
            pass

        def decide(self, **_kwargs):
            decision = decisions[FakeAgent.calls]
            FakeAgent.calls += 1
            return decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
        patch(
            "app.graph.nodes.execute_tool",
            return_value={"success": True, "data": {"unchanged": False}},
        ) as execute,
    ):
        result = workflow.invoke(make_state())

    assert result["status"] == "completed"
    assert execute.call_count == 2
    assert [call["arguments"]["content"] for call in result["tool_calls"]] == [
        first["content"], second["content"]
    ]


def test_failed_tool_action_can_be_retried_once_with_same_arguments():
    workflow = build_developer_workflow()
    tool = {
        "tool_name": "list_files",
        "arguments": {"workspace_path": "tests/fixtures/workspace"},
    }
    decisions = [
        DeveloperDecision(action="tool_call", reasoning="Inspect the workspace.", tool_call=tool),
        DeveloperDecision(action="tool_call", reasoning="Retry after the transient failure.", tool_call=tool),
        DeveloperDecision(
            action="complete",
            reasoning="The tool retry succeeded and the task is complete.",
            task_updates=[{
                "task_id": "implementation",
                "status": "completed",
                "observation": "The workspace was inspected after a successful retry.",
            }],
        ),
    ]

    class FakeAgent:
        calls = 0

        def __init__(self, _llm):
            pass

        def decide(self, **_kwargs):
            decision = decisions[FakeAgent.calls]
            FakeAgent.calls += 1
            return decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
        patch(
            "app.graph.nodes.execute_tool",
            side_effect=[
                ToolExecutionError("Temporary workspace lock."),
                {"success": True, "data": {"entries": []}},
            ],
        ) as execute,
    ):
        result = workflow.invoke(make_state())

    assert result["status"] == "completed"
    assert execute.call_count == 2
    assert result["tool_calls"][0]["result"]["success"] is False
    assert result["tool_calls"][1]["result"]["success"] is True


def test_complete_with_pending_plan_task_returns_to_developer():
    workflow = build_developer_workflow()
    decisions = [
        DeveloperDecision(
            action="complete",
            reasoning="The implementation is ready, but one plan task remains.",
        ),
        DeveloperDecision(
            action="complete",
            reasoning="All plan tasks are complete.",
            task_updates=[{
                "task_id": "implementation",
                "status": "completed",
                "observation": "Verified that no implementation changes were required.",
            }],
        ),
    ]

    class FakeAgent:
        calls = 0

        def __init__(self, _llm):
            pass

        def decide(self, **_kwargs):
            decision = decisions[FakeAgent.calls]
            FakeAgent.calls += 1
            return decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
    ):
        result = workflow.invoke(make_state())

    assert result["status"] == "completed"
    assert result["iteration_count"] == 2
    assert result["implementation_plan"][0]["status"] == "completed"


def test_developer_receives_plan_context_and_prior_tool_results():
    from app.graph.nodes import developer_node

    state = make_state()
    state["requirements"] = {"summary": "Build a calculator."}
    state["architecture"] = {"architecture_style": "Python CLI"}
    state["tool_calls"] = [{
        "tool_name": "write_file",
        "task_id": "implementation",
        "arguments": {"relative_path": "calculator.py"},
        "result": {"success": True, "data": {"path": "calculator.py"}},
    }]
    state["iteration_count"] = 4
    state["last_error"] = "QA found a failing test."
    captured = {}

    class FakeAgent:
        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            captured.update(kwargs)
            return DeveloperDecision(
                action="fail",
                reasoning="Stop after capturing context.",
                message="Test end.",
            )

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.DeveloperAgent", FakeAgent),
    ):
        developer_node(state)

    assert captured["requirements"] == state["requirements"]
    assert captured["architecture"] == state["architecture"]
    assert captured["implementation_plan"] == state["implementation_plan"]
    assert captured["tool_history"] == state["tool_calls"]
    assert captured["iteration_count"] == 4
    assert captured["max_iterations"] == 3
    assert "QA found a failing test" in captured["last_error"]
