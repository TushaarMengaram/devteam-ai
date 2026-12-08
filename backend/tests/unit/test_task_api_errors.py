from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.llm.errors import (
    LLMConfigurationError,
    ModelUnavailableError,
    ProviderAuthenticationError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    WorkflowInternalError,
)
from app.main import app


@pytest.mark.parametrize(
    ("error_type", "status_code"),
    [
        (LLMConfigurationError, 503),
        (ProviderAuthenticationError, 502),
        (ModelUnavailableError, 503),
        (ProviderRateLimitError, 429),
        (ProviderUnavailableError, 503),
        (WorkflowInternalError, 500),
    ],
)
def test_task_route_returns_safe_workflow_errors_with_execution_id(
    monkeypatch, error_type, status_code
):
    execution_id = str(uuid4())
    safe_message = "Actionable task failure."

    def fail_task(**_kwargs):
        raise error_type(safe_message, execution_id=execution_id)

    monkeypatch.setattr("app.api.tasks.execute_developer_task", fail_task)
    response = TestClient(app).post(
        f"/projects/{uuid4()}/tasks",
        json={"user_request": "Run a project task"},
    )

    assert response.status_code == status_code
    assert response.json()["detail"] == safe_message
    assert response.headers["X-Execution-ID"] == execution_id
