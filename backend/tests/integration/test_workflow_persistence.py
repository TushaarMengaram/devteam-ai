from uuid import uuid4
from unittest.mock import patch

import pytest

from app.db.database import SessionLocal
from app.db.models import Execution
from app.models.schemas import CreateTaskRequest
from app.services.workflow_service import execute_developer_task


def test_workflow_execution_is_persisted():
    request = CreateTaskRequest(
        user_request="Fix the calculator.",
        workspace_path="tests/fixtures/developer_project",
        current_task="Fix add function",
        max_iterations=10,
    )

    fake_result = {
        "status": "completed",
        "iteration_count": 4,
        "last_decision": {
            "action": "complete",
            "reasoning": "Task completed.",
            "message": "Calculator fixed.",
        },
        "last_observation": None,
        "last_error": None,
    }

    with patch("app.services.workflow_service.build_workflow") as mock_build:
        mock_workflow = mock_build.return_value
        mock_workflow.invoke.return_value = fake_result

        result = execute_developer_task(
            project_id="test-project",
            request=request,
        )

    execution_id = result["execution_id"]

    db = SessionLocal()

    try:
        execution = (
            db.query(Execution)
            .filter_by(execution_id=execution_id)
            .one()
        )

        assert execution.project_id == "test-project"
        assert execution.user_request == "Fix the calculator."
        assert execution.workspace_path == "tests/fixtures/developer_project"
        assert execution.status == "completed"
        assert execution.iteration_count == 4
        assert execution.max_iterations == 10
        assert execution.last_error is None

    finally:
        db.delete(execution)
        db.commit()
        db.close()


def test_workflow_error_is_rolled_back_and_persisted():
    project_id = f"test-failed-{uuid4()}"
    error_message = "Simulated workflow failure."
    request = CreateTaskRequest(
        user_request="Exercise workflow failure persistence.",
        workspace_path="tests/fixtures/developer_project",
        current_task="Exercise rollback handling",
        max_iterations=2,
    )

    with patch("app.services.workflow_service.build_workflow") as mock_build:
        mock_build.return_value.invoke.side_effect = RuntimeError(error_message)

        with pytest.raises(RuntimeError, match=error_message):
            execute_developer_task(project_id=project_id, request=request)

    db = SessionLocal()
    execution = None
    try:
        execution = db.query(Execution).filter_by(project_id=project_id).one()
        assert execution.status == "failed"
        assert execution.iteration_count == 0
        assert execution.last_error == error_message
    finally:
        try:
            if execution is not None:
                db.delete(execution)
                db.commit()
        finally:
            db.close()
