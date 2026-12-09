from app.graph.state import AgentState


def route_after_developer(state: AgentState):
    decision = state.get("last_decision")

    if not decision:
        state["status"] = "failed"
        state["last_error"] = "Developer produced no decision."
        return "fail"

    if state.get("status") == "terminated":
        return "terminate"
    if state.get("status") == "failed":
        return "fail"

    action = decision.get("action")

    if action == "tool_call":
        return "tool"

    if action == "complete":
        if any(
            task.get("status") != "completed"
            for task in state.get("implementation_plan", [])
        ):
            return "continue"
        return "complete"

    if action in ("fail", "needs_clarification"):
        return "fail"

    state["status"] = "failed"
    state["last_error"] = f"Unknown developer action: {action}"
    return "fail"


def route_after_tool(state: AgentState):
    if state.get("status") == "terminated":
        return "terminate"
    if state.get("status") == "failed":
        return "fail"
    return "developer"


def route_after_qa(state: AgentState):
    # QA node may have already terminated the workflow
    # because the maximum retry limit was reached.
    if state.get("status") == "terminated":
        return "terminate"

    qa_result = state.get("qa_result")

    if not qa_result:
        state["status"] = "failed"
        state["last_error"] = "QA produced no result."
        return "fail"

    if (
        qa_result.get("status") == "passed"
        and state.get("test_results", {}).get("status") == "passed"
    ):
        return "complete"

    # QA failed, but the retry limit has not been reached.
    return "developer"

def route_after_reviewer(state: AgentState):
    if state.get("status") == "terminated":
        return "terminate"

    review_result = state.get("review_result")

    if not review_result:
        state["status"] = "failed"
        state["last_error"] = "Reviewer produced no result."
        return "fail"

    action = review_result.get("action")

    if action == "approved":
        if state.get("qa_result", {}).get("status") != "passed":
            state["status"] = "failed"
            state["last_error"] = "Reviewer approval requires passing QA evidence."
            return "fail"
        return "complete"

    if action == "changes_required":
        return "developer"

    state["status"] = "failed"
    state["last_error"] = (
        f"Unknown reviewer action: {action}"
    )
    return "fail"
