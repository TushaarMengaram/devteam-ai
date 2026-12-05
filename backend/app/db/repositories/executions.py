from uuid import UUID

from sqlalchemy.orm import Session

from app.db.models import Execution


def create_execution(
    db: Session,
    *,
    execution_id: UUID,
    project_id: str,
    user_request: str,
    workspace_path: str,
    max_iterations: int,
) -> Execution:
    execution = Execution(
        execution_id=execution_id,
        project_id=project_id,
        user_request=user_request,
        workspace_path=workspace_path,
        status="pending",
        iteration_count=0,
        max_iterations=max_iterations,
    )

    db.add(execution)
    db.commit()
    db.refresh(execution)

    return execution


def update_execution(
    db: Session,
    execution: Execution,
    *,
    status: str,
    iteration_count: int,
    last_error: str | None = None,
) -> Execution:
    execution.status = status
    execution.iteration_count = iteration_count
    execution.last_error = last_error

    db.commit()
    db.refresh(execution)

    return execution