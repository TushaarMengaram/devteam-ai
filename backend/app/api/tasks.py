from fastapi import APIRouter, HTTPException
from uuid import UUID

from app.models.schemas import CreateTaskRequest, TaskResponse
from app.llm.errors import WorkflowTaskError
from app.services.workflow_service import execute_developer_task
from app.services.projects import ProjectNotFoundError
from app.services.workspaces import WorkspaceUnavailableError
from app.tools.common import WorkspaceSecurityError


router = APIRouter(
    prefix="/projects",
    tags=["tasks"],
)


@router.post("/{project_id}/tasks", response_model=TaskResponse)
def execute_task(
    project_id: UUID,
    request: CreateTaskRequest,
):
    try:
        result = execute_developer_task(
            project_id=project_id,
            request=request,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except WorkspaceUnavailableError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except WorkspaceSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except WorkflowTaskError as exc:
        headers = (
            {"X-Execution-ID": exc.execution_id}
            if exc.execution_id
            else None
        )
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.public_message,
            headers=headers,
        ) from exc

    return TaskResponse(
        execution_id=result["execution_id"],
        project_id=project_id,
        status=result.get("status", "unknown"),
        iteration_count=result.get("iteration_count", 0),
        last_decision=result.get("last_decision"),
        last_observation=result.get("last_observation"),
        last_error=result.get("last_error"),
    )
