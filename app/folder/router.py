from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.types import ErrorCode
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.folder import Folder
from app.models.qr_code import QrCode
from app.models.user import User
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


@router.post(
    "/",
    response_model=FolderResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_folder(
    data: FolderCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    folder_name = data.name.strip()

    if not folder_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": ErrorCode.VALIDATION_ERROR,
                "message": "Folder name cannot be empty or whitespace only",
            },
        )

    result = await db.execute(
        select(Folder).where(
            Folder.user_id == current_user.id,
            Folder.name == folder_name,
        )
    )

    existing_folder = result.scalar_one_or_none()

    if existing_folder is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": ErrorCode.CONFLICT,
                "message": "Folder with this name already exists",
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
        logger.exception("Integrity Error, Folder alredy exists with the name")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": ErrorCode.CONFLICT,
                "message": "Folder with this name already exists",
            },
        )

    return folder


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

    return folder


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
        select(Folder)
        .where(Folder.user_id == current_user.id)
        .order_by(Folder.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )

    folders = result.scalars().all()

    return {
        "items": folders,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch(
    "/{folder_id}/",
    response_model=FolderResponse,
)
async def update_folder(
    folder_id: UUID,
    data: FolderUpdate,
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

    if "name" in data.model_fields_set:
        if data.name is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "code": ErrorCode.VALIDATION_ERROR,
                    "message": "Folder name cannot be null or empty",
                },
            )
        folder_name = data.name.strip()
        if not folder_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "code": ErrorCode.VALIDATION_ERROR,
                    "message": "Folder name cannot be empty or whitespace only",
                },
            )

        duplicate_result = await db.execute(
            select(Folder).where(
                Folder.user_id == current_user.id,
                Folder.name == folder_name,
                Folder.id != folder_id,
            )
        )

        duplicate_folder = duplicate_result.scalar_one_or_none()

        if duplicate_folder is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": ErrorCode.CONFLICT,
                    "message": "Folder with this name already exists",
                },
            )
        folder.name = folder_name
        try:
            await db.commit()
            await db.refresh(folder)
        except IntegrityError:
            logger.exception("Integrity Error, Folder alredy exists with the name")
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": ErrorCode.CONFLICT,
                    "message": "Folder with this name already exists",
                },
            )
    return folder


@router.delete(
    "/{folder_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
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

    await db.execute(
        update(QrCode)
        .where(
            QrCode.folder_id == folder_id,
            QrCode.user_id == current_user.id,
        )
        .values(folder_id=None)
    )

    await db.delete(folder)
    await db.commit()

    return None
