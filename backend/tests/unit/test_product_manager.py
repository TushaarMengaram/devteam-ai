from unittest.mock import Mock

from app.agents.product_manager import ProductManagerAgent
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