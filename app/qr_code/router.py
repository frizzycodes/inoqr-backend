from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.types import ErrorCode
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models import QrCode, QrScans
from app.models.user import User
from app.schemas.qr_code import (
    QrCodeCreate,
    QrCodeListResponse,
    QrCodeResponse,
    QrCodeUpdate,
)
from app.qr_code.service import (
    create_qr_code,
    qr_code_to_response,
    ensure_folder_owned,
)

router = APIRouter(
    prefix="/api/v1/qrs",
    tags=["QR Codes"],
)


@router.post(
    "/",
    response_model=QrCodeResponse,
    response_model_exclude={"total_scans"},
    status_code=status.HTTP_201_CREATED,
)
async def create_qr(
    data: QrCodeCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if data.folder_id is not None:
        await ensure_folder_owned(
            db,
            data.folder_id,
            current_user.id,
        )

    qr_code = await create_qr_code(
        db=db,
        user_id=current_user.id,
        destination=str(data.destination),
        folder_id=data.folder_id,
    )

    return qr_code_to_response(qr_code)


@router.get(
    "/{qr_id}/",
    response_model=QrCodeResponse,
    response_model_exclude={"total_scans"},
)
async def get_qr_code(
    qr_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(QrCode).where(
            QrCode.id == qr_id,
            QrCode.user_id == current_user.id,
        )
    )

    qr_code = result.scalar_one_or_none()

    if qr_code is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "QR code not found",
            },
        )

    return qr_code_to_response(qr_code)


@router.get(
    "/",
    response_model=QrCodeListResponse,
)
async def list_qr_codes(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    folder_id: UUID | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    filters = [QrCode.user_id == current_user.id]

    if folder_id is not None:
        filters.append(QrCode.folder_id == folder_id)

    offset = (page - 1) * page_size
    total_result = await db.execute(
        select(func.count()).select_from(QrCode).where(*filters)
    )
    total = total_result.scalar_one()

    qr_result = await db.execute(
        select(QrCode)
        .where(*filters)
        .order_by(QrCode.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    qr_codes = qr_result.scalars().all()

    scan_counts: dict[UUID, int] = {}
    if qr_codes:
        qr_ids = [qr.id for qr in qr_codes]
        counts_result = await db.execute(
            select(QrScans.qr_id, func.count(QrScans.id))
            .where(QrScans.qr_id.in_(qr_ids))
            .group_by(QrScans.qr_id)
        )
        scan_counts = dict(counts_result.all())

    items = []
    for qr_code in qr_codes:
        response = qr_code_to_response(qr_code)
        response.total_scans = scan_counts.get(qr_code.id, 0)
        items.append(response)
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch(
    "/{qr_id}/",
    response_model=QrCodeResponse,
    response_model_exclude={"total_scans"},
)
async def update_qr_code(
    qr_id: UUID,
    data: QrCodeUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(QrCode).where(
            QrCode.id == qr_id,
            QrCode.user_id == current_user.id,
        )
    )

    qr_code = result.scalar_one_or_none()

    if qr_code is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "QR code not found",
            },
        )

    if "destination" in data.model_fields_set:
        if data.destination is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "code": ErrorCode.VALIDATION_ERROR,
                    "message": "Qr Destination cannot be null",
                },
            )
        qr_code.destination = str(data.destination)

    if "folder_id" in data.model_fields_set:
        if data.folder_id is not None:
            await ensure_folder_owned(
                db,
                data.folder_id,
                current_user.id,
            )
        qr_code.folder_id = data.folder_id

    if "folder_id" in data.model_fields_set or "destination" in data.model_fields_set:
        await db.commit()
        await db.refresh(qr_code)

    return qr_code_to_response(qr_code)


@router.delete(
    "/{qr_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_qr_code(
    qr_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(QrCode).where(
            QrCode.id == qr_id,
            QrCode.user_id == current_user.id,
        )
    )

    qr_code = result.scalar_one_or_none()

    if qr_code is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "QR code not found",
            },
        )

    await db.delete(qr_code)
    await db.commit()
