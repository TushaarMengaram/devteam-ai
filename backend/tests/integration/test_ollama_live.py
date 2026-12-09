import os

import pytest
from app.agents.developer import DeveloperAgent
from app.agents.product_manager import ProductManagerAgent
from app.llm.factory import get_llm
from app.models.schemas import DeveloperDecision


@pytest.mark.skipif(
    os.getenv("OLLAMA_INTEGRATION") != "1",
    reason="Set OLLAMA_INTEGRATION=1 to run inference against a locally installed Ollama model.",
)
def test_product_manager_returns_complete_structured_output_from_live_ollama():
    response = ProductManagerAgent(get_llm()).analyze(
        "Build a small todo application where users can create, list, and complete todos."
    )
    assert response.action == "requirements_ready"
    assert response.requirements is not None
    assert response.requirements.summary.strip()
    assert isinstance(response.requirements.functional_requirements, list)
    assert isinstance(response.requirements.non_functional_requirements, list)
    assert isinstance(response.requirements.acceptance_criteria, list)
    assert isinstance(response.requirements.assumptions, list)
    assert isinstance(response.requirements.open_questions, list)


@pytest.mark.skipif(
    os.getenv("OLLAMA_INTEGRATION") != "1",
    reason="Set OLLAMA_INTEGRATION=1 to run inference against a locally installed Ollama model.",
)
def test_developer_returns_valid_structured_decision_from_live_ollama():
    response = DeveloperAgent(get_llm()).decide(
        user_request="Inspect the project workspace and report what it contains.",
        workspace_path="C:/devteam-ai-live-test-workspace",
        current_task="Inspect the assigned workspace.",
    )
    assert isinstance(response, DeveloperDecision)
    assert response.implementation_plan
    assert all(task.task_id and task.description and task.expected_output for task in response.implementation_plan)
    if response.action == "tool_call":
        assert response.tool_call is not None
        assert response.tool_call.tool_name
        assert isinstance(response.tool_call.arguments, dict)
