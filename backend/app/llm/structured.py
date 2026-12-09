from pydantic import BaseModel, ValidationError
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import HumanMessage
from langchain_core.runnables import Runnable, RunnableConfig, RunnableLambda

from app.llm.config import settings
from app.llm.errors import StructuredOutputError


def _format_validation_errors(error: Exception, agent_name: str) -> str:
    pending: list[BaseException] = [error]
    seen: set[int] = set()
    issues: list[str] = []

    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, ValidationError):
            for item in current.errors(include_input=False):
                location = ".".join(str(part) for part in item["loc"])
                field = location or agent_name
                issues.append(f"{field}: {item['msg']}")
        if current.__cause__ is not None:
            pending.append(current.__cause__)
        if current.__context__ is not None:
            pending.append(current.__context__)

    if issues:
        return "; ".join(dict.fromkeys(issues))
    return "response was malformed JSON or did not match the required schema"


def _append_validation_feedback(input, *, agent_name: str, details: str):
    feedback = HumanMessage(
        content=(
            f"Your previous {agent_name} response was rejected by Pydantic: {details}. "
            "Return a complete corrected structured response. Do not omit required "
            "fields or add prose outside the response object."
        )
    )
    if isinstance(input, (list, tuple)):
        return [*input, feedback]
    if isinstance(input, str):
        return f"{input}\n\n{feedback.content}"
    if isinstance(input, dict) and isinstance(input.get("messages"), (list, tuple)):
        return {**input, "messages": [*input["messages"], feedback]}
    raise TypeError("Structured output retries require a message sequence or text input.")


def structured_output(
    llm,
    schema: type[BaseModel],
    *,
    agent_name: str | None = None,
    max_attempts: int = 2,
):
    """Build validated structured output with bounded Ollama parse retries."""
    result = llm.with_structured_output(schema)
    if settings.model_provider.strip().lower() == "ollama" and isinstance(result, Runnable):
        attempts = max(1, max_attempts)
        name = agent_name or schema.__name__

        def invoke(input, config: RunnableConfig):
            current_input = input
            for attempt in range(1, attempts + 1):
                try:
                    return result.invoke(current_input, config=config)
                except (OutputParserException, ValidationError) as error:
                    details = _format_validation_errors(error, name)
                    if attempt >= attempts:
                        raise StructuredOutputError(
                            f"{name} returned invalid structured output after {attempts} attempts: {details}. "
                            "Review the required response fields and retry the task."
                        ) from error
                    current_input = _append_validation_feedback(
                        current_input,
                        agent_name=name,
                        details=details,
                    )
            raise AssertionError("Structured output retry loop exited unexpectedly.")

        async def ainvoke(input, config: RunnableConfig):
            current_input = input
            for attempt in range(1, attempts + 1):
                try:
                    return await result.ainvoke(current_input, config=config)
                except (OutputParserException, ValidationError) as error:
                    details = _format_validation_errors(error, name)
                    if attempt >= attempts:
                        raise StructuredOutputError(
                            f"{name} returned invalid structured output after {attempts} attempts: {details}. "
                            "Review the required response fields and retry the task."
                        ) from error
                    current_input = _append_validation_feedback(
                        current_input,
                        agent_name=name,
                        details=details,
                    )
            raise AssertionError("Structured output retry loop exited unexpectedly.")

        return RunnableLambda(invoke, afunc=ainvoke)
    return result
