from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel

from app.llm.config import settings
from app.llm.errors import StructuredOutputError
from app.llm.structured import structured_output


class ExampleDecision(BaseModel):
    action: str


class FakeChatModel:
    def __init__(self, runnable):
        self.runnable = runnable

    def with_structured_output(self, schema):
        assert schema is ExampleDecision
        return self.runnable


def test_ollama_structured_output_retries_a_malformed_response_once(monkeypatch):
    monkeypatch.setattr(settings, "model_provider", "ollama")
    attempts = 0

    def invoke(_):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OutputParserException("malformed JSON")
        return ExampleDecision(action="complete")

    result = structured_output(
        FakeChatModel(RunnableLambda(invoke)),
        ExampleDecision,
        agent_name="Product Manager",
    )

    assert result.invoke("input").action == "complete"
    assert attempts == 2


def test_ollama_structured_output_has_bounded_retries(monkeypatch):
    monkeypatch.setattr(settings, "model_provider", "ollama")
    attempts = 0

    def invoke(_):
        nonlocal attempts
        attempts += 1
        raise OutputParserException("malformed JSON")

    result = structured_output(
        FakeChatModel(RunnableLambda(invoke)),
        ExampleDecision,
        agent_name="Product Manager",
    )

    try:
        result.invoke("input")
    except StructuredOutputError as error:
        assert "Product Manager" in str(error)
        assert "2 attempts" in str(error)
        assert "malformed JSON" in str(error)
    else:
        raise AssertionError("Malformed output should fail after the bounded retry")

    assert attempts == 2
