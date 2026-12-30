"""add customer roles

Revision ID: b7d2c4e8f901
Revises: 9c0f1a7d4b2e
"""

from alembic import op
import sqlalchemy as sa


revision = "b7d2c4e8f901"
down_revision = "9c0f1a7d4b2e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("customers", sa.Column("role", sa.String(length=20), nullable=False, server_default="customer"))


def downgrade() -> None:
    op.drop_column("customers", "role")