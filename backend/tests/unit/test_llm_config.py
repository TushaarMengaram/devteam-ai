from app.llm.config import Settings


def test_default_settings():
    settings = Settings()

    assert settings.model_provider == "openai"
    assert settings.model_name == "gpt-6.1-terra"

def test_custom_settings():
    settings = Settings(
        model_provider="openai",
        model_name="test-model",
        openai_api_key="test-key",
    )

    assert settings.model_name == "test-model"
    assert settings.openai_api_key == "test-key"
