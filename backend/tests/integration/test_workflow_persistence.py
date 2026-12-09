from uuid import uuid4
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import AuthenticationError

from app.db.database import SessionLocal
from app.db.models import Execution
from app.llm.errors import ProviderAuthenticationError, WorkflowInternalError
from app.main import app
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
        mock_workflow.stream.return_value = [fake_result]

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

    def fail_after_partial_progress(*_args, **_kwargs):
        yield {
            "status": "running",
            "iteration_count": 3,
            "tool_calls": [{"tool_name": "write_file", "executed": True}],
            "implementation_plan": [
                {"task_id": "implementation", "status": "completed"},
                {"task_id": "tests", "status": "pending"},
            ],
            "last_observation": {"success": True},
        }
        raise RuntimeError(error_message)

    with patch("app.services.workflow_service.build_workflow") as mock_build:
        mock_build.return_value.stream.side_effect = fail_after_partial_progress

        with pytest.raises(WorkflowInternalError, match="failed unexpectedly") as raised:
            execute_developer_task(project_id=project_id, request=request)

    db = SessionLocal()
    execution = None
    try:
        execution = db.query(Execution).filter_by(project_id=project_id).one()
        assert execution.status == "failed"
        assert execution.iteration_count == 3
        assert execution.last_error == raised.value.public_message
        assert error_message not in execution.last_error
        assert execution.result["failure"]["error_type"] == "RuntimeError"
        assert execution.result["state"]["tool_calls"][0]["tool_name"] == "write_file"
        assert execution.result["state"]["implementation_plan"][1]["status"] == "pending"
    finally:
        try:
            if execution is not None:
                db.delete(execution)
                db.commit()
        finally:
            db.close()
        delete_project(project_id)


def test_provider_authentication_error_is_safe_and_persisted(project_workspace_root, caplog):
    project = create_project(CreateProjectRequest(name=f"Provider failure {uuid4()}"))
    secret_marker = "provider-secret-marker-for-redaction-test"
    provider_error = AuthenticationError(
        f"Invalid credential {secret_marker}",
        response=httpx.Response(
            401,
            request=httpx.Request("POST", "https://api.openai.com/v1/responses"),
        ),
        body={"error": {"message": f"Invalid credential {secret_marker}"}},
    )

    with patch("app.services.workflow_service.build_workflow") as mock_build:
        mock_build.return_value.stream.side_effect = provider_error
        response = TestClient(app).post(
            f"/projects/{project.project_id}/tasks",
            json={"user_request": "Exercise provider error persistence."},
        )

    execution_id = response.headers["X-Execution-ID"]
    db = SessionLocal()
    execution = None
    try:
        execution = db.query(Execution).filter_by(execution_id=execution_id).one()
        assert response.status_code == ProviderAuthenticationError.status_code
        assert "OPENAI_API_KEY" in response.json()["detail"]
        assert secret_marker not in response.text
        assert secret_marker not in caplog.text
        assert execution.status == "failed"
        assert execution.last_error == response.json()["detail"]
        assert execution.result["failure"]["error_type"] == "AuthenticationError"
        assert execution.result["failure"]["message"] == execution.last_error
    finally:
        try:
            if execution is not None:
                db.delete(execution)
                db.commit()
        finally:
            db.close()
        delete_project(project.project_id)
