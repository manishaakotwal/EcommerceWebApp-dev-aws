"""add product image keys and upload intents

Revision ID: f1a6c2d8e904
Revises: b7d2c4e8f901
"""

from alembic import op
import sqlalchemy as sa


revision = "f1a6c2d8e904"
down_revision = "b7d2c4e8f901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("products", sa.Column("image_key", sa.String(length=512), nullable=True))
    op.create_table(
        "product_image_uploads",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=False, unique=True),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("expected_size", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_product_image_uploads_product_id",
        "product_image_uploads",
        ["product_id"],
    )
    op.create_index(
        "ix_product_image_uploads_expires_at",
        "product_image_uploads",
        ["expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_product_image_uploads_expires_at", table_name="product_image_uploads")
    op.drop_index("ix_product_image_uploads_product_id", table_name="product_image_uploads")
    op.drop_table("product_image_uploads")
    op.drop_column("products", "image_key")
