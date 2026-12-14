"""add password changed at

Revision ID: f1198720dc52
Revises: d55202f7723c
Create Date: 2026-12-14 10:05:27.248086
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = 'f1198720dc52'
down_revision: str | None = 'd55202f7723c'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("password_changed_at", sa.DateTime(), nullable=True),
    )
    op.execute(
        "UPDATE users SET password_changed_at = created_at "
        "WHERE password_changed_at IS NULL"
    )
    op.add_column(
        "users",
        sa.Column(
            "password_version",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "password_changed_at",
            existing_type=sa.DateTime(),
            nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("password_version")
        batch_op.drop_column("password_changed_at")
