"""add order_item.unit_cost (cost frozen at sale time)

Revision ID: b7c1e2d3f4a5
Revises: ee864af4201a
Create Date: 2026-12-18 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7c1e2d3f4a5"
down_revision: str | Sequence[str] | None = "ee864af4201a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("order_item", sa.Column("unit_cost", sa.BigInteger(), nullable=True))

    # Oshxonaga yuborilgan eski itemlar uchun o'sha paytdagi narx saqlanmagan -
    # eng yaqin taxmin sifatida hozirgi ingredient narxlari bilan bir marta to'ldiramiz.
    # Shundan keyin ingredient narxi o'zgarsa ham bu qiymatlar o'zgarmaydi.
    op.execute(
        """
        UPDATE order_item oi
        SET unit_cost = COALESCE((
            SELECT ROUND(SUM(mi.qty_required * i.cost_price))
            FROM menu_ingredient mi
            JOIN ingredients i ON i.id = mi.ingredient_id
            WHERE mi.menu_item_id = oi.menu_item_id
        ), 0)
        WHERE oi.status <> 'new'
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("order_item", "unit_cost")
