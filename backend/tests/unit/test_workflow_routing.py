from app.graph.routing import (
    route_after_developer,
    route_after_qa,
    route_after_reviewer,
)


def test_route_complete():
    state = {
        "last_decision": {
            "action": "complete",
        },
        "status": "completed",
    }

    assert route_after_developer(state) == "complete"


def test_route_tool_call():
    state = {
        "last_decision": {
            "action": "tool_call",
        },
        "status": "running",
        "last_error": None,
    }

    assert route_after_developer(state) == "tool"


def test_route_terminated():
    state = {
        "last_decision": {
            "action": "tool_call",
        },
        "status": "terminated",
        "last_error": "Maximum iteration limit reached.",
    }

    assert route_after_developer(state) == "terminate"


def test_route_failure():
    state = {
        "last_decision": {
            "action": "fail",
        },
        "status": "failed",
        "last_error": "Unable to complete task.",
    }

    assert route_after_developer(state) == "fail"


def test_route_missing_decision():
    state = {}

    assert route_after_developer(state) == "fail"
    assert state["status"] == "failed"


def test_route_after_reviewer_terminates_at_retry_limit():
    state = {
        "status": "terminated",
        "review_result": {"action": "changes_required"},
        "last_error": "Maximum review iteration limit reached.",
    }

    assert route_after_reviewer(state) == "terminate"


def test_qa_cannot_route_to_reviewer_when_executed_tests_failed():
    state = {
        "status": "running",
        "qa_result": {"status": "passed"},
        "test_results": {"status": "failed", "return_code": 1},
    }

    assert route_after_qa(state) == "developer"
