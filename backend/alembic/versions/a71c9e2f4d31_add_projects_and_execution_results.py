"""add projects and persist execution results

Revision ID: a71c9e2f4d31
Revises: dec0fa0bcf0b
Create Date: 2026-12-06

"""

from typing import Sequence, Union
from uuid import UUID, uuid5, NAMESPACE_URL

from alembic import op
import sqlalchemy as sa


revision: str = "a71c9e2f4d31"
down_revision: Union[str, Sequence[str], None] = "dec0fa0bcf0b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("workspace_path", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default="active",
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("project_id"),
        sa.UniqueConstraint("workspace_path"),
    )

    connection = op.get_bind()
    legacy_projects = connection.execute(
        sa.text(
            "SELECT project_id, MIN(created_at) AS created_at, "
            "MAX(updated_at) AS updated_at "
            "FROM executions GROUP BY project_id"
        )
    ).mappings().all()

    for row in legacy_projects:
        legacy_id = row["project_id"]
        try:
            project_uuid = UUID(legacy_id)
        except ValueError:
            project_uuid = uuid5(NAMESPACE_URL, f"devteam-ai:legacy:{legacy_id}")

        connection.execute(
            sa.text(
                "INSERT INTO projects "
                "(project_id, name, description, workspace_path, status, "
                "created_at, updated_at) "
                "VALUES (:project_id, :name, :description, :workspace_path, "
                ":status, :created_at, :updated_at)"
            ),
            {
                "project_id": project_uuid,
                "name": f"Imported project {legacy_id}"[:100],
                "description": "Imported from a pre-project execution record.",
                "workspace_path": str(project_uuid),
                "status": "workspace_missing",
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            },
        )
        connection.execute(
            sa.text(
                "UPDATE executions SET project_id = :project_id "
                "WHERE project_id = :legacy_id"
            ),
            {"project_id": str(project_uuid), "legacy_id": legacy_id},
        )

    op.alter_column(
        "executions",
        "project_id",
        existing_type=sa.String(length=100),
        type_=sa.Uuid(),
        postgresql_using="project_id::uuid",
        existing_nullable=False,
    )
    op.create_foreign_key(
        "fk_executions_project_id_projects",
        "executions",
        "projects",
        ["project_id"],
        ["project_id"],
        ondelete="RESTRICT",
    )
    op.add_column("executions", sa.Column("result", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("executions", "result")
    op.drop_constraint(
        "fk_executions_project_id_projects",
        "executions",
        type_="foreignkey",
    )
    op.alter_column(
        "executions",
        "project_id",
        existing_type=sa.Uuid(),
        type_=sa.String(length=100),
        postgresql_using="project_id::text",
        existing_nullable=False,
    )
    op.drop_table("projects")
