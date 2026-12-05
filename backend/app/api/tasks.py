from fastapi import APIRouter

from app.models.schemas import CreateTaskRequest, TaskResponse
from app.services.workflow_service import execute_developer_task


router = APIRouter(
    prefix="/projects",
    tags=["tasks"],
)


@router.post("/{project_id}/tasks", response_model=TaskResponse)
def execute_task(
    project_id: str,
    request: CreateTaskRequest,
):
    result = execute_developer_task(
        project_id=project_id,
        request=request,
    )

    return TaskResponse(
    execution_id=result["execution_id"],
    project_id=project_id,
    status=result.get("status", "unknown"),
    iteration_count=result.get("iteration_count", 0),
    last_decision=result.get("last_decision"),
    last_observation=result.get("last_observation"),
    last_error=result.get("last_error"),
)