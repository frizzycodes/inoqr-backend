"""add design jsonb column to qr_codes

Revision ID: c3d5e7f9a2b4
Revises: b2e4f6a8c1d3
Create Date: 2026-12-22 18:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "c3d5e7f9a2b4"
down_revision: Union[str, Sequence[str], None] = "b2e4f6a8c1d3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "qr_codes",
        sa.Column("design", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("qr_codes", "design")
