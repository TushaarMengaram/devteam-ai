from uuid import UUID
from unittest.mock import patch

from app.db.database import SessionLocal
from app.db.models import Execution
from app.models.schemas import CreateTaskRequest
from app.models.schemas import CreateProjectRequest
from app.services.projects import create_project, delete_project
from app.services.workflow_service import execute_developer_task


def test_execute_developer_task_creates_execution(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECT_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    project = create_project(CreateProjectRequest(name="Workflow service test"))
    request = CreateTaskRequest(
        user_request="Fix the calculator.",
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
        mock_workflow.stream.return_value = [fake_result]

        result = execute_developer_task(project_id=project.project_id, request=request)

    try:
        assert "execution_id" in result
        assert result["execution_id"]
        assert result["status"] == "completed"
        assert result["iteration_count"] == 2

        mock_build_workflow.assert_called_once()
        mock_workflow.stream.assert_called_once()

        initial_state = mock_workflow.stream.call_args.args[0]

        assert initial_state["project_id"] == str(project.project_id)
        assert initial_state["user_request"] == "Fix the calculator."
        assert initial_state["workspace_path"] == str(
            tmp_path / "workspaces" / str(project.project_id)
        )
        assert initial_state["current_task"] == "Fix add function"
        assert initial_state["max_iterations"] == 10
        assert initial_state["max_repeated_actions"] == 2
        assert initial_state["implementation_plan"] == []
        assert initial_state["iteration_count"] == 0
        assert initial_state["status"] == "running"
        assert initial_state["execution_id"] == result["execution_id"]
    finally:
        db = SessionLocal()
        try:
            execution = db.get(Execution, UUID(result["execution_id"]))
            if execution is not None:
                db.delete(execution)
                db.commit()
        finally:
            db.close()
        delete_project(project.project_id)
