from uuid import UUID

from app.db.database import SessionLocal
from app.db.repositories.executions import (
    get_project_execution,
    list_project_executions,
)
from app.db.repositories.projects import get_project
from app.db.models import Execution
from app.services.projects import ProjectNotFoundError


class ExecutionNotFoundError(Exception):
    """The execution is missing or does not belong to this project."""


def list_executions(
    project_id: UUID,
    *,
    offset: int = 0,
    limit: int = 50,
) -> list[Execution]:
    db = SessionLocal()
    try:
        if get_project(db, project_id) is None:
            raise ProjectNotFoundError("Project not found.")
        return list_project_executions(
            db,
            project_id,
            offset=offset,
            limit=limit,
        )
    finally:
        db.close()


def get_execution(project_id: UUID, execution_id: UUID) -> Execution:
    db = SessionLocal()
    try:
        if get_project(db, project_id) is None:
            raise ProjectNotFoundError("Project not found.")
        execution = get_project_execution(db, project_id, execution_id)
        if execution is None:
            raise ExecutionNotFoundError("Execution not found for this project.")
        return execution
    finally:
        db.close()
