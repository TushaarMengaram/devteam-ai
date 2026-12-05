# Backend milestone status

## Workflow stabilization

The PM → Architect → Developer → QA → Reviewer graph shares structured state, routes QA and review feedback back to Developer, and bounds retry cycles. Reviewer decisions and execution results are persisted. Workspace tool paths remain restricted to the assigned project workspace.

## Project and workspace management

Projects use UUIDs and persist their name, description, relative workspace assignment, status, and timestamps. Creating a project creates a dedicated directory under the server-managed `workspace/generated_projects/` root. Clients cannot supply a workspace path. Workspace file listing delegates to the existing `list_files` tool; resolved paths are checked against the assigned project directory.

The API supports project creation, listing, retrieval, metadata updates, safe deletion, workspace file listing, project-scoped task submission, and project-scoped execution history. A project with execution history cannot be deleted, preserving its audit trail. Execution details include status, iteration count, timestamps, errors, and persisted workflow results. Stored result paths are normalized to the project-relative workspace identifier.

### Endpoints

- `POST /projects`
- `GET /projects`
- `GET /projects/{project_id}`
- `PATCH /projects/{project_id}`
- `DELETE /projects/{project_id}`
- `GET /projects/{project_id}/files?path=.`
- `POST /projects/{project_id}/tasks`
- `GET /projects/{project_id}/executions`
- `GET /projects/{project_id}/executions/{execution_id}`

## Database changes

Alembic revision `a71c9e2f4d31` adds the projects table, converts execution ownership to a UUID foreign key, and adds JSON execution results. Existing execution records are retained and associated with imported projects; imported projects with no verifiable workspace are marked `workspace_missing`.

The development database URL and PostgreSQL password are configured through the ignored local `.env`; `.env.example` contains placeholders only.

## Verification

- `uv run alembic upgrade head`: passed.
- `uv run alembic current`: `a71c9e2f4d31 (head)`.
- `uv run alembic check`: no new upgrade operations detected.
- Integration tests: **13 passed**.
- Complete backend test suite: **84 passed**.
- Coverage includes project CRUD, workspace creation and isolation, traversal rejection, invalid IDs, missing workspaces, task execution against the assigned workspace, execution-history ownership, result persistence, and workflow failure rollback/error persistence.

## Git baseline

Initial repository baseline: `b2ed3a8` (`Initial DevTeam AI backend baseline`). The initial commit excludes `.env`, virtual environments, caches, generated projects, and local database files. Project/workspace milestone changes are not committed yet.
