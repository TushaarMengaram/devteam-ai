from unittest.mock import Mock

import pytest
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from app.agents.product_manager import ProductManagerAgent
from app.llm.config import settings
from app.llm.errors import StructuredOutputError
from app.models.schemas import (
    AcceptanceCriterion,
    PMDecision,
    RequirementItem,
    Requirements,
)


def test_product_manager_returns_requirements():
    llm = Mock()

    structured_llm = Mock()

    structured_llm.invoke.return_value = PMDecision(
        action="requirements_ready",
        reasoning="The request contains enough information.",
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
                    description="The application should validate user input.",
                )
            ],
            acceptance_criteria=[
                AcceptanceCriterion(
                    id="AC-1",
                    description="A created todo appears in the user's todo list.",
                )
            ],
            assumptions=[],
            open_questions=[],
        ),
        message="Requirements are ready.",
    )

    llm.with_structured_output.return_value = structured_llm

    agent = ProductManagerAgent(llm)

    result = agent.analyze(
        "Build a todo application where users can create and delete todos."
    )

    assert result.action == "requirements_ready"
    assert result.requirements is not None
    assert result.requirements.summary == "Build a todo application."
    assert len(result.requirements.functional_requirements) == 2

    llm.with_structured_output.assert_called_once()
    structured_llm.invoke.assert_called_once()


def test_product_manager_can_request_clarification():
    llm = Mock()

    structured_llm = Mock()

    structured_llm.invoke.return_value = PMDecision(
        action="needs_clarification",
        reasoning="The target platform is unspecified.",
        requirements=None,
        message="Please specify whether this should be a web or mobile application.",
    )

    llm.with_structured_output.return_value = structured_llm

    agent = ProductManagerAgent(llm)

    result = agent.analyze("Build an application for managing employees.")

    assert result.action == "needs_clarification"
    assert result.requirements is None
    assert result.message is not None


def test_requirements_ready_rejects_null_requirements():
    with pytest.raises(ValidationError, match="requirements is required"):
        PMDecision.model_validate(
            {
                "action": "requirements_ready",
                "reasoning": "Enough information was provided.",
                "requirements": None,
                "message": None,
            }
        )


def test_requirements_ready_rejects_missing_requirements_field():
    with pytest.raises(ValidationError, match="requirements"):
        PMDecision.model_validate(
            {
                "action": "requirements_ready",
                "reasoning": "Enough information was provided.",
                "message": None,
            }
        )


def test_requirements_object_rejects_missing_nested_list_fields():
    with pytest.raises(ValidationError, match="functional_requirements"):
        Requirements.model_validate({"summary": "Build a todo application."})


def test_product_manager_retries_invalid_output_and_accepts_valid_response(monkeypatch):
    monkeypatch.setattr(settings, "model_provider", "ollama")
    response = PMDecision(
        action="requirements_ready",
        reasoning="The request is sufficiently detailed.",
        requirements=Requirements(
            summary="Build a todo application.",
            functional_requirements=[],
            non_functional_requirements=[],
            acceptance_criteria=[],
            assumptions=[],
            open_questions=[],
        ),
        message=None,
    )
    attempts = 0

    def invoke(_):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OutputParserException("Invalid json output")
        return response

    model = RunnableLambda(invoke)
    llm = Mock()
    llm.with_structured_output.return_value = model

    result = ProductManagerAgent(llm).analyze("Build a todo application.")

    assert result.requirements.summary == "Build a todo application."
    assert attempts == 2


def missing_requirements_parser_error():
    with pytest.raises(ValidationError) as validation_error:
        PMDecision.model_validate(
            {
                "action": "requirements_ready",
                "reasoning": "Enough information was provided.",
                "message": None,
            }
        )
    parser_error = OutputParserException("Pydantic schema validation failed")
    parser_error.__cause__ = validation_error.value
    return parser_error


@pytest.mark.parametrize(
    "invalid_response, expected_field",
    [
        (
            OutputParserException("Invalid json output"),
            "malformed JSON",
        ),
        (missing_requirements_parser_error(), "requirements"),
    ],
)
def test_product_manager_reports_clear_error_after_retries_exhausted(
    monkeypatch, invalid_response, expected_field
):
    monkeypatch.setattr(settings, "model_provider", "ollama")
    attempts = 0

    def invoke(_):
        nonlocal attempts
        attempts += 1
        raise invalid_response

    llm = Mock()
    llm.with_structured_output.return_value = RunnableLambda(invoke)
    agent = ProductManagerAgent(llm)

    with pytest.raises(StructuredOutputError) as error:
        agent.analyze("Build a todo application.")

    assert attempts == 2
    assert "Product Manager" in str(error.value)
    assert expected_field in str(error.value)
