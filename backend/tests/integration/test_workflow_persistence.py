from uuid import uuid4
from unittest.mock import patch

import pytest

from app.db.database import SessionLocal
from app.db.models import Execution
from app.models.schemas import CreateProjectRequest, CreateTaskRequest
from app.services.projects import create_project, delete_project
from app.services.workflow_service import execute_developer_task


def test_workflow_execution_is_persisted(project_workspace_root):
    project = create_project(CreateProjectRequest(name="Workflow persistence test"))
    request = CreateTaskRequest(
        user_request="Fix the calculator.",
        current_task="Fix add function",
        max_iterations=10,
    )

    fake_result = {
        "status": "completed",
        "workspace_path": "/private/host/workspace",
        "iteration_count": 4,
        "last_decision": {
            "action": "complete",
            "reasoning": "Task completed.",
            "message": "Calculator fixed.",
        },
        "last_observation": None,
        "last_error": None,
        "tool_calls": [
            {"arguments": {"workspace_path": "/private/host/workspace"}}
        ],
    }

    with patch("app.services.workflow_service.build_workflow") as mock_build:
        mock_workflow = mock_build.return_value
        mock_workflow.invoke.return_value = fake_result

        result = execute_developer_task(
            project_id=project.project_id,
            request=request,
        )

    execution_id = result["execution_id"]

    db = SessionLocal()
    execution = None

    try:
        execution = (
            db.query(Execution)
            .filter_by(execution_id=execution_id)
            .one()
        )

        assert execution.project_id == project.project_id
        assert execution.user_request == "Fix the calculator."
        assert execution.workspace_path == str(
            project_workspace_root / str(project.project_id)
        )
        assert execution.status == "completed"
        assert execution.iteration_count == 4
        assert execution.max_iterations == 10
        assert execution.last_error is None
        assert execution.result["last_decision"]["action"] == "complete"
        assert execution.result["workspace_path"] == project.workspace_path
        assert (
            execution.result["tool_calls"][0]["arguments"]["workspace_path"]
            == project.workspace_path
        )

    finally:
        try:
            if execution is not None:
                db.delete(execution)
                db.commit()
        finally:
            db.close()
        delete_project(project.project_id)


def test_workflow_error_is_rolled_back_and_persisted(project_workspace_root):
    project = create_project(
        CreateProjectRequest(name=f"Workflow failure {uuid4()}")
    )
    project_id = project.project_id
    error_message = "Simulated workflow failure."
    request = CreateTaskRequest(
        user_request="Exercise workflow failure persistence.",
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
        delete_project(project_id)
