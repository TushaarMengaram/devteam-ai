from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError

from app.models.schemas import (
    CreateProjectRequest,
    ExecutionResponse,
    ProjectResponse,
    UpdateProjectRequest,
    WorkspaceFileContentResponse,
    WorkspaceFilesResponse,
)
from app.services.execution_history import (
    ExecutionNotFoundError,
    get_execution,
    list_executions,
)
from app.services.projects import (
    ProjectConflictError,
    ProjectNotFoundError,
    create_project,
    delete_project,
    get_project,
    get_project_file_content,
    get_project_files,
    list_projects,
    update_project,
)
from app.services.workspaces import (
    WorkspaceFileNotFoundError,
    WorkspaceUnavailableError,
)
from app.tools.common import WorkspaceSecurityError


router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project_endpoint(request: CreateProjectRequest):
    try:
        return create_project(request)
    except (OSError, WorkspaceSecurityError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Project could not be created.") from exc


@router.get("", response_model=list[ProjectResponse])
def list_projects_endpoint():
    return list_projects()


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project_endpoint(project_id: UUID):
    try:
        return get_project(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project_endpoint(project_id: UUID, request: UpdateProjectRequest):
    try:
        return update_project(project_id, request)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Project update conflicted.") from exc


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project_endpoint(project_id: UUID):
    try:
        delete_project(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProjectConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{project_id}/files", response_model=WorkspaceFilesResponse)
def list_project_files_endpoint(
    project_id: UUID,
    path: str = Query(default=".", max_length=1024),
):
    try:
        contents = get_project_files(project_id, relative_path=path)
        return {
            "project_id": project_id,
            **contents,
        }
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except WorkspaceUnavailableError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except WorkspaceSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/{project_id}/files/content",
    response_model=WorkspaceFileContentResponse,
)
def read_project_file_endpoint(
    project_id: UUID,
    path: str = Query(min_length=1, max_length=1024),
    start_line: int = Query(default=1, ge=1),
    max_lines: int = Query(default=200, ge=1, le=1000),
):
    try:
        contents = get_project_file_content(
            project_id,
            path,
            start_line=start_line,
            max_lines=max_lines,
        )
        return {"project_id": project_id, **contents}
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except WorkspaceFileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except WorkspaceUnavailableError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except WorkspaceSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{project_id}/executions", response_model=list[ExecutionResponse])
def list_project_executions_endpoint(
    project_id: UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    try:
        return list_executions(project_id, offset=offset, limit=limit)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get(
    "/{project_id}/executions/{execution_id}",
    response_model=ExecutionResponse,
)
def get_project_execution_endpoint(project_id: UUID, execution_id: UUID):
    try:
        return get_execution(project_id, execution_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ExecutionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
