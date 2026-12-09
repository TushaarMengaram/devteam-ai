from unittest.mock import patch

import pytest

from app.llm.config import Settings, settings
from app.llm.errors import (
    LLMConfigurationError,
    ModelUnavailableError,
    ProviderAuthenticationError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    classify_provider_error,
)
from app.llm.factory import get_llm


def test_missing_api_key_is_an_actionable_task_configuration_error(monkeypatch):
    monkeypatch.setattr(settings, "model_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", None)

    with pytest.raises(LLMConfigurationError, match="OPENAI_API_KEY"):
        get_llm()


def test_unsupported_provider_is_reported_without_constructing_a_model(monkeypatch):
    monkeypatch.setattr(settings, "model_provider", "other")
    monkeypatch.setattr(settings, "openai_api_key", "test-key")

    with pytest.raises(LLMConfigurationError, match="LLM_PROVIDER"):
        get_llm()


def test_valid_configuration_uses_the_central_model_and_responses_api(monkeypatch):
    monkeypatch.setattr(settings, "model_provider", "openai")
    monkeypatch.setattr(settings, "model_name", "gpt-6.1-terra")
    monkeypatch.setattr(settings, "openai_api_key", "test-key")

    with patch("langchain_openai.ChatOpenAI") as chat_openai:
        get_llm()

    chat_openai.assert_called_once_with(
        model="gpt-6.1-terra",
        api_key="test-key",
        use_responses_api=True,
    )


def test_settings_accept_openai_model_and_legacy_model_name(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_MODEL=custom-model\nMODEL_NAME=legacy-model\n")

    loaded = Settings(_env_file=env_file)

    assert loaded.model_name == "custom-model"


def test_settings_accept_new_and_legacy_provider_names(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("LLM_PROVIDER=openai\nMODEL_PROVIDER=ollama\n")

    loaded = Settings(_env_file=env_file)

    assert loaded.model_provider == "openai"


def test_provider_errors_map_to_safe_actionable_categories(monkeypatch):
    from app.llm.config import settings
    monkeypatch.setattr(settings, "model_provider", "openai")
    from httpx import Request, Response
    from openai import (
        APIConnectionError,
        AuthenticationError,
        NotFoundError,
        RateLimitError,
    )

    request = Request("POST", "https://api.openai.com/v1/responses")
    cases = [
        (AuthenticationError("sensitive key", response=Response(401, request=request), body={}), ProviderAuthenticationError, 502),
        (NotFoundError("missing model", response=Response(404, request=request), body={}), ModelUnavailableError, 503),
        (RateLimitError("quota details", response=Response(429, request=request), body={}), ProviderRateLimitError, 429),
        (APIConnectionError(message="connection details", request=request), ProviderUnavailableError, 503),
    ]

    for provider_error, expected_type, expected_status in cases:
        mapped = classify_provider_error(provider_error, execution_id="exec-123")
        assert isinstance(mapped, expected_type)
        assert mapped.status_code == expected_status
        assert mapped.execution_id == "exec-123"
        assert "sensitive key" not in mapped.public_message


def test_default_provider_uses_ollama_without_openai_credentials(monkeypatch):
    monkeypatch.setattr(settings, "model_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_model", "qwen2.5-coder:3b")
    monkeypatch.setattr(settings, "ollama_base_url", "http://localhost:11434/")
    monkeypatch.setattr(settings, "ollama_timeout_seconds", 120)
    monkeypatch.setattr(settings, "ollama_num_ctx", 4096)
    monkeypatch.setattr(settings, "ollama_num_predict", 2048)
    monkeypatch.setattr(settings, "openai_api_key", None)

    with patch("langchain_ollama.ChatOllama") as chat_ollama:
        get_llm()

    chat_ollama.assert_called_once_with(
        model="qwen2.5-coder:3b",
        base_url="http://localhost:11434",
        temperature=0,
        num_ctx=4096,
        num_predict=2048,
        validate_model_on_init=False,
        client_kwargs={"timeout": 120},
        async_client_kwargs={"timeout": 120},
    )


def test_ollama_errors_are_actionable_and_do_not_leak_raw_error(monkeypatch):
    from ollama import ResponseError
    from httpx import ConnectError
    from app.llm.config import settings

    monkeypatch.setattr(settings, "model_provider", "ollama")
    monkeypatch.setattr(settings, "ollama_model", "qwen2.5-coder:3b")
    missing = classify_provider_error(ResponseError("model not found", 404))
    unavailable = classify_provider_error(ConnectError("internal host detail"))

    assert isinstance(missing, ModelUnavailableError)
    assert "ollama pull qwen2.5-coder:3b" in missing.public_message
    assert isinstance(unavailable, ProviderUnavailableError)
    assert "ollama serve" in unavailable.public_message
    assert "internal host detail" not in unavailable.public_message
