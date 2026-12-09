import shutil
from uuid import UUID
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.db.database import SessionLocal
from app.db.models import Execution
from app.main import app
from app.tools.filesystem import write_file


client = TestClient(app)


def create_project(name: str) -> dict:
    response = client.post("/projects", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def remove_project(project_id: str) -> None:
    response = client.delete(f"/projects/{project_id}")
    assert response.status_code in (204, 404), response.text


def test_project_crud_workspace_isolation_and_path_security(
    project_workspace_root,
):
    first = create_project("First isolated project")
    second = create_project("Second isolated project")
    first_id = first["project_id"]
    second_id = second["project_id"]

    try:
        assert first["workspace_path"] == first_id
        assert (project_workspace_root / first_id).is_dir()
        assert (project_workspace_root / second_id).is_dir()
        assert first["status"] == "active"
        assert first["created_at"]
        assert first["updated_at"]

        listing = client.get("/projects")
        assert listing.status_code == 200
        assert {p["project_id"] for p in listing.json()} >= {first_id, second_id}

        retrieved = client.get(f"/projects/{first_id}")
        assert retrieved.status_code == 200
        assert retrieved.json()["name"] == "First isolated project"

        updated = client.patch(
            f"/projects/{first_id}",
            json={"name": "Renamed project", "description": "updated"},
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Renamed project"
        assert updated.json()["description"] == "updated"

        file_result = write_file(
            str(project_workspace_root / first_id),
            "notes.txt",
            "private to project one",
        )
        assert file_result["success"] is True

        first_files = client.get(f"/projects/{first_id}/files")
        second_files = client.get(f"/projects/{second_id}/files")
        assert first_files.status_code == second_files.status_code == 200
        assert [entry["name"] for entry in first_files.json()["entries"]] == [
            "notes.txt"
        ]
        assert second_files.json()["entries"] == []

        file_content = client.get(
            f"/projects/{first_id}/files/content",
            params={"path": "notes.txt"},
        )
        assert file_content.status_code == 200
        assert file_content.json()["path"] == "notes.txt"
        assert file_content.json()["content"] == "private to project one"
        assert file_content.json()["total_lines"] == 1

        missing_file = client.get(
            f"/projects/{first_id}/files/content",
            params={"path": "missing.txt"},
        )
        assert missing_file.status_code == 404

        traversal = client.get(
            f"/projects/{first_id}/files",
            params={"path": "../../outside"},
        )
        assert traversal.status_code == 400

        traversal_read = client.get(
            f"/projects/{first_id}/files/content",
            params={"path": "../../outside"},
        )
        assert traversal_read.status_code == 400

        arbitrary_workspace = client.post(
            "/projects",
            json={"name": "Invalid workspace", "workspace_path": "C:/"},
        )
        assert arbitrary_workspace.status_code == 422

        empty_patch = client.patch(f"/projects/{first_id}", json={})
        assert empty_patch.status_code == 422

        deleted = client.delete(f"/projects/{first_id}")
        assert deleted.status_code == 204
        assert not (project_workspace_root / first_id).exists()
        assert client.get(f"/projects/{first_id}").status_code == 404
        first_id = None
    finally:
        if first_id:
            remove_project(first_id)
        remove_project(second_id)


def test_invalid_missing_and_missing_workspace_responses(project_workspace_root):
    project = create_project("Workspace validation")
    project_id = project["project_id"]
    try:
        assert client.get("/projects/not-a-uuid").status_code == 422
        assert client.get(f"/projects/{UUID(int=0)}").status_code == 404

        shutil.rmtree(project_workspace_root / project_id)
        files = client.get(f"/projects/{project_id}/files")
        assert files.status_code == 409

        task = client.post(
            f"/projects/{project_id}/tasks",
            json={"user_request": "Run with a missing workspace."},
        )
        assert task.status_code == 409
        assert client.delete(f"/projects/{project_id}").status_code == 204
        project_id = None
    finally:
        if project_id:
            remove_project(project_id)


def test_task_execution_history_is_project_scoped(project_workspace_root):
    project = create_project("Execution history owner")
    other_project = create_project("Different project")
    project_id = project["project_id"]
    other_project_id = other_project["project_id"]
    execution_id = None
    workflow_result = {
        "status": "completed",
        "iteration_count": 3,
        "last_decision": {"action": "approved"},
        "last_observation": None,
        "last_error": None,
    }

    try:
        with patch("app.services.workflow_service.build_workflow") as build_workflow:
            workflow = build_workflow.return_value
            workflow.stream.return_value = [workflow_result]
            task = client.post(
                f"/projects/{project_id}/tasks",
                json={
                    "user_request": "Build against the assigned project workspace.",
                    "current_task": "Inspect this project",
                    "max_iterations": 5,
                },
            )

        assert task.status_code == 200, task.text
        task_data = task.json()
        execution_id = task_data["execution_id"]
        assert task_data["project_id"] == project_id
        assert task_data["status"] == "completed"
        workflow_state = workflow.stream.call_args.args[0]
        assert workflow_state["workspace_path"] == str(
            project_workspace_root / project_id
        )

        supplied_path = client.post(
            f"/projects/{project_id}/tasks",
            json={"user_request": "Try to override workspace", "workspace_path": "C:/"},
        )
        assert supplied_path.status_code == 422

        executions = client.get(f"/projects/{project_id}/executions")
        assert executions.status_code == 200
        assert len(executions.json()) == 1
        execution_data = executions.json()[0]
        assert execution_data["execution_id"] == task_data["execution_id"]
        assert execution_data["project_id"] == project_id
        assert execution_data["iteration_count"] == 3
        assert execution_data["result"]["last_decision"]["action"] == "approved"

        detail = client.get(
            f"/projects/{project_id}/executions/{task_data['execution_id']}"
        )
        assert detail.status_code == 200
        assert detail.json()["status"] == "completed"

        unrelated = client.get(
            f"/projects/{other_project_id}/executions/{task_data['execution_id']}"
        )
        assert unrelated.status_code == 404
        assert client.delete(f"/projects/{project_id}").status_code == 409

    finally:
        if execution_id:
            db = SessionLocal()
            try:
                execution = db.get(Execution, UUID(execution_id))
                if execution is not None:
                    db.delete(execution)
                    db.commit()
            finally:
                db.close()
        remove_project(project_id)
        remove_project(other_project_id)
