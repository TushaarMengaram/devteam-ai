from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_provider: str = "openai"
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
