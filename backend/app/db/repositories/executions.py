from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Execution


def create_execution(
    db: Session,
    *,
    execution_id: UUID,
    project_id: UUID,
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
    result: dict | None = None,
) -> Execution:
    execution.status = status
    execution.iteration_count = iteration_count
    execution.last_error = last_error
    execution.result = result

    db.commit()
    db.refresh(execution)

    return execution


def list_project_executions(
    db: Session,
    project_id: UUID,
    *,
    offset: int = 0,
    limit: int = 50,
) -> list[Execution]:
    statement = (
        select(Execution)
        .where(Execution.project_id == project_id)
        .order_by(Execution.created_at.desc(), Execution.execution_id)
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement))


def get_project_execution(
    db: Session,
    project_id: UUID,
    execution_id: UUID,
) -> Execution | None:
    statement = select(Execution).where(
        Execution.project_id == project_id,
        Execution.execution_id == execution_id,
    )
    return db.scalar(statement)


def project_has_executions(db: Session, project_id: UUID) -> bool:
    statement = select(Execution.execution_id).where(
        Execution.project_id == project_id
    ).limit(1)
    return db.scalar(statement) is not None
