from unittest.mock import patch

from app.models.schemas import CreateTaskRequest
from app.services.workflow_service import execute_developer_task


def test_execute_developer_task_creates_execution():
    request = CreateTaskRequest(
        user_request="Fix the calculator.",
        workspace_path="tests/fixtures/developer_project",
        current_task="Fix add function",
        max_iterations=10,
    )

    fake_result = {
        "status": "completed",
        "iteration_count": 2,
        "last_decision": {
            "action": "complete",
            "reasoning": "Task completed.",
            "message": "Done.",
        },
    }

    with patch(
        "app.services.workflow_service.build_workflow"
    ) as mock_build_workflow:
        mock_workflow = mock_build_workflow.return_value
        mock_workflow.invoke.return_value = fake_result

        result = execute_developer_task(
            project_id="test-project",
            request=request,
        )

    assert "execution_id" in result
    assert result["execution_id"]
    assert result["status"] == "completed"
    assert result["iteration_count"] == 2

    mock_build_workflow.assert_called_once()
    mock_workflow.invoke.assert_called_once()

    initial_state = mock_workflow.invoke.call_args.args[0]

    assert initial_state["project_id"] == "test-project"
    assert initial_state["user_request"] == "Fix the calculator."
    assert initial_state["workspace_path"] == (
        "tests/fixtures/developer_project"
    )
    assert initial_state["current_task"] == "Fix add function"
    assert initial_state["max_iterations"] == 10
    assert initial_state["iteration_count"] == 0
    assert initial_state["status"] == "running"
    assert initial_state["execution_id"] == result["execution_id"]