"""careers_application table.

Revision ID: careers0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "careers0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "careers_application",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("first_name", sa.String(length=255), nullable=False),
        sa.Column("last_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("cv_filename", sa.String(length=255), nullable=True),
        sa.Column("cv_original_name", sa.String(length=255), nullable=True),
        sa.Column("talent_pool", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("read", sa.Boolean(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_careers_application_read"),
        "careers_application",
        ["read"],
        unique=False,
    )
    op.create_index(
        op.f("ix_careers_application_talent_pool"),
        "careers_application",
        ["talent_pool"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f("ix_careers_application_talent_pool"), table_name="careers_application"
    )
    op.drop_index(op.f("ix_careers_application_read"), table_name="careers_application")
    op.drop_table("careers_application")
