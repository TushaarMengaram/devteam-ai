from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_provider: str = Field(
        default="ollama",
        validation_alias=AliasChoices("LLM_PROVIDER", "MODEL_PROVIDER"),
    )
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:3b"
    ollama_timeout_seconds: float = Field(default=180.0, gt=0)
    ollama_num_ctx: int = Field(default=4096, gt=0)
    ollama_num_predict: int = Field(default=2048, gt=0)
    model_name: str = Field(
        default="gpt-6.1-terra",
        validation_alias=AliasChoices("OPENAI_MODEL", "MODEL_NAME"),
    )
    openai_api_key: str | None = None
    project_workspace_root: Path | None = None

    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
