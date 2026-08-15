"""university and degree columns.

Revision ID: careers0002
Revises: careers0001
"""

import sqlalchemy as sa
from alembic import op

revision = "careers0002"
down_revision = "careers0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "careers_application",
        sa.Column("university", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "careers_application",
        sa.Column("degree", sa.String(length=255), nullable=True),
    )


def downgrade():
    op.drop_column("careers_application", "degree")
    op.drop_column("careers_application", "university")
