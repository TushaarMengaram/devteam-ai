from uuid import uuid4

from app.db.database import SessionLocal
from app.db.repositories.executions import (
    create_execution,
    update_execution,
)


def test_execution_repository_create_and_update():
    execution_id = uuid4()
    db = SessionLocal()
    execution = None

    try:
        execution = create_execution(
            db,
            execution_id=execution_id,
            project_id="test-project",
            user_request="Fix the calculator.",
            workspace_path="tests/fixtures/developer_project",
            max_iterations=10,
        )

        assert execution.execution_id == execution_id
        assert execution.project_id == "test-project"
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
        finally:
            db.close()
