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

## Local Ollama provider

- Added the official `langchain-ollama` integration. Ollama is now the default provider with `qwen2.5-coder:3b`; OpenAI remains available through an explicit `LLM_PROVIDER=openai` setting.
- All agents continue to share the central LLM factory and Pydantic structured-output schemas. Local structured parsing retries malformed output once; the developer agent's validated decisions still pass through the existing allowlisted tool dispatcher.
- Ollama is not contacted and model weights are not downloaded during backend startup. Missing service and missing model errors return safe setup instructions.
- Tuned defaults for modest local hardware: 4K context, 2048 generated tokens, temperature 0, and 180-second request timeout (all configurable).
- LangChain's current integration documentation marks `ChatOllama` structured output and tool calling as supported. The local Ollama endpoint was not available during this verification, so no live inference is claimed.
- Product Manager structured-output regression tests cover valid output, `requirements: null`, an omitted requirements key, omitted nested fields, malformed output, successful retry, and exhausted retries with an agent-specific error.
- Developer tool-call output now enforces action-dependent fields and validates registered tool names, required arguments, extra fields, and argument types against the existing tool registry. Structured-output retries include validation feedback; exhausted retries raise a safe Developer-specific error. Tool failures remain bounded and are exposed in the next Developer observation.
- Developer schema/agent, structured-output, tool-node, registry, developer workflow, and QA feedback-loop checks: **34 passed**.
- Full backend suite (`uv run pytest -q --tb=no`): **108 passed, 10 failed, 2 skipped**. The 10 failures are database-backed tests that time out connecting to PostgreSQL at `127.0.0.1:5432`; no database tests were changed or skipped.
- Integration portion of that full run: **5 passed, 9 failed, 2 skipped**. The 9 database-backed tests are blocked by PostgreSQL being unavailable; the two skips are the opt-in live Product Manager and Developer Ollama tests.
- No Ollama executable was available and `localhost:11434` was closed during verification. The live Product Manager and Developer responses therefore remain unverified; no model download was attempted.
- Frontend regression tests: **7 passed**. `npm run build`: passed.

## Developer progress and workflow completion stabilization

- The calculator execution repeated successful `write_file` requests because the Developer received only the latest observation, while LangGraph state had no implementation plan or duplicate-action tracking. A successful write was not linked to a task or treated differently from project completion.
- Developer decisions now create a bounded structured implementation plan. Tasks retain requirement links, expected outputs, status, and recent observations; tool calls record their task ID and actual result. The Developer receives requirements, architecture, plan status, a bounded recent tool history, previous errors/QA/Reviewer feedback, and the remaining iteration budget.
- Equivalent consecutive tool requests are fingerprinted using canonical JSON arguments. Redundant requests are recorded as rejected (`executed: false`, `success: false`) and returned to the Developer; repeated attempts terminate after the configurable `max_repeated_actions` limit (default 2, request bounds 1–5). A changed write is allowed, an already-identical file is reported unchanged, and a failed tool may be retried once with identical arguments.
- Developer completion proceeds to QA only when every planned task is complete. Tool failures return to Developer, QA and Reviewer feedback create pending follow-up tasks, and the graph retains its existing global iteration and retry limits. QA routing uses actual test execution status, exit code, and a nonzero discovered test count; Reviewer approval is rejected without passing QA evidence. Test output and agent context are bounded and redact common credential patterns.
- Workflow execution now streams state snapshots and persists the last available state when a later node raises, including partial plan, tool history, and accurate iteration count. The new state is stored in the existing execution JSON result; no database migration was required.
- A deterministic calculator end-to-end regression creates `calculator.py` and `test_calculator.py`, executes the generated five pytest cases, then runs QA and Reviewer. It asserts persisted-in-state outputs and task progression without repeated writes.
- Focused workflow, agent, tool, filesystem, QA, Reviewer, and context tests: **39 passed**. Focused PostgreSQL workflow persistence and project API tests: **7 passed**.
- Complete backend suite: **133 passed, 2 skipped** (`uv run pytest -q --tb=short`). The two skipped tests are opt-in live Ollama checks; no live model inference was claimed.
- Frontend verification after the additive task-request schema update: **7 passed** (`npm test`); production build passed (`npm run build`).
- `git diff --check`: run for this milestone (see latest verification report in the associated task completion summary).
- No commit was created. The worktree already contained uncommitted Ollama/provider changes before this milestone; those changes and unrelated prior edits remain uncommitted.

### Security follow-up

The existing `run_command` tool still allowlists the Python executable while accepting caller-supplied arguments. `shell=False` prevents shell-string interpretation, but does not sandbox Python code from host filesystem or process access. This milestone did not broaden that command allowlist or change the execution boundary. Treat OS-level subprocess containment as a separate security remediation; workspace path checks alone do not provide process isolation.
