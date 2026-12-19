"""drop unused order_item_modifier table

Jadval birinchi migratsiyada yaratilgan, lekin hech qachon modelda bo'lmagan
va kodda ishlatilmaydi.

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-19 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e5f6a7b8c9d0"
down_revision: str | Sequence[str] | None = "d4e5f6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Ehtiyot chorasi: jadvalda ma'lumot bo'lsa jim o'chirib yubormaymiz
    rows = op.get_bind().execute(sa.text("SELECT count(*) FROM order_item_modifier")).scalar()
    if rows:
        raise RuntimeError(
            f"order_item_modifier jadvalida {rows} ta qator bor - o'chirishdan oldin tekshiring"
        )
    op.drop_table("order_item_modifier")


def downgrade() -> None:
    op.create_table(
        "order_item_modifier",
        sa.Column("order_item_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("price_delta", sa.Numeric(), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["order_item_id"], ["order_item.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
