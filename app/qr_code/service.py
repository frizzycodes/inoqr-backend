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
    response.resolver_url = f"{config.API_BASE_URL.rstrip("/")}/r/{qr_code.slug}/"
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
    name: str,
    user_id: UUID,
    destination: str,
    folder_id: UUID | None = None,
) -> QrCode:
    """Create a new QR code for a user."""

    while True:
        slug = generate_qr_slug()

        result = await db.execute(select(QrCode).where(QrCode.slug == slug))

        existing_qr = result.scalar_one_or_none()

        if existing_qr is None:
            break

    qr_code = QrCode(
        name=name,
        user_id=user_id,
        folder_id=folder_id,
        slug=slug,
        destination=destination,
    )
    try:
        db.add(qr_code)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        orig = getattr(exc, "orig", None)
        constraint = getattr(orig, "constraint_name", None)
        if constraint == "uq_qr_user_folder_name":
            logger.exception("Integrity error, QR code with this name already exists")
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": ErrorCode.CONFLICT,
                    "message": "QR code with this name already exists",
                },
            )
        logger.exception("Integrity error while creating QR code")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": ErrorCode.CONFLICT,
                "message": "QR code could not be created due to a conflict",
            },
        )

    return qr_code
