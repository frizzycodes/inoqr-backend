"""case-insensitive unique names and missing indexes

Revision ID: b2e4f6a8c1d3
Revises: a7d3e9f1b4c2
Create Date: 2026-12-21 19:10:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "b2e4f6a8c1d3"
down_revision: Union[str, Sequence[str], None] = "a7d3e9f1b4c2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint("uq_user_folder_name", "folders", type_="unique")
    op.execute(
        """
        CREATE UNIQUE INDEX uq_user_folder_name_lower
        ON folders (user_id, lower(name))
        """
    )
    op.create_index(
        "idx_folders_user_id_created_at",
        "folders",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "idx_sessions_user_id",
        "sessions",
        ["user_id"],
        unique=False,
    )
    op.drop_constraint("uq_qr_user_folder_name", "qr_codes", type_="unique")
    op.execute(
        """
        CREATE UNIQUE INDEX uq_qr_user_folder_name_lower
        ON qr_codes (user_id, folder_id, lower(name))
        NULLS NOT DISTINCT
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP INDEX IF EXISTS uq_qr_user_folder_name_lower")
    op.execute(
        """
        ALTER TABLE qr_codes
        ADD CONSTRAINT uq_qr_user_folder_name
        UNIQUE NULLS NOT DISTINCT (user_id, folder_id, name)
        """
    )
    op.drop_index("idx_sessions_user_id", table_name="sessions")
    op.drop_index("idx_folders_user_id_created_at", table_name="folders")
    op.execute("DROP INDEX IF EXISTS uq_user_folder_name_lower")
    op.create_unique_constraint(
        "uq_user_folder_name", "folders", ["user_id", "name"]
    )
