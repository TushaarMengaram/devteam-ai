from app.graph.state import AgentState
from app.models.enums import WorkflowStatus


def test_agent_state_can_be_created():
    state: AgentState = {
        "project_id": "test-project",
        "user_request": "Add a divide function",
        "workspace_path": "/workspace/test-project",
        "current_task": "Implement divide function",
        "files_changed": [],
        "tool_calls": [],
        "test_results": {},
        "last_error": None,
        "iteration_count": 0,
        "max_iterations": 5,
        "status": WorkflowStatus.PENDING.value,
    }

    assert state["project_id"] == "test-project"
    assert state["iteration_count"] == 0
    assert state["max_iterations"] == 5
    assert state["status"] == "pending"