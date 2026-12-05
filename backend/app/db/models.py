from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Execution(Base):
    __tablename__ = "executions"

    execution_id: Mapped[UUID] = mapped_column(
        primary_key=True,
    )

    project_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    user_request: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    workspace_path: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
    )

    iteration_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    max_iterations: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    last_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )