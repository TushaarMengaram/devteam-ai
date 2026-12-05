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
- `GET /projects/{project_id}/files/content?path=...&start_line=1&max_lines=200`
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

## React frontend milestone

The React + TypeScript + Vite client uses React Router for navigation and TanStack Query for API state. It connects to the existing FastAPI routes through a typed API client and Vite `/api` development proxy. The UI uses live API data, not placeholder project or execution records.

### Screens

- Dashboard with project summary, recent execution history, and API health.
- Projects list with search and project creation.
- Project detail with metadata updates/deletion, assigned workspace file browsing and bounded file preview, task submission, and project execution history.
- Execution details with persisted status, timestamps, iteration counts, errors, QA/review summaries, and recorded result metadata.
- Recent executions across projects, assembled from the existing project-scoped history API.

The workspace file-content route delegates to the existing secure filesystem reader and applies bounded line ranges so file previews do not expose host paths.

### Frontend verification

- Vitest + React Testing Library: **6 passed** (loading, empty/error states, dashboard, project creation, task submission and persisted execution details, workspace file preview).
- `npm run build`: passed; TypeScript and Vite production build completed.
- Backend regression after adding bounded workspace file reading: **84 passed**.
- PostgreSQL integration tests run independently: **13 passed**.

## Git milestones

- `b2ed3a8` — initial backend baseline.
- `c46cfb8` — project and workspace management APIs.
- `fd4704b` — React frontend and bounded workspace file-content API.
