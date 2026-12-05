import logging
import shutil
from uuid import UUID, uuid4

from app.db.database import SessionLocal
from app.db.models import Project
from sqlalchemy.exc import IntegrityError
from app.db.repositories.projects import (
    create_project as create_project_record,
    delete_project as delete_project_record,
    get_project as get_project_record,
    list_projects as list_project_records,
    update_project as update_project_record,
)
from app.db.repositories.executions import project_has_executions
from app.models.schemas import CreateProjectRequest, UpdateProjectRequest
from app.services.workspaces import (
    create_project_workspace,
    get_project_workspace,
    list_workspace_files,
    read_workspace_file,
)


logger = logging.getLogger(__name__)


class ProjectNotFoundError(Exception):
    """The requested project does not exist."""


class ProjectConflictError(Exception):
    """The requested project change conflicts with existing data."""


def create_project(request: CreateProjectRequest) -> Project:
    project_id = uuid4()
    workspace = None
    db = SessionLocal()
    try:
        workspace = create_project_workspace(project_id)
        return create_project_record(
            db,
            project_id=project_id,
            name=request.name,
            description=request.description,
            workspace_path=str(project_id),
        )
    except Exception:
        db.rollback()
        if workspace is not None:
            shutil.rmtree(workspace, ignore_errors=True)
        raise
    finally:
        db.close()


def list_projects() -> list[Project]:
    db = SessionLocal()
    try:
        return list_project_records(db)
    finally:
        db.close()


def get_project(project_id: UUID) -> Project:
    db = SessionLocal()
    try:
        project = get_project_record(db, project_id)
        if project is None:
            raise ProjectNotFoundError("Project not found.")
        return project
    finally:
        db.close()


def update_project(project_id: UUID, request: UpdateProjectRequest) -> Project:
    db = SessionLocal()
    try:
        project = get_project_record(db, project_id)
        if project is None:
            raise ProjectNotFoundError("Project not found.")
        return update_project_record(
            db,
            project,
            name=request.name,
            description=request.description,
            update_description="description" in request.model_fields_set,
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def delete_project(project_id: UUID) -> None:
    db = SessionLocal()
    staged_workspace = None
    original_workspace = None
    try:
        project = get_project_record(db, project_id)
        if project is None:
            raise ProjectNotFoundError("Project not found.")
        if project_has_executions(db, project_id):
            raise ProjectConflictError(
                "Project cannot be deleted while it has execution history."
            )

        original_workspace = get_project_workspace(project, require_existing=False)
        if original_workspace.exists():
            staged_workspace = original_workspace.with_name(
                f".{project_id}.deleting-{uuid4()}"
            )
            original_workspace.rename(staged_workspace)

        try:
            delete_project_record(db, project)
        except IntegrityError as exc:
            db.rollback()
            if staged_workspace is not None and staged_workspace.exists():
                staged_workspace.rename(original_workspace)
            raise ProjectConflictError(
                "Project cannot be deleted while it has related data."
            ) from exc
        except Exception:
            db.rollback()
            if staged_workspace is not None and staged_workspace.exists():
                staged_workspace.rename(original_workspace)
            raise
    finally:
        db.close()

    if staged_workspace is not None:
        try:
            shutil.rmtree(staged_workspace)
        except OSError:
            logger.exception(
                "Project %s was deleted but its staged workspace needs cleanup.",
                project_id,
            )


def get_project_files(project_id: UUID, relative_path: str = ".") -> dict:
    project = get_project(project_id)
    return list_workspace_files(project, relative_path=relative_path)


def get_project_file_content(
    project_id: UUID,
    relative_path: str,
    *,
    start_line: int = 1,
    max_lines: int = 200,
) -> dict:
    project = get_project(project_id)
    return read_workspace_file(
        project,
        relative_path,
        start_line=start_line,
        max_lines=max_lines,
    )
