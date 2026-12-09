from __future__ import annotations

from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
)
from httpx import ConnectError, TimeoutException
from ollama import ResponseError

from app.llm.config import settings


class WorkflowTaskError(Exception):
    """An actionable error safe to return from a task submission."""

    status_code = 500

    def __init__(self, message: str, *, execution_id: str | None = None):
        super().__init__(message)
        self.public_message = message
        self.execution_id = execution_id


class LLMConfigurationError(WorkflowTaskError):
    status_code = 503


class ProviderAuthenticationError(WorkflowTaskError):
    status_code = 502


class ModelUnavailableError(WorkflowTaskError):
    status_code = 503


class ProviderRateLimitError(WorkflowTaskError):
    status_code = 429


class ProviderUnavailableError(WorkflowTaskError):
    status_code = 503


class ProviderRequestError(WorkflowTaskError):
    status_code = 502


class StructuredOutputError(WorkflowTaskError):
    status_code = 502


class WorkflowInternalError(WorkflowTaskError):
    status_code = 500


def classify_provider_error(
    error: Exception, *, execution_id: str | None = None
) -> WorkflowTaskError:
    """Map OpenAI SDK errors to safe messages and appropriate HTTP statuses."""
    if isinstance(error, WorkflowTaskError):
        error.execution_id = execution_id or error.execution_id
        return error

    if settings.model_provider.strip().lower() == "ollama":
        if isinstance(error, ResponseError):
            detail = error.error.lower()
            if "model" in detail and "not found" in detail:
                model = settings.ollama_model.strip() or "<configured-model>"
                return ModelUnavailableError(
                    f"Ollama model '{model}' is not available locally. Download it with `ollama pull {model}`.",
                    execution_id=execution_id,
                )
            return ProviderRequestError(
                "Ollama rejected the request. Check that the configured model supports chat completions and structured output.",
                execution_id=execution_id,
            )
        if isinstance(error, (ConnectError, TimeoutException, APIConnectionError)):
            return ProviderUnavailableError(
                "Could not connect to Ollama. Start Ollama (`ollama serve`) and verify OLLAMA_BASE_URL, then retry.",
                execution_id=execution_id,
            )

    if isinstance(error, AuthenticationError):
        return ProviderAuthenticationError(
            "OpenAI rejected the configured API key. Verify OPENAI_API_KEY and confirm that the API project is active.",
            execution_id=execution_id,
        )
    if isinstance(error, (NotFoundError, PermissionDeniedError)):
        return ModelUnavailableError(
            "OpenAI could not access the configured model. Verify OPENAI_MODEL and that the API project can use it.",
            execution_id=execution_id,
        )
    if isinstance(error, RateLimitError):
        return ProviderRateLimitError(
            "OpenAI rate limit or quota was reached. Check API project limits and retry later.",
            execution_id=execution_id,
        )
    if isinstance(error, APIConnectionError):
        return ProviderUnavailableError(
            "Could not connect to OpenAI. Check provider status and backend network access, then retry.",
            execution_id=execution_id,
        )
    if isinstance(error, APIStatusError):
        if error.status_code >= 500:
            return ProviderUnavailableError(
                "OpenAI is temporarily unavailable. Retry the task later.",
                execution_id=execution_id,
            )
        return ProviderRequestError(
            "OpenAI rejected the request. Check the configured model and API project permissions.",
            execution_id=execution_id,
        )
    return WorkflowInternalError(
        f"Workflow execution failed unexpectedly. Use execution ID {execution_id} to find backend diagnostics."
        if execution_id
        else "Workflow execution failed unexpectedly. Check backend diagnostics.",
        execution_id=execution_id,
    )
