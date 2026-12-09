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


def test_full_workflow_passes_shared_state_between_agents():
    workflow = build_workflow()

    pm_decision = PMDecision(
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
            non_functional_requirements=[
                RequirementItem(
                    id="NFR-1",
                    description="The application must validate user input.",
                ),
            ],
            acceptance_criteria=[
                AcceptanceCriterion(
                    id="AC-1",
                    description="A user can create and delete a todo.",
                ),
            ],
            assumptions=[],
            open_questions=[],
        ),
        message="Requirements are ready.",
    )

    architect_decision = ArchitectDecision(
        action="architecture_ready",
        reasoning="The requirements are sufficient for architecture design.",
        architecture=Architecture(
            architecture_style="Layered REST API",
            technologies=["Python", "FastAPI", "PostgreSQL"],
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
                APIEndpoint(
                    method="DELETE",
                    path="/todos/{todo_id}",
                    purpose="Delete a todo.",
                ),
            ],
            security_considerations=[],
            dependencies=[],
        ),
        message="Architecture is ready.",
    )

    developer_decision = DeveloperDecision(
        action="complete",
        reasoning=(
            "The implementation requirements and architecture are available."
        ),
        message="Task completed.",
        implementation_plan=[{
            "task_id": "todo-implementation",
            "description": "Implement the todo application.",
            "expected_output": "Working todo application and tests.",
        }],
        task_updates=[{
            "task_id": "todo-implementation",
            "status": "completed",
            "observation": "Implementation and tests are ready for QA.",
        }],
    )

    qa_decision = QADecision(
        action="tests_passed",
        reasoning="All tests passed successfully.",
        test_results=ExecutionTestResult(
            status="passed",
            total=2,
            passed=2,
            failed=0,
            skipped=0,
            failures=[],
            summary="All tests passed.",
        ),
        message="QA validation passed.",
    )

    review_decision = ReviewDecision(
        action="approved",
        reasoning=(
            "The implementation satisfies the requirements, "
            "architecture, and QA validation."
        ),
        issues=[],
        summary="Implementation approved.",
        message="Review completed successfully.",
    )

    class FakePM:
        def __init__(self, _llm):
            pass

        def analyze(self, **kwargs):
            return pm_decision

    class FakeArchitect:
        def __init__(self, _llm):
            pass

        def design(self, **kwargs):
            assert "requirements" in kwargs
            assert (
                kwargs["requirements"]["summary"]
                == "Build a todo application."
            )
            return architect_decision

    class FakeDeveloper:
        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            assert kwargs["user_request"] == "Build a todo application."
            return developer_decision

    class FakeQA:
        def __init__(self, _llm):
            pass

        def evaluate(self, **kwargs):
            assert "test_results" in kwargs
            assert "requirements" in kwargs
            assert (
                kwargs["requirements"]["summary"]
                == "Build a todo application."
            )
            return qa_decision

    class FakeReviewer:
        def __init__(self, _llm):
            pass

        def review(self, **kwargs):
            assert "user_request" in kwargs
            assert "requirements" in kwargs
            assert "architecture" in kwargs
            assert "test_results" in kwargs
            assert "tool_calls" in kwargs

            assert (
                kwargs["user_request"]
                == "Build a todo application."
            )

            assert (
                kwargs["requirements"]["summary"]
                == "Build a todo application."
            )

            assert (
                kwargs["architecture"]["architecture_style"]
                == "Layered REST API"
            )

            assert kwargs["test_results"]["status"] == "passed"

            return review_decision

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.ProductManagerAgent", FakePM),
        patch("app.graph.nodes.ArchitectAgent", FakeArchitect),
        patch("app.graph.nodes.DeveloperAgent", FakeDeveloper),
        patch("app.graph.nodes.QAAgent", FakeQA),
        patch("app.graph.nodes.ReviewerAgent", FakeReviewer),
        patch(
            "app.graph.nodes.execute_tool",
            return_value={
                "success": True,
                "data": {
                    "status": "passed",
                    "return_code": 0,
                    "total": 2,
                    "passed": 2,
                    "failed": 0,
                    "skipped": 0,
                    "failures": [],
                },
            },
        ),
    ):
        result = workflow.invoke(
            {
                "project_id": "full-workflow-test",
                "user_request": "Build a todo application.",
                "workspace_path": "tests/fixtures/workspace",
                "current_task": "Build the todo application",
                "iteration_count": 0,
                "qa_retry_count": 0,
                "max_iterations": 10,
                "status": "running",
                "tool_calls": [],
            }
        )

    assert result["status"] == "completed", result.get("last_error")

    assert "requirements" in result
    assert result["requirements"]["summary"] == "Build a todo application."

    assert "architecture" in result
    assert (
        result["architecture"]["architecture_style"]
        == "Layered REST API"
    )

    assert "qa_result" in result
    assert result["qa_result"]["status"] == "passed"

    assert "review_result" in result
    assert result["review_result"]["action"] == "approved"

    assert result["last_decision"]["action"] == "approved"
