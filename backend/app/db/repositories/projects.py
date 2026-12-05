from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Project


def create_project(
    db: Session,
    *,
    project_id: UUID,
    name: str,
    description: str | None,
    workspace_path: str,
) -> Project:
    project = Project(
        project_id=project_id,
        name=name,
        description=description,
        workspace_path=workspace_path,
        status="active",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def get_project(db: Session, project_id: UUID) -> Project | None:
    return db.get(Project, project_id)


def list_projects(db: Session) -> list[Project]:
    return list(
        db.scalars(select(Project).order_by(Project.created_at.desc(), Project.project_id))
    )


def update_project(
    db: Session,
    project: Project,
    *,
    name: str | None = None,
    description: str | None = None,
    update_description: bool = False,
) -> Project:
    if name is not None:
        project.name = name
    if update_description:
        project.description = description
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: Project) -> None:
    db.delete(project)
    db.commit()
