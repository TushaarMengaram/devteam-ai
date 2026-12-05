from langchain_openai import ChatOpenAI

from app.llm.config import settings


def get_llm():
    if settings.model_provider == "openai":
        if not settings.openai_api_key:
            raise ValueError(
                "OPENAI_API_KEY is not configured."
            )

        return ChatOpenAI(
            model=settings.model_name,
            api_key=settings.openai_api_key,
        )

    raise ValueError(
        f"Unsupported model provider: "
        f"{settings.model_provider}"
    )