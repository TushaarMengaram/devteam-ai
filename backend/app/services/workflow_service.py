import logging
from uuid import UUID, uuid4
from typing import Any

from app.db.database import SessionLocal
from app.db.repositories.executions import (
    create_execution,
    update_execution,
)
from app.db.repositories.projects import get_project as get_project_record
from app.graph.workflow import build_workflow
from app.llm.errors import classify_provider_error
from app.models.schemas import CreateTaskRequest
from app.models.enums import WorkflowStatus
from app.services.projects import ProjectNotFoundError
from app.services.workspaces import get_project_workspace


logger = logging.getLogger(__name__)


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
    workflow_state: dict[str, Any] = {}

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
            "max_repeated_actions": request.max_repeated_actions,
            "repeated_action_count": 0,
            "status": WorkflowStatus.RUNNING.value,
            "tool_calls": [],
            "implementation_plan": [],
            "active_task_id": None,
            "execution_id": str(execution_id),
        }
        workflow_state = initial_state

        result = workflow_state
        for snapshot in workflow.stream(initial_state, stream_mode="values"):
            workflow_state = snapshot
            result = snapshot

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
        if execution is None:
            raise

        task_error = classify_provider_error(exc, execution_id=str(execution_id))
        logger.error(
            "Workflow execution %s failed (%s).",
            execution_id,
            type(exc).__name__,
            exc_info=(type(exc), None, exc.__traceback__),
        )
        try:
            db.rollback()
            update_execution(
                db,
                execution=execution,
                status="failed",
                iteration_count=workflow_state.get("iteration_count", 0),
                last_error=task_error.public_message,
                result={
                    "failure": {
                        "error_type": type(exc).__name__,
                        "message": task_error.public_message,
                    },
                    "state": _sanitize_result(
                        workflow_state,
                        project.workspace_path,
                    ),
                },
            )
        except Exception as persistence_error:
            logger.error(
                "Could not persist failure for execution %s (%s).",
                execution_id,
                type(persistence_error).__name__,
            )
            db.rollback()

        if task_error is exc:
            raise
        raise task_error from exc

    finally:
        db.close()
