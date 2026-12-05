# Workflow stabilization

## Completed in this milestone

- Fixed the full workflow test setup. It now supplies successful structured test output to the QA agent instead of launching pytest in a workspace directory that does not exist.
- Passed reviewer feedback to the Developer Agent alongside the latest tool observation and QA result.
- Counted review cycles and terminate after the configured iteration limit when the Reviewer continues to request changes.
- Report a missing command workspace directly, rather than misreporting it as a missing executable.
- Added a workflow check that exercises QA feedback, Reviewer feedback, and final approval through shared state.

## Verification

The focused graph and routing checks pass. A full suite run reached the workflow service test after 62 tests had passed, then stalled while the service initialized its PostgreSQL-backed execution record. Run database integration tests with PostgreSQL available and configured before treating the full suite as verified.

## Remaining backend work

The review loop is now bounded independently by `max_iterations`; a later milestone should unify the overall workflow iteration budget and persist structured transition and agent activity history. Project management, frontend, approval checkpoints, retrieval, and observability remain unimplemented milestones.

## PostgreSQL verification (2026-12-06)

### Diagnosis and fixes

- Initial database checks were blocked by the command sandbox. With local database access enabled, the PostgreSQL 18.6 service on port 5432 was reachable and the requested migration command succeeded.
- The first database-backed run exposed a real success-path bug: `execute_developer_task()` referenced `Execution` after its import had been removed. The service now updates the ORM record returned by `create_execution()` directly, avoiding the redundant lookup.
- Failure handling rolls back before attempting to persist a failed execution and preserves the original exception if that persistence also fails.
- Added a real-PostgreSQL integration case that triggers a workflow exception and verifies the execution is persisted as failed with the original error.
- `DATABASE_URL` is configurable; the default uses IPv4 loopback. `DATABASE_CONNECT_TIMEOUT` is configurable and defaults to five seconds.
- Repository test cleanup now closes the session even if setup fails before returning an execution record.

### Verification results

- `uv run alembic upgrade head`: passed against PostgreSQL 18.6. `alembic current` reports revision `dec0fa0bcf0b`.
- PostgreSQL integration tests: **4 passed** in 4.44 seconds, covering connectivity, repository create/update, successful workflow persistence, and failure rollback/error persistence.
- Complete backend suite: **78 passed** in 16.05 seconds.
- No database-backed test was skipped, mocked, or weakened. The failure-path test uses the real database and stubs only the workflow invocation to trigger a deterministic exception.

### Git setup

Initialized an empty Git repository. `.gitignore` now excludes local environment files (while allowing `.env.example`), virtual environments, caches, build output, generated projects, logs, and local database files. No files were staged or committed.
