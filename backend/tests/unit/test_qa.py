from unittest.mock import Mock

from app.agents.qa import QAAgent
from app.models.schemas import QADecision, ExecutionTestResult


def test_qa_reports_passed_tests():
    llm = Mock()
    structured_llm = Mock()

    structured_llm.invoke.return_value = QADecision(
        action="tests_passed",
        reasoning="All tests passed successfully.",
        test_results=ExecutionTestResult(
            status="passed",
            total=5,
            passed=5,
            failed=0,
            skipped=0,
            failures=[],
            summary="All tests passed.",
        ),
        message="Implementation passed validation.",
    )

    llm.with_structured_output.return_value = structured_llm

    agent = QAAgent(llm)

    result = agent.evaluate(
        test_results={
            "status": "passed",
            "total": 5,
            "passed": 5,
            "failed": 0,
        },
        requirements={
            "acceptance_criteria": [
                {
                    "id": "AC-1",
                    "description": "Users can create todos.",
                }
            ]
        },
    )

    assert result.action == "tests_passed"
    assert result.test_results.status == "passed"
    assert result.test_results.passed == 5
    assert result.test_results.failed == 0

    structured_llm.invoke.assert_called_once()


def test_qa_reports_failed_tests():
    llm = Mock()
    structured_llm = Mock()

    structured_llm.invoke.return_value = QADecision(
        action="tests_failed",
        reasoning="Two tests failed.",
        test_results=ExecutionTestResult(
            status="failed",
            total=5,
            passed=3,
            failed=2,
            skipped=0,
            failures=[
                "test_create_todo failed",
                "test_delete_todo failed",
            ],
            summary="Two tests failed.",
        ),
        message="The implementation requires fixes.",
    )

    llm.with_structured_output.return_value = structured_llm

    agent = QAAgent(llm)

    result = agent.evaluate(
        test_results={
            "status": "failed",
            "total": 5,
            "passed": 3,
            "failed": 2,
        },
        requirements={},
    )

    assert result.action == "tests_failed"
    assert result.test_results.status == "failed"
    assert result.test_results.failed == 2
    assert len(result.test_results.failures) == 2