from langchain_openai import ChatOpenAI

from app.llm.config import settings
from app.llm.errors import LLMConfigurationError


def get_llm():
    provider = settings.model_provider.strip().lower()
    model = settings.model_name.strip()
    api_key = (settings.openai_api_key or "").strip()

    if provider != "openai":
        raise LLMConfigurationError(
            f"Unsupported MODEL_PROVIDER '{provider}'. This installation supports 'openai'."
        )

    if not api_key:
        raise LLMConfigurationError(
            "OPENAI_API_KEY is not configured. Add an API key to the repository .env file or backend process environment before submitting tasks."
        )
    if not model:
        raise LLMConfigurationError(
            "OPENAI_MODEL is empty. Set it to a model available to your OpenAI API project."
        )

    return ChatOpenAI(
        model=model,
        api_key=api_key,
        use_responses_api=True,
    )
