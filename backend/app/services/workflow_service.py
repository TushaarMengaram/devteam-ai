from uuid import UUID, uuid4
from typing import Any

from app.db.database import SessionLocal
from app.db.repositories.executions import (
    create_execution,
    update_execution,
)
from app.db.repositories.projects import get_project as get_project_record
from app.graph.workflow import build_workflow
from app.models.schemas import CreateTaskRequest
from app.models.enums import WorkflowStatus
from app.services.projects import ProjectNotFoundError
from app.services.workspaces import get_project_workspace


def _sanitize_result(value: Any, workspace_id: str) -> Any:
    if isinstance(value, dict):
        return {
            key: (
                workspace_id
                if key == "workspace_path"
                else _sanitize_result(item, workspace_id)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_sanitize_result(item, workspace_id) for item in value]
    return value


def execute_developer_task(
    project_id: UUID,
    request: CreateTaskRequest,
) -> dict:
    execution_id = uuid4()

    db = SessionLocal()
    execution = None

    try:
        project = get_project_record(db, project_id)
        if project is None:
            raise ProjectNotFoundError("Project not found.")
        workspace_path = get_project_workspace(project)

        execution = create_execution(
            db,
            execution_id=execution_id,
            project_id=project_id,
            user_request=request.user_request,
            workspace_path=str(workspace_path),
            max_iterations=request.max_iterations,
        )

        workflow = build_workflow()

        initial_state = {
            "project_id": str(project_id),
            "user_request": request.user_request,
            "workspace_path": str(workspace_path),
            "current_task": request.current_task,
            "iteration_count": 0,
            "qa_retry_count": 0,
            "max_iterations": request.max_iterations,
            "status": WorkflowStatus.RUNNING.value,
            "tool_calls": [],
            "execution_id": str(execution_id),
        }

        result = workflow.invoke(initial_state)

        update_execution(
            db,
            execution=execution,
            status=result.get("status", "unknown"),
            iteration_count=result.get("iteration_count", 0),
            last_error=result.get("last_error"),
            result=_sanitize_result(result, project.workspace_path),
        )

        result["execution_id"] = str(execution_id)

        return result

    except Exception as exc:
        if execution is not None:
            try:
                db.rollback()
                update_execution(
                    db,
                    execution=execution,
                    status="failed",
                    iteration_count=execution.iteration_count,
                    last_error=str(exc),
                )
            except Exception:
                # Preserve the workflow/database error that triggered this
                # handler if failure status itself cannot be persisted.
                db.rollback()

        raise

    finally:
        db.close()
