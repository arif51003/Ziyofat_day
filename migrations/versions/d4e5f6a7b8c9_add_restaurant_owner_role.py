"""add restaurant owner role (one per restaurant)

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-12-18 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4e5f6a7b8c9"
down_revision: str | Sequence[str] | None = "c3d4e5f6a7b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Har restoranning eng birinchi yaratilgan (o'chirilmagan) admini restoran egasi bo'ladi.
    op.execute(
        """
        UPDATE users u
        SET role = 'owner', is_admin = true, token_version = token_version + 1
        FROM (
            SELECT DISTINCT ON (restaurant_id) id
            FROM users
            WHERE restaurant_id IS NOT NULL AND is_admin = true AND is_deleted = false
            ORDER BY restaurant_id, id
        ) first_admin
        WHERE u.id = first_admin.id
        """
    )
    # Huquq rolga bog'liq: is_admin faqat owner/admin rollarida
    op.execute(
        """
        UPDATE users SET is_admin = (role IN ('owner', 'admin')), token_version = token_version + 1
        WHERE restaurant_id IS NOT NULL AND is_admin <> (role IN ('owner', 'admin'))
        """
    )
    op.create_index(
        "uq_restaurant_owner",
        "users",
        ["restaurant_id"],
        unique=True,
        postgresql_where=sa.text("role = 'owner' AND is_deleted = false"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "uq_restaurant_owner",
        table_name="users",
        postgresql_where=sa.text("role = 'owner' AND is_deleted = false"),
    )
    op.execute("UPDATE users SET role = 'admin' WHERE role = 'owner'")
