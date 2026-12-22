from sqlalchemy import (
    func,
    ForeignKey,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
)
from app.models.base import Base
from sqlalchemy.dialects.postgresql import UUID, TEXT, TIMESTAMP, VARCHAR, JSONB
from datetime import datetime
from sqlalchemy.orm import Mapped, mapped_column, relationship
import uuid


class QrCode(Base):
    __tablename__ = "qr_codes"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID, primary_key=True, server_default=func.gen_random_uuid()
    )
    name: Mapped[str] = mapped_column(TEXT, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    folder_id: Mapped[uuid.UUID | None] = mapped_column(UUID, nullable=True)
    slug: Mapped[str] = mapped_column(VARCHAR(25), unique=True, nullable=False)
    destination: Mapped[str] = mapped_column(TEXT, nullable=False)
    design: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.current_timestamp(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.current_timestamp(),
    )
    __table_args__ = (
        CheckConstraint("updated_at >= created_at", name="chk_qr_update_create"),
        ForeignKeyConstraint(
            ("folder_id", "user_id"),
            ("folders.id", "folders.user_id"),
            ondelete="CASCADE",
            name="fk_user_folder_link",
        ),
        Index(
            "uq_qr_user_folder_name_lower",
            "user_id",
            "folder_id",
            func.lower(name),
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
        Index("idx_qr_codes_user_id_created_at", "user_id", "created_at"),
        Index("idx_qr_codes_folder_id", "folder_id"),
    )
    user: Mapped["User"] = relationship(
        "User", back_populates="qrcodes", overlaps="qrcodes"
    )  # Many to One
    folder: Mapped["Folder | None"] = relationship(
        "Folder",
        back_populates="qrcodes",
        primaryjoin="and_(QrCode.folder_id == Folder.id, QrCode.user_id == Folder.user_id)",
        foreign_keys="[QrCode.folder_id, QrCode.user_id]",
        overlaps="qrcodes,user",
    )  # Many to One
    qr_scans: Mapped[list["QrScans"]] = relationship(
        "QrScans",
        back_populates="qrcode",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
