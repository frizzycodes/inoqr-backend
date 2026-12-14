import secrets
import string
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import config
from app.models.folder import Folder
from app.models.qr_code import QrCode
from app.schemas.qr_code import QrCodeResponse
from app.utils.types import ErrorCode

import logging

logger = logging.getLogger(__name__)


def generate_qr_slug(length: int = 8) -> str:
    """Generate a random slug for a QR code."""
    characters = string.ascii_letters + string.digits
    return "".join(secrets.choice(characters) for _ in range(length))


def qr_code_to_response(qr_code: QrCode) -> QrCodeResponse:
    """Convert a QR code model into its response schema."""
    response = QrCodeResponse.model_validate(qr_code)
    response.resolver_url = f"{config.API_BASE_URL}/r/{qr_code.slug}/"
    return response


async def ensure_folder_owned(
    db: AsyncSession,
    folder_id: UUID,
    user_id: UUID,
):
    """Ensure the folder belongs to the current user."""
    result = await db.execute(
        select(Folder.id).where(
            Folder.id == folder_id,
            Folder.user_id == user_id,
        )
    )

    if result.first() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "Folder not found",
            },
        )


async def create_qr_code(
    db: AsyncSession,
    user_id,
    destination: str,
    folder_id=None,
) -> QrCode:
    """Create a new QR code for a user."""

    while True:
        slug = generate_qr_slug()

        result = await db.execute(select(QrCode).where(QrCode.slug == slug))

        existing_qr = result.scalar_one_or_none()

        if existing_qr is None:
            break

    qr_code = QrCode(
        user_id=user_id,
        folder_id=folder_id,
        slug=slug,
        destination=destination,
    )
    try:
        db.add(qr_code)
        await db.commit()
    except IntegrityError:
        logger.exception("Integrity error, QR Code already exists")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": ErrorCode.CONFLICT,
                "message": "QR Code already exists",
            },
        )

    return qr_code
