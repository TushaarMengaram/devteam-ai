# DevTeam AI

DevTeam AI is an agentic software development platform. The backend is built with FastAPI, LangGraph, SQLAlchemy, PostgreSQL, and controlled workspace tools.

## Backend setup

1. Copy `.env.example` to the repository root as `.env`. Set `POSTGRES_PASSWORD` and the matching password in `DATABASE_URL`. Set `OPENAI_API_KEY` from your OpenAI API project to enable live agent runs. The key is read only by the backend and is never sent to the frontend.
2. Start PostgreSQL with `docker compose up -d postgres`.
3. From `backend/`, install the locked dependencies and apply migrations:

   ```powershell
   uv sync
   uv run alembic upgrade head
   ```

4. Start the API from `backend/`:

   ```powershell
   uv run uvicorn app.main:app --reload
   ```

The backend reads the repository-root `.env` regardless of its startup working directory. `MODEL_PROVIDER` defaults to `openai`, and `OPENAI_MODEL` defaults to `gpt-6.1-terra`; all five agents use this shared setting through LangChain's Responses API and structured output support. Change `OPENAI_MODEL` to a model enabled for your API project. ChatGPT subscriptions do not provide API credentials or guarantee access to API models. The backend can start without an API key for project and workspace features; task submission returns an actionable configuration error until one is configured.

The default project workspace root is `workspace/generated_projects/` at the repository root. Set `PROJECT_WORKSPACE_ROOT` to use another server-managed root. Clients cannot choose workspace paths.

## Project and execution API

- `POST /projects` creates a project and its isolated workspace. Body: `{"name":"My project","description":"Optional description"}`.
- `GET /projects` and `GET /projects/{project_id}` list or retrieve project metadata.
- `PATCH /projects/{project_id}` updates the name and/or description.
- `DELETE /projects/{project_id}` removes the project and workspace when it has no execution history. Projects with executions return `409` so the history remains intact.
- `GET /projects/{project_id}/files?path=.` lists files in the assigned workspace or a relative subdirectory.
- `GET /projects/{project_id}/files/content?path=src/main.py` reads a bounded range from a workspace file (`start_line` and `max_lines` are optional).
- `POST /projects/{project_id}/tasks` submits a task without accepting a workspace path. Body: `{"user_request":"Add input validation","current_task":"Validate submissions","max_iterations":10}`.
- `GET /projects/{project_id}/executions` lists project execution history. `offset` and `limit` support pagination.
- `GET /projects/{project_id}/executions/{execution_id}` retrieves an execution only when it belongs to that project.

Project and execution identifiers are UUIDs. Invalid identifiers return `422`; missing projects and project-scoped executions return `404`. Missing or inaccessible workspaces return `409`. Workspace traversal is rejected.

Interactive API documentation is available at `/docs` while the backend is running.

Task provider failures use explicit HTTP statuses (configuration/model access, authentication, rate limits, and provider availability) and safe error details. When an execution has already been created, the response includes `X-Execution-ID`; its failed status and safe error summary remain available in project execution history.

## Frontend setup

The React, TypeScript, and Vite client lives in `frontend/`. Start the backend first, then run:

```powershell
cd frontend
npm ci
npm run dev
```

Vite proxies `/api` requests to `http://127.0.0.1:8000` during development. Set `VITE_API_BASE_URL` when using another API base URL. Run `npm test` for the frontend component tests and `npm run build` to create the production bundle in `frontend/dist/`.

## Local startup commands

From the repository root, start each application in its own PowerShell terminal:

```powershell
Set-Location backend
uv run python -m uvicorn app.main:app --reload
```

```powershell
Set-Location frontend
npm run dev
```
