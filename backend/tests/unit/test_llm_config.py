from app.llm.config import Settings


def test_default_settings():
    settings = Settings(_env_file=None)

    assert settings.model_provider == "ollama"
    assert settings.model_name == "gpt-6.1-terra"
    assert settings.ollama_model == "qwen2.5-coder:3b"

def test_custom_settings():
    settings = Settings(
        model_provider="openai",
        model_name="test-model",
        openai_api_key="test-key",
    )

    assert settings.model_name == "test-model"
    assert settings.openai_api_key == "test-key"
