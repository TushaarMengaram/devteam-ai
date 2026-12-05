from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    project_id: str
    execution_id: str
    user_request: str
    workspace_path: str

    current_task: str
    requirements: dict[str, Any]
    files_changed: list[str]
    tool_calls: list[dict[str, Any]]
    architecture: dict[str, Any]
    test_results: dict[str, Any]
    qa_result: dict[str, Any]
    last_error: str | None
    qa_retry_count: int
    iteration_count: int
    max_iterations: int
    review_result: dict[str, Any]
    review_retry_count: int
    status: str

    last_decision: dict[str, Any]
    last_observation: dict[str, Any]
