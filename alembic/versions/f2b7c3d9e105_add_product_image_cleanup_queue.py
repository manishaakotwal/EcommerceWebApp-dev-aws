"""add product image cleanup queue

Revision ID: f2b7c3d9e105
Revises: f1a6c2d8e904
"""

from alembic import op
import sqlalchemy as sa


revision = "f2b7c3d9e105"
down_revision = "f1a6c2d8e904"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "product_image_cleanup",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("object_key", sa.String(length=512), nullable=False, unique=True),
    )


def downgrade() -> None:
    op.drop_table("product_image_cleanup")
