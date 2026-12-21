"""add name and unique constraint to qr_codes

Revision ID: a7d3e9f1b4c2
Revises: 91b35d57d28b
Create Date: 2026-12-21 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a7d3e9f1b4c2"
down_revision: Union[str, Sequence[str], None] = "91b35d57d28b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("qr_codes", sa.Column("name", sa.TEXT(), nullable=True))
    op.execute("UPDATE qr_codes SET name = slug WHERE name IS NULL")
    op.alter_column("qr_codes", "name", nullable=False)
    op.execute(
        """
        ALTER TABLE qr_codes
        ADD CONSTRAINT uq_qr_user_folder_name
        UNIQUE NULLS NOT DISTINCT (user_id, folder_id, name)
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("uq_qr_user_folder_name", "qr_codes", type_="unique")
    op.drop_column("qr_codes", "name")
