from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.types import ErrorCode
from app.auth.dependencies import get_current_user, verify_csrf_origin
from app.database import get_db
from app.models.folder import Folder
from app.models.qr_code import QrCode
from app.models.qr_scans import QrScans
from app.models.user import User
from app.storage import delete_logo_by_url
from app.schemas.folder import (
    FolderCreate,
    FolderUpdate,
    FolderResponse,
    FolderListResponse,
)
import logging

logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/v1/folders",
    tags=["Folders"],
)


def _folder_to_response(
    folder: Folder, qr_count: int = 0, total_scans: int = 0
) -> FolderResponse:
    response = FolderResponse.model_validate(folder)
    response.qr_count = qr_count
    response.total_scans = total_scans
    return response


def _folder_counts_select():
    return (
        select(
            Folder,
            func.count(func.distinct(QrCode.id)).label("qr_count"),
            func.count(QrScans.id).label("total_scans"),
        )
        .outerjoin(
            QrCode,
            and_(QrCode.folder_id == Folder.id, QrCode.user_id == Folder.user_id),
        )
        .outerjoin(QrScans, QrScans.qr_id == QrCode.id)
        .group_by(Folder.id)
    )


@router.post(
    "/",
    response_model=FolderResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_origin)],
)
async def create_folder(
    data: FolderCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    folder_name = data.name.strip()

    if not folder_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": ErrorCode.VALIDATION_ERROR,
                "message": "Folder name cannot be empty or whitespace only",
            },
        )

    folder = Folder(
        user_id=current_user.id,
        name=folder_name,
    )

    try:
        db.add(folder)
        await db.commit()
    except IntegrityError:
        logger.exception("Integrity error, folder with this name already exists")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": ErrorCode.CONFLICT,
                "message": "Folder with this name already exists",
            },
        )

    return _folder_to_response(folder, qr_count=0, total_scans=0)


@router.get(
    "/{folder_id}/",
    response_model=FolderResponse,
)
async def get_folder(
    folder_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        _folder_counts_select().where(
            Folder.id == folder_id,
            Folder.user_id == current_user.id,
        )
    )

    row = result.one_or_none()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "Folder not found",
            },
        )

    folder, qr_count, total_scans = row
    return _folder_to_response(folder, qr_count=qr_count, total_scans=total_scans)


@router.get(
    "/",
    response_model=FolderListResponse,
)
async def list_folders(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count_result = await db.execute(
        select(func.count())
        .select_from(Folder)
        .where(Folder.user_id == current_user.id)
    )

    total = count_result.scalar_one()

    offset = (page - 1) * page_size

    result = await db.execute(
        _folder_counts_select()
        .where(Folder.user_id == current_user.id)
        .order_by(Folder.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )

    items = [
        _folder_to_response(folder, qr_count=qr_count, total_scans=total_scans)
        for folder, qr_count, total_scans in result.all()
    ]

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch(
    "/{folder_id}/",
    response_model=FolderResponse,
    dependencies=[Depends(verify_csrf_origin)],
)
async def update_folder(
    folder_id: UUID,
    data: FolderUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        _folder_counts_select().where(
            Folder.id == folder_id,
            Folder.user_id == current_user.id,
        )
    )

    row = result.one_or_none()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "Folder not found",
            },
        )

    folder, qr_count, total_scans = row

    if "name" in data.model_fields_set:
        if data.name is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "code": ErrorCode.VALIDATION_ERROR,
                    "message": "Folder name cannot be null",
                },
            )
        folder_name = data.name.strip()
        if not folder_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "code": ErrorCode.VALIDATION_ERROR,
                    "message": "Folder name cannot be empty or whitespace only",
                },
            )

        folder.name = folder_name
        try:
            await db.commit()
            await db.refresh(folder)
        except IntegrityError:
            logger.exception("Integrity error, folder with this name already exists")
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": ErrorCode.CONFLICT,
                    "message": "Folder with this name already exists",
                },
            )
    return _folder_to_response(folder, qr_count=qr_count, total_scans=total_scans)


@router.delete(
    "/{folder_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_origin)],
)
async def delete_folder(
    folder_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Folder).where(
            Folder.id == folder_id,
            Folder.user_id == current_user.id,
        )
    )

    folder = result.scalar_one_or_none()

    if folder is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "Folder not found",
            },
        )

    designs_result = await db.execute(
        select(QrCode.design).where(
            QrCode.folder_id == folder.id,
            QrCode.user_id == current_user.id,
        )
    )
    old_logo_urls = [
        d.get("logoUrl")
        for d in designs_result.scalars().all()
        if isinstance(d, dict) and d.get("logoUrl")
    ]

    await db.delete(folder)
    await db.commit()
    for url in old_logo_urls:
        await delete_logo_by_url(url)

    return None
