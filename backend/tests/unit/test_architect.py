from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.agents.architect import ArchitectAgent
from app.models.schemas import (
    ArchitectDecision,
    Architecture,
    ArchitectureComponent,
    APIEndpoint,
    DatabaseDesign,
)


def test_architect_returns_architecture():
    llm = Mock()
    structured_llm = Mock()

    structured_llm.invoke.return_value = ArchitectDecision(
        action="architecture_ready",
        reasoning="The requirements are sufficient for architecture design.",
        architecture=Architecture(
            architecture_style="REST API with layered backend",
            technologies=["Python", "FastAPI", "PostgreSQL"],
            components=[
                ArchitectureComponent(
                    name="Task API",
                    responsibility="Manage todo operations.",
                    dependencies=[],
                ),
                ArchitectureComponent(
                    name="Authentication Service",
                    responsibility="Handle user authentication.",
                    dependencies=[],
                ),
            ],
            database=DatabaseDesign(
                technology="PostgreSQL",
                entities=["User", "Todo"],
                notes=["User owns multiple Todo records."],
            ),
            api_endpoints=[
                APIEndpoint(
                    method="POST",
                    path="/auth/login",
                    purpose="Authenticate a user.",
                ),
                APIEndpoint(
                    method="GET",
                    path="/todos",
                    purpose="Retrieve the authenticated user's todos.",
                ),
            ],
            security_considerations=[
                "Passwords must be securely hashed.",
                "Protected endpoints require authentication.",
            ],
            dependencies=["JWT authentication library"],
        ),
        message="Architecture is ready.",
    )

    llm.with_structured_output.return_value = structured_llm

    agent = ArchitectAgent(llm)

    requirements = {
        "summary": "Build a todo application.",
        "functional_requirements": [
            {
                "id": "FR-1",
                "description": "Users can create todos.",
            }
        ],
        "non_functional_requirements": [],
        "acceptance_criteria": [],
        "assumptions": [],
        "open_questions": [],
    }

    result = agent.design(requirements)

    assert result.action == "architecture_ready"
    assert result.architecture is not None
    assert result.architecture.database.technology == "PostgreSQL"
    assert len(result.architecture.components) == 2
    assert len(result.architecture.api_endpoints) == 2

    structured_llm.invoke.assert_called_once()


def test_architect_can_request_clarification():
    llm = Mock()
    structured_llm = Mock()

    structured_llm.invoke.return_value = ArchitectDecision(
        action="needs_clarification",
        reasoning="The deployment target is critical to the architecture.",
        architecture=None,
        message="Please specify the target deployment environment.",
    )

    llm.with_structured_output.return_value = structured_llm

    agent = ArchitectAgent(llm)

    result = agent.design(
        {
            "summary": "Build an application.",
            "functional_requirements": [],
            "non_functional_requirements": [],
            "acceptance_criteria": [],
            "assumptions": [],
            "open_questions": [],
        }
    )

    assert result.action == "needs_clarification"
    assert result.architecture is None
    assert result.message is not None


def test_architecture_ready_requires_architecture():
    with pytest.raises(ValidationError, match="architecture is required"):
        ArchitectDecision(
            action="architecture_ready",
            reasoning="The model omitted its architecture.",
        )
