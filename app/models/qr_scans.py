from sqlalchemy import (
    func,
    ForeignKey,
    Identity,
    Index,
)
from app.models.base import Base
from sqlalchemy.dialects.postgresql import UUID, BIGINT, TIMESTAMP
from datetime import datetime
from sqlalchemy.orm import Mapped, mapped_column, relationship
import uuid


class QrScans(Base):
    __tablename__ = "qr_scans"
    id: Mapped[int] = mapped_column(BIGINT, Identity(always=True), primary_key=True)
    qr_id: Mapped[uuid.UUID] = mapped_column(
        UUID, ForeignKey("qr_codes.id", ondelete="CASCADE"), nullable=False
    )
    scanned_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.current_timestamp(),
    )
    __table_args__ = (Index("idx_qr_scans_qr_id_scanned_at", "qr_id", "scanned_at"),)
    qrcode: Mapped["QrCode"] = relationship("QrCode", back_populates="qr_scans")
