from app.llm.config import settings
from app.llm.errors import LLMConfigurationError


def get_llm():
    provider = settings.model_provider.strip().lower()

    if provider == "ollama":
        model = settings.ollama_model.strip()
        if not model:
            raise LLMConfigurationError(
                "OLLAMA_MODEL is empty. Set it to a model tag, for example qwen2.5-coder:3b."
            )
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=model,
            base_url=settings.ollama_base_url.rstrip("/"),
            temperature=0,
            num_ctx=settings.ollama_num_ctx,
            num_predict=settings.ollama_num_predict,
            validate_model_on_init=False,
            client_kwargs={"timeout": settings.ollama_timeout_seconds},
            async_client_kwargs={"timeout": settings.ollama_timeout_seconds},
        )

    if provider == "openai":
        model = settings.model_name.strip()
        api_key = (settings.openai_api_key or "").strip()
        if not api_key:
            raise LLMConfigurationError(
                "OPENAI_API_KEY is not configured. Add an API key to the repository .env file or backend process environment before submitting tasks."
            )
        if not model:
            raise LLMConfigurationError(
                "OPENAI_MODEL is empty. Set it to a model available to your OpenAI API project."
            )
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model,
            api_key=api_key,
            use_responses_api=True,
        )

    raise LLMConfigurationError(
        f"Unsupported LLM_PROVIDER '{provider}'. Supported providers are 'ollama' and 'openai'."
    )
