from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_execute_task():
    fake_result = {
        "execution_id": "test-execution-123",
        "status": "completed",
        "iteration_count": 3,
        "last_decision": {
            "action": "complete",
            "reasoning": "Task completed.",
            "message": "Done.",
        },
        "last_observation": None,
        "last_error": None,
    }

    with patch(
        "app.api.tasks.execute_developer_task",
        return_value=fake_result,
    ) as mock_execute:
        response = client.post(
            "/projects/test-project/tasks",
            json={
                "user_request": "Fix the calculator.",
                "workspace_path": "tests/fixtures/developer_project",
                "current_task": "Fix add function",
                "max_iterations": 10,
            },
        )

    assert response.status_code == 200

    data = response.json()
    assert data["execution_id"] == "test-execution-123"
    assert data["project_id"] == "test-project"
    assert data["status"] == "completed"
    assert data["iteration_count"] == 3
    assert data["last_decision"]["action"] == "complete"

    mock_execute.assert_called_once()