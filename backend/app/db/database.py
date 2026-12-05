from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class DatabaseSettings(BaseSettings):
    database_url: str
    database_connect_timeout: int = 5

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


database_settings = DatabaseSettings()
DATABASE_URL = database_settings.database_url
DATABASE_CONNECT_TIMEOUT = database_settings.database_connect_timeout


class Base(DeclarativeBase):
    pass


engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": DATABASE_CONNECT_TIMEOUT},
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)
