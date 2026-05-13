"""3c20f39d33ce"""

from typing import Sequence, Union

import pgvector
from alembic import op
import sqlalchemy as sa


revision: str = "3c20f39d33ce"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("brand", sa.String(length=100), nullable=True),
        sa.Column("color", sa.String(length=50), nullable=True),
        sa.Column("style", sa.String(length=50), nullable=True),
        sa.Column("season", sa.String(length=20), nullable=True),
        sa.Column("gender", sa.String(length=20), nullable=True),
        sa.Column("occasion", sa.String(length=50), nullable=True),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column(
            "embedding",
            pgvector.sqlalchemy.vector.VECTOR(dim=1536),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("products_pkey")),
    )
    op.create_index(op.f("ix_products_id"), "products", ["id"], unique=False)
    op.create_index(op.f("idx_product_category"), "products", ["category"], unique=False)
    op.create_index(op.f("idx_product_color"), "products", ["color"], unique=False)
    op.create_index(op.f("idx_product_gender"), "products", ["gender"], unique=False)
    op.create_index(op.f("idx_product_occasion"), "products", ["occasion"], unique=False)
    op.create_index(op.f("idx_product_price"), "products", ["price"], unique=False)
    op.create_index(op.f("idx_product_season"), "products", ["season"], unique=False)

    op.create_table(
        "product_variants",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("size", sa.String(length=20), nullable=False),
        sa.Column("stock", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("product_variants_product_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("product_variants_pkey")),
    )
    op.create_index(
        op.f("ix_product_variants_id"), "product_variants", ["id"], unique=False
    )
    op.create_index(
        op.f("idx_variant_product_id"),
        "product_variants",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        op.f("idx_variant_size"), "product_variants", ["size"], unique=False
    )
    op.create_index(
        op.f("idx_variant_stock"), "product_variants", ["stock"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("idx_variant_stock"), table_name="product_variants")
    op.drop_index(op.f("idx_variant_size"), table_name="product_variants")
    op.drop_index(op.f("idx_variant_product_id"), table_name="product_variants")
    op.drop_index(op.f("ix_product_variants_id"), table_name="product_variants")
    op.drop_table("product_variants")

    op.drop_index(op.f("idx_product_season"), table_name="products")
    op.drop_index(op.f("idx_product_price"), table_name="products")
    op.drop_index(op.f("idx_product_occasion"), table_name="products")
    op.drop_index(op.f("idx_product_gender"), table_name="products")
    op.drop_index(op.f("idx_product_color"), table_name="products")
    op.drop_index(op.f("idx_product_category"), table_name="products")
    op.drop_index(op.f("ix_products_id"), table_name="products")
    op.drop_table("products")
