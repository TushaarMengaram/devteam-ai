from uuid import uuid4

from app.db.database import SessionLocal
from app.db.repositories.executions import (
    create_execution,
    update_execution,
)
from app.db.repositories.projects import create_project


def test_execution_repository_create_and_update():
    execution_id = uuid4()
    project_id = uuid4()
    db = SessionLocal()
    execution = None
    project = None

    try:
        project = create_project(
            db,
            project_id=project_id,
            name="Execution repository test",
            description=None,
            workspace_path=str(project_id),
        )
        execution = create_execution(
            db,
            execution_id=execution_id,
            project_id=project_id,
            user_request="Fix the calculator.",
            workspace_path="tests/fixtures/developer_project",
            max_iterations=10,
        )

        assert execution.execution_id == execution_id
        assert execution.project_id == project_id
        assert execution.status == "pending"
        assert execution.iteration_count == 0
        assert execution.max_iterations == 10

        updated = update_execution(
            db,
            execution=execution,
            status="completed",
            iteration_count=4,
            last_error=None,
        )

        assert updated.status == "completed"
        assert updated.iteration_count == 4
        assert updated.last_error is None

    finally:
        try:
            if execution is not None:
                db.delete(execution)
                db.commit()
            if project is not None:
                db.delete(project)
                db.commit()
        finally:
            db.close()
