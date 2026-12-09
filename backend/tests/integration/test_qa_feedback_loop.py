from unittest.mock import patch

from app.graph.workflow import build_workflow
from app.models.schemas import (
    AcceptanceCriterion,
    APIEndpoint,
    ArchitectDecision,
    Architecture,
    ArchitectureComponent,
    DatabaseDesign,
    DeveloperDecision,
    ExecutionTestResult,
    PMDecision,
    QADecision,
    RequirementItem,
    Requirements,
    ReviewDecision,
)


def make_state():
    return {
        "project_id": "test-project",
        "user_request": "Build a todo application.",
        "workspace_path": "tests/fixtures/workspace",
        "current_task": "Implement todo functionality.",
        "iteration_count": 0,
        "qa_retry_count": 0,
        "max_iterations": 3,
        "status": "running",
        "tool_calls": [],
    }


def make_pm_decision():
    return PMDecision(
        action="requirements_ready",
        reasoning="The request is sufficiently defined.",
        requirements=Requirements(
            summary="Build a todo application.",
            functional_requirements=[
                RequirementItem(
                    id="FR-1",
                    description="Users can create todos.",
                ),
                RequirementItem(
                    id="FR-2",
                    description="Users can delete todos.",
                ),
            ],
            non_functional_requirements=[],
            acceptance_criteria=[
                AcceptanceCriterion(
                    id="AC-1",
                    description="Users can create and delete todos.",
                ),
            ],
            assumptions=[],
            open_questions=[],
        ),
    )


def make_architect_decision():
    return ArchitectDecision(
        action="architecture_ready",
        reasoning="The requirements are sufficient.",
        architecture=Architecture(
            architecture_style="Layered REST API",
            technologies=["Python", "FastAPI"],
            components=[
                ArchitectureComponent(
                    name="Todo API",
                    responsibility="Handle todo operations.",
                    dependencies=[],
                ),
            ],
            database=DatabaseDesign(
                technology="PostgreSQL",
                entities=["Todo"],
                notes=[],
            ),
            api_endpoints=[
                APIEndpoint(
                    method="POST",
                    path="/todos",
                    purpose="Create a todo.",
                ),
            ],
            security_considerations=[],
            dependencies=[],
        ),
    )


def make_failed_qa_decision():
    return QADecision(
        action="tests_failed",
        reasoning="One test failed.",
        test_results=ExecutionTestResult(
            status="failed",
            total=3,
            passed=2,
            failed=1,
            skipped=0,
            failures=["test_create_todo failed"],
            summary="2 passed, 1 failed.",
        ),
        message="The implementation requires a fix.",
    )


def make_passed_qa_decision():
    return QADecision(
        action="tests_passed",
        reasoning="All tests passed after the fix.",
        test_results=ExecutionTestResult(
            status="passed",
            total=3,
            passed=3,
            failed=0,
            skipped=0,
            failures=[],
            summary="3 passed, 0 failed.",
        ),
        message="QA validation passed.",
    )


def make_approved_review_decision():
    return ReviewDecision(
        action="approved",
        reasoning="The implementation satisfies the requirements.",
        issues=[],
        summary="Implementation approved.",
        message="Review passed.",
    )


def test_qa_failure_routes_back_to_developer_and_then_passes():
    workflow = build_workflow()

    developer_calls = []

    class FakePM:
        def __init__(self, _llm):
            pass

        def analyze(self, **kwargs):
            return make_pm_decision()

    class FakeArchitect:
        def __init__(self, _llm):
            pass

        def design(self, **kwargs):
            return make_architect_decision()

    class FakeDeveloper:
        calls = 0

        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            developer_calls.append(kwargs)
            pending = [
                task for task in (kwargs.get("implementation_plan") or [])
                if task["status"] == "pending"
            ]
            if pending:
                task_id = pending[0]["task_id"]
                plan = None
            else:
                task_id = f"feedback-{FakeDeveloper.calls}"
                plan = [{
                    "task_id": task_id,
                    "description": "Address the latest QA or reviewer feedback.",
                    "expected_output": "Updated implementation ready for validation.",
                }]
            FakeDeveloper.calls += 1
            return DeveloperDecision(
                action="complete",
                reasoning="Implementation is ready for QA.",
                message="Implementation completed.",
                implementation_plan=plan,
                task_updates=[{
                    "task_id": task_id,
                    "status": "completed",
                    "observation": "Updated implementation in response to feedback.",
                }],
            )

    class FakeQA:
        calls = 0

        def __init__(self, _llm):
            pass

        def evaluate(self, **kwargs):
            FakeQA.calls += 1

            if FakeQA.calls == 1:
                return make_failed_qa_decision()

            return make_passed_qa_decision()

    class FakeReviewer:
        calls = 0

        def __init__(self, _llm):
            pass

        def review(self, **kwargs):
            assert "user_request" in kwargs
            assert "requirements" in kwargs
            assert "architecture" in kwargs
            assert "test_results" in kwargs
            assert "tool_calls" in kwargs

            FakeReviewer.calls += 1
            if FakeReviewer.calls == 1:
                return ReviewDecision(
                    action="changes_required",
                    reasoning="A minor requirement is missing.",
                    issues=[
                        {
                            "category": "requirements",
                            "severity": "medium",
                            "description": "Todo titles are not validated.",
                            "recommendation": "Reject blank todo titles.",
                        }
                    ],
                    summary="Changes are required.",
                    message="Reject blank todo titles.",
                )
            return make_approved_review_decision()

    test_execution = {
        "success": True,
        "tool_name": "run_tests",
        "data": {
            "status": "passed",
            "return_code": 0,
            "total": 3,
            "passed": 3,
            "failed": 0,
            "skipped": 0,
            "failures": [],
        },
    }

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.ProductManagerAgent", FakePM),
        patch("app.graph.nodes.ArchitectAgent", FakeArchitect),
        patch("app.graph.nodes.DeveloperAgent", FakeDeveloper),
        patch("app.graph.nodes.QAAgent", FakeQA),
        patch("app.graph.nodes.ReviewerAgent", FakeReviewer),
        patch(
            "app.graph.nodes.execute_tool",
            return_value=test_execution,
        ),
    ):
        result = workflow.invoke(make_state())

    assert result["status"] == "completed", (
        result.get("last_error"), result.get("last_decision"),
        result.get("qa_result"), result.get("implementation_plan"),
    )
    assert result["iteration_count"] == 3

    # Developer was called after QA feedback and Reviewer feedback.
    assert len(developer_calls) == 3

    # The second Developer invocation received QA feedback.
    second_observation = developer_calls[1]["previous_observation"]

    assert second_observation["qa_result"]["status"] == "failed"
    assert "test_create_todo failed" in second_observation["qa_evaluation"]["test_results"]["failures"]

    reviewer_observation = developer_calls[2]["previous_observation"]
    assert "Reject blank todo titles" in reviewer_observation["reviewer_feedback"]["message"]

    assert FakeQA.calls == 3
    assert FakeReviewer.calls == 2

    # QA passed on the second attempt, so Reviewer should approve.
    assert "review_result" in result
    assert result["review_result"]["action"] == "approved"

    # The Reviewer is the final decision-maker.
    assert result["last_decision"]["action"] == "approved"


def test_qa_failure_stops_at_max_iterations():
    workflow = build_workflow()

    state = make_state()
    state["max_iterations"] = 1

    developer_calls = []

    class FakePM:
        def __init__(self, _llm):
            pass

        def analyze(self, **kwargs):
            return make_pm_decision()

    class FakeArchitect:
        def __init__(self, _llm):
            pass

        def design(self, **kwargs):
            return make_architect_decision()

    class FakeDeveloper:
        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            developer_calls.append(kwargs)

            return DeveloperDecision(
                action="complete",
                reasoning="Implementation is ready for QA.",
                message="Implementation completed.",
                implementation_plan=[{
                    "task_id": "todo-implementation",
                    "description": "Implement and validate the todo application.",
                    "expected_output": "Working todo application.",
                }],
                task_updates=[{
                    "task_id": "todo-implementation",
                    "status": "completed",
                    "observation": "Implementation is ready for QA.",
                }],
            )

    class FakeQA:
        def __init__(self, _llm):
            pass

        def evaluate(self, **kwargs):
            return make_failed_qa_decision()

    class FakeReviewer:
        def __init__(self, _llm):
            pass

        def review(self, **kwargs):
            return make_approved_review_decision()

    test_execution = {
        "success": True,
        "tool_name": "run_tests",
        "data": {
            "status": "failed",
            "total": 3,
            "passed": 2,
            "failed": 1,
            "skipped": 0,
            "failures": ["test_create_todo failed"],
        },
    }

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.ProductManagerAgent", FakePM),
        patch("app.graph.nodes.ArchitectAgent", FakeArchitect),
        patch("app.graph.nodes.DeveloperAgent", FakeDeveloper),
        patch("app.graph.nodes.QAAgent", FakeQA),
        patch("app.graph.nodes.ReviewerAgent", FakeReviewer),
        patch(
            "app.graph.nodes.execute_tool",
            return_value=test_execution,
        ),
    ):
        result = workflow.invoke(state)

    assert result["status"] == "terminated"
    assert result["iteration_count"] == 1
    assert result["last_error"] == "Maximum iteration limit reached."

    # The workflow must not call Developer again after the limit.
    assert len(developer_calls) == 1
