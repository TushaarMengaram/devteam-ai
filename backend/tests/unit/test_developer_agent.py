import pytest
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from app.agents.developer import DeveloperAgent
from app.llm.config import settings
from app.llm.errors import StructuredOutputError
from app.models.schemas import DeveloperDecision, PlannedDeveloperDecision


class FakeLLM:
    def __init__(self, response):
        self.response = response

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        return self.response


def test_developer_agent_requests_tool():
    expected = DeveloperDecision(
        action="tool_call",
        reasoning="I need to inspect the project structure first.",
        tool_call={
            "tool_name": "list_files",
            "arguments": {"workspace_path": "/workspace/project"},
        },
    )

    agent = DeveloperAgent(
        FakeLLM(expected)
    )

    decision = agent.decide(
        user_request="Add a login feature.",
        workspace_path="/workspace/project",
    )

    assert decision.action == "tool_call"
    assert decision.tool_call.tool_name == "list_files"

def test_developer_agent_can_complete():
    expected = DeveloperDecision(
        action="complete",
        reasoning="The requested implementation is complete and tests pass.",
        message="Task completed successfully.",
    )

    agent = DeveloperAgent(
        FakeLLM(expected)
    )

    decision = agent.decide(
        user_request="Add a login feature.",
        workspace_path="/workspace/project",
    )

    assert decision.action == "complete"
    assert decision.message == "Task completed successfully."

def test_developer_agent_can_fail():
    expected = DeveloperDecision(
        action="fail",
        reasoning="The task cannot be completed safely.",
        message="Unable to continue.",
    )

    agent = DeveloperAgent(
        FakeLLM(expected)
    )

    decision = agent.decide(
        user_request="Add a login feature.",
        workspace_path="/workspace/project",
    )

    assert decision.action == "fail"


def _invalid_null_tool_call_error():
    with pytest.raises(ValidationError) as error:
        DeveloperDecision.model_validate(
            {
                "action": "tool_call",
                "reasoning": "Inspect the workspace.",
                "tool_call": None,
            }
        )
    return error.value


def test_invalid_developer_output_gets_feedback_then_valid_output_proceeds(
    monkeypatch,
):
    monkeypatch.setattr(settings, "model_provider", "ollama")
    expected = DeveloperDecision(
        action="tool_call",
        reasoning="List the assigned workspace.",
        tool_call={
            "tool_name": "list_files",
            "arguments": {"workspace_path": "/workspace/project"},
        },
    )
    inputs = []

    def invoke(messages):
        inputs.append(messages)
        if len(inputs) == 1:
            raise _invalid_null_tool_call_error()
        return expected

    llm = FakeLLM(None)
    llm.with_structured_output = lambda _schema: RunnableLambda(invoke)
    agent = DeveloperAgent(llm)

    decision = agent.decide(
        user_request="Inspect the project.",
        workspace_path="/workspace/project",
    )

    assert decision == expected
    assert len(inputs) == 2
    assert isinstance(inputs[1][-1], HumanMessage)
    assert "tool_call is required" in inputs[1][-1].content
    assert "complete corrected structured response" in inputs[1][-1].content


def test_invalid_developer_output_raises_safe_error_after_retries(monkeypatch):
    monkeypatch.setattr(settings, "model_provider", "ollama")
    attempts = 0

    def invoke(_messages):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OutputParserException(
                "Pydantic validation failed", llm_output="private model output"
            ) from _invalid_null_tool_call_error()
        raise _invalid_null_tool_call_error()

    llm = FakeLLM(None)
    llm.with_structured_output = lambda _schema: RunnableLambda(invoke)
    agent = DeveloperAgent(llm)

    with pytest.raises(StructuredOutputError) as error:
        agent.decide(
            user_request="Inspect the project.",
            workspace_path="/workspace/project",
        )

    assert attempts == 2
    assert "Developer" in str(error.value)
    assert "tool_call" in str(error.value)
    assert "private model output" not in str(error.value)


def test_initial_developer_response_missing_plan_gets_structured_retry(monkeypatch):
    monkeypatch.setattr(settings, "model_provider", "ollama")
    inputs = []

    def invoke(messages):
        inputs.append(messages)
        payload = {
            "action": "tool_call",
            "reasoning": "Inspect the assigned project.",
            "tool_call": {
                "tool_name": "list_files",
                "arguments": {"workspace_path": "/workspace/project"},
            },
        }
        if len(inputs) == 1:
            return PlannedDeveloperDecision.model_validate(payload)
        payload["implementation_plan"] = [{
            "task_id": "inspect",
            "description": "Inspect the assigned project files.",
            "expected_output": "A concise inventory of existing source and tests.",
        }]
        return PlannedDeveloperDecision.model_validate(payload)

    llm = FakeLLM(None)
    llm.with_structured_output = lambda _schema: RunnableLambda(invoke)
    agent = DeveloperAgent(llm)

    decision = agent.decide(
        user_request="Inspect the project.",
        workspace_path="/workspace/project",
    )

    assert decision.implementation_plan[0].task_id == "inspect"
    assert len(inputs) == 2
    assert "implementation_plan" in inputs[1][-1].content
