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


CALCULATOR_SOURCE = '''\
import argparse


def calculate(operation, left, right):
    if operation == "add":
        return left + right
    if operation == "subtract":
        return left - right
    if operation == "multiply":
        return left * right
    if operation == "divide":
        if right == 0:
            raise ValueError("division by zero")
        return left / right
    raise ValueError(f"unknown operation: {operation}")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("add", "subtract", "multiply", "divide"))
    parser.add_argument("left", type=float)
    parser.add_argument("right", type=float)
    args = parser.parse_args(argv)
    try:
        print(calculate(args.operation, args.left, args.right))
    except ValueError as error:
        parser.exit(1, f"error: {error}\\n")


if __name__ == "__main__":
    main()
'''

CALCULATOR_TESTS = '''\
import pytest
from calculator import calculate


@pytest.mark.parametrize(("operation", "left", "right", "expected"), [
    ("add", 2, 3, 5),
    ("subtract", 8, 3, 5),
    ("multiply", 4, 3, 12),
    ("divide", 8, 2, 4),
])
def test_calculate(operation, left, right, expected):
    assert calculate(operation, left, right) == expected


def test_division_by_zero_is_handled():
    with pytest.raises(ValueError, match="division by zero"):
        calculate("divide", 1, 0)
'''


def test_calculator_workflow_progresses_from_source_to_tests_and_review(tmp_path):
    workspace = tmp_path / "calculator-project"
    workspace.mkdir()
    workflow = build_workflow()

    requirements = Requirements(
        summary="Build a simple Python command-line calculator.",
        functional_requirements=[
            RequirementItem(id="FR-1", description="Support four arithmetic operations."),
            RequirementItem(id="FR-2", description="Handle division by zero."),
            RequirementItem(id="FR-3", description="Provide pytest coverage."),
        ],
        non_functional_requirements=[],
        acceptance_criteria=[
            AcceptanceCriterion(id="AC-1", description="All arithmetic operations work."),
            AcceptanceCriterion(id="AC-2", description="Division by zero fails clearly."),
            AcceptanceCriterion(id="AC-3", description="All tests pass."),
        ],
        assumptions=[],
        open_questions=[],
    )
    architecture = Architecture(
        architecture_style="Small Python CLI",
        technologies=["Python", "pytest"],
        components=[
            ArchitectureComponent(name="Calculator", responsibility="Implement arithmetic and CLI.", dependencies=[]),
        ],
        database=DatabaseDesign(technology="None", entities=[], notes=[]),
        api_endpoints=[],
        security_considerations=[],
        dependencies=["pytest"],
    )
    plan = [
        {"task_id": "implementation", "description": "Implement calculator operations and CLI.", "related_requirement": "FR-1, FR-2", "expected_output": "calculator.py with all operations and zero-division handling."},
        {"task_id": "tests", "description": "Create calculator unit tests.", "related_requirement": "FR-3", "expected_output": "pytest tests for operations and division by zero."},
        {"task_id": "run-tests", "description": "Run the calculator test suite.", "related_requirement": "AC-3", "expected_output": "A passing pytest result."},
        {"task_id": "verify", "description": "Verify the requested behavior and summarize the implementation.", "related_requirement": "AC-1, AC-2, AC-3", "expected_output": "Evidence-backed completion summary."},
    ]
    decisions = [
        DeveloperDecision(
            action="tool_call",
            reasoning="Create the calculator implementation for the active implementation task.",
            implementation_plan=plan,
            task_id="implementation",
            tool_call={"tool_name": "write_file", "arguments": {"workspace_path": str(workspace), "relative_path": "calculator.py", "content": CALCULATOR_SOURCE}},
        ),
        DeveloperDecision(
            action="tool_call",
            reasoning="The implementation was written; create the separate pytest file next.",
            task_id="tests",
            task_updates=[{"task_id": "implementation", "status": "completed", "observation": "calculator.py was created with all four operations and division-by-zero handling."}],
            tool_call={"tool_name": "write_file", "arguments": {"workspace_path": str(workspace), "relative_path": "test_calculator.py", "content": CALCULATOR_TESTS}},
        ),
        DeveloperDecision(
            action="tool_call",
            reasoning="The test artifact exists; execute the tests now.",
            task_id="run-tests",
            task_updates=[{"task_id": "tests", "status": "completed", "observation": "test_calculator.py covers the four operations and division by zero."}],
            tool_call={"tool_name": "run_tests", "arguments": {"workspace_path": str(workspace)}},
        ),
        DeveloperDecision(
            action="complete",
            reasoning="The implementation and generated tests are verified.",
            task_updates=[
                {"task_id": "run-tests", "status": "completed", "observation": "pytest executed and passed all five cases."},
                {"task_id": "verify", "status": "completed", "observation": "Source, tests, and test execution satisfy the supplied acceptance criteria."},
            ],
            message="Calculator implementation and tests are complete.",
        ),
    ]

    class FakePM:
        def __init__(self, _llm):
            pass

        def analyze(self, **_kwargs):
            return PMDecision(
                action="requirements_ready",
                reasoning="The calculator requirements are clear.",
                requirements=requirements,
            )

    class FakeArchitect:
        def __init__(self, _llm):
            pass

        def design(self, **_kwargs):
            return ArchitectDecision(
                action="architecture_ready",
                reasoning="A small Python CLI is sufficient.",
                architecture=architecture,
            )

    class FakeDeveloper:
        calls = 0
        contexts = []

        def __init__(self, _llm):
            pass

        def decide(self, **kwargs):
            FakeDeveloper.contexts.append(kwargs)
            decision = decisions[FakeDeveloper.calls]
            FakeDeveloper.calls += 1
            return decision

    class FakeQA:
        def __init__(self, _llm):
            pass

        def evaluate(self, *, test_results, **_kwargs):
            assert test_results["status"] == "passed"
            assert test_results["total"] >= 5
            assert test_results["return_code"] == 0
            return QADecision(
                action="tests_passed",
                reasoning="The actual pytest run passed.",
                test_results=ExecutionTestResult(
                    status="passed",
                    total=test_results["total"],
                    passed=test_results["passed"],
                    failed=0,
                    skipped=test_results["skipped"],
                    failures=[],
                    summary=test_results["summary"],
                ),
            )

    class FakeReviewer:
        def __init__(self, _llm):
            pass

        def review(self, *, qa_result, test_results, **_kwargs):
            assert qa_result["status"] == "passed"
            assert test_results["return_code"] == 0
            return ReviewDecision(
                action="approved",
                reasoning="Implementation and objective test evidence meet acceptance criteria.",
                issues=[],
                summary="Approved.",
            )

    with (
        patch("app.graph.nodes.get_llm", return_value=object()),
        patch("app.graph.nodes.ProductManagerAgent", FakePM),
        patch("app.graph.nodes.ArchitectAgent", FakeArchitect),
        patch("app.graph.nodes.DeveloperAgent", FakeDeveloper),
        patch("app.graph.nodes.QAAgent", FakeQA),
        patch("app.graph.nodes.ReviewerAgent", FakeReviewer),
    ):
        result = workflow.invoke(
            {
                "project_id": "calculator-progress-test",
                "user_request": "Build a simple Python command-line calculator with tests.",
                "workspace_path": str(workspace),
                "current_task": "Build a simple Python command-line calculator.",
                "iteration_count": 0,
                "qa_retry_count": 0,
                "review_retry_count": 0,
                "max_iterations": 10,
                "max_repeated_actions": 2,
                "status": "running",
                "tool_calls": [],
                "implementation_plan": [],
            }
        )

    assert (workspace / "calculator.py").is_file()
    assert (workspace / "test_calculator.py").is_file()
    assert result["status"] == "completed"
    assert result["qa_result"]["status"] == "passed"
    assert result["review_result"]["action"] == "approved"
    assert result["iteration_count"] == 4
    assert all(task["status"] == "completed" for task in result["implementation_plan"])
    assert [call["tool_name"] for call in result["tool_calls"]] == [
        "write_file", "write_file", "run_tests", "run_tests"
    ]
    assert result["tool_calls"][2]["result"]["data"]["return_code"] == 0
    assert result["tool_calls"][3]["phase"] == "qa"
    assert "requirements" in FakeDeveloper.contexts[0]
    assert "architecture" in FakeDeveloper.contexts[0]
    assert FakeDeveloper.contexts[1]["tool_history"]
    assert FakeDeveloper.contexts[1]["implementation_plan"]
