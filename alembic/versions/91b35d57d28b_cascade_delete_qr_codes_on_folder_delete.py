"""cascade_delete_qr_codes_on_folder_delete

Revision ID: 91b35d57d28b
Revises: 8f5e66460688
Create Date: 2026-12-21 15:24:27.134890

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '91b35d57d28b'
down_revision: Union[str, Sequence[str], None] = '8f5e66460688'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint("fk_qr_folder_link", "qr_codes", type_="foreignkey")
    op.drop_constraint("fk_user_folder_link", "qr_codes", type_="foreignkey")
    op.create_foreign_key(
        "fk_user_folder_link",
        "qr_codes",
        "folders",
        ["folder_id", "user_id"],
        ["id", "user_id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("fk_user_folder_link", "qr_codes", type_="foreignkey")
    op.create_foreign_key(
        "fk_user_folder_link",
        "qr_codes",
        "folders",
        ["folder_id", "user_id"],
        ["id", "user_id"],
    )
    op.create_foreign_key(
        "fk_qr_folder_link",
        "qr_codes",
        "folders",
        ["folder_id"],
        ["id"],
        ondelete="SET NULL",
    )
