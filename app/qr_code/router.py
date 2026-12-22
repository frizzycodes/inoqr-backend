from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select, func, delete, update, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from app.utils.types import ErrorCode
from app.auth.dependencies import get_current_user, verify_csrf_origin
from app.database import get_db
from app.models import QrCode, QrScans
from app.models.user import User
from app.schemas.qr_code import (
    QrCodeCreate,
    QrCodeListResponse,
    QrCodeResponse,
    QrCodeUpdate,
    DeleteQrList,
    DeleteQrListResponse,
    MoveQr,
    MoveQrList,
    MoveQrListResponse,
    LogoUploadResponse,
)
from app.storage import (
    LOGO_FILENAME_RE,
    delete_logo_by_url,
    get_logo,
    upload_logo,
)
from app.qr_code.service import (
    create_qr_code,
    qr_code_to_response,
    ensure_folder_owned,
)
import logging

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/qrs",
    tags=["QR Codes"],
)

MAX_LOGO_BYTES = 2 * 1024 * 1024  # 2 MB
_ALLOWED_LOGO_TYPES: dict[str, str] = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
}


def _matches_image_signature(data: bytes, ext: str) -> bool:
    if ext == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == "jpg":
        return data.startswith(b"\xff\xd8\xff")
    if ext == "webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


@router.post(
    "/logo/",
    response_model=LogoUploadResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_origin)],
)
async def upload_qr_logo(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    ext = _ALLOWED_LOGO_TYPES.get((file.content_type or "").lower())
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": ErrorCode.VALIDATION_ERROR,
                "message": "Logo must be a PNG, JPEG, or WebP image",
            },
        )

    data = await file.read(MAX_LOGO_BYTES + 1)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": ErrorCode.VALIDATION_ERROR,
                "message": "Logo file cannot be empty",
            },
        )
    if len(data) > MAX_LOGO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "code": ErrorCode.VALIDATION_ERROR,
                "message": "Logo file must be 2 MB or smaller",
            },
        )
    if not _matches_image_signature(data, ext):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": ErrorCode.VALIDATION_ERROR,
                "message": "File contents do not match declared image type",
            },
        )

    logo_url = await upload_logo(data, ext, file.content_type.lower())
    return {"logo_url": logo_url}


@router.get("/logo/{filename}")
async def serve_qr_logo(filename: str):
    if not LOGO_FILENAME_RE.fullmatch(filename):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "Logo not found",
            },
        )
    result = await get_logo(filename)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "Logo not found",
            },
        )
    body, content_type = result
    return Response(
        content=body,
        media_type=content_type,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.post(
    "/",
    response_model=QrCodeResponse,
    response_model_exclude={"total_scans"},
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_origin)],
)
async def create_qr(
    data: QrCodeCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    qr_name = data.name.strip()
    if not qr_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": ErrorCode.VALIDATION_ERROR,
                "message": "QR code name cannot be empty or whitespace only",
            },
        )

    if data.folder_id is not None:
        await ensure_folder_owned(
            db,
            data.folder_id,
            current_user.id,
        )

    qr_code = await create_qr_code(
        db=db,
        name=qr_name,
        user_id=current_user.id,
        destination=str(data.destination),
        folder_id=data.folder_id,
        design=(
            data.design.model_dump(mode="json", by_alias=True)
            if data.design is not None
            else None
        ),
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
    root_only: bool = Query(False),
    search: str | None = Query(None, max_length=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if folder_id is not None and root_only:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": ErrorCode.VALIDATION_ERROR,
                "message": "Cannot filter by both folder_id and root_only",
            },
        )

    filters = [QrCode.user_id == current_user.id]

    if folder_id is not None:
        await ensure_folder_owned(db,folder_id,current_user.id)
        filters.append(QrCode.folder_id == folder_id)
    elif root_only:
        filters.append(QrCode.folder_id.is_(None))

    if search is not None:
        term = search.strip()
        if term:
            escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            filters.append(
                or_(
                    QrCode.name.ilike(pattern, escape="\\"),
                    QrCode.slug.ilike(pattern, escape="\\"),
                    QrCode.destination.ilike(pattern, escape="\\"),
                )
            )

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


@router.post(
    "/bulk-delete/",
    status_code=status.HTTP_200_OK,
    response_model=DeleteQrListResponse,
    dependencies=[Depends(verify_csrf_origin)],
)
async def delete_qr_codes(
    data: DeleteQrList,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    unique_ids = set(data.items)

    count_result = await db.execute(
        select(func.count())
        .select_from(QrCode)
        .where(
            QrCode.id.in_(unique_ids),
            QrCode.user_id == current_user.id,
        )
    )
    found_count = count_result.scalar_one()

    if found_count != len(unique_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "One or more QR codes not found",
            },
        )

    designs_result = await db.execute(
        select(QrCode.design).where(
            QrCode.id.in_(unique_ids),
            QrCode.user_id == current_user.id,
        )
    )
    old_logo_urls = [
        d.get("logoUrl") for d in designs_result.scalars().all() if isinstance(d, dict) and d.get("logoUrl")
    ]

    stmt = delete(QrCode).where(
        QrCode.id.in_(unique_ids),
        QrCode.user_id == current_user.id,
    )
    delete_result = await db.execute(stmt)
    await db.commit()
    for url in old_logo_urls:
        await delete_logo_by_url(url)
    return {"deleted_count": delete_result.rowcount}


@router.patch(
    "/bulk-move/",
    status_code=status.HTTP_200_OK,
    response_model=MoveQrListResponse,
    dependencies=[Depends(verify_csrf_origin)],
)
async def move_qr_codes(
    data: MoveQrList,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if data.folder_id is not None:
        await ensure_folder_owned(db, data.folder_id, current_user.id)

    unique_ids = set(data.items)

    count_result = await db.execute(
        select(func.count())
        .select_from(QrCode)
        .where(
            QrCode.id.in_(unique_ids),
            QrCode.user_id == current_user.id,
        )
    )
    found_count = count_result.scalar_one()

    if found_count != len(unique_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "One or more QR codes not found",
            },
        )

    stmt = (
        update(QrCode)
        .where(
            QrCode.id.in_(unique_ids),
            QrCode.user_id == current_user.id,
        )
        .values(folder_id=data.folder_id)
    )
    try:
        move_result = await db.execute(stmt)
        await db.commit()
    except IntegrityError:
        logger.exception(
            "Integrity error, QR code with this name already exists in the folder"
        )
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": ErrorCode.CONFLICT,
                "message": "One or more QR codes with the same name already exist in the destination",
            },
        )

    return {"moved_count": move_result.rowcount}


@router.patch(
    "/move/{qr_id}/",
    response_model=QrCodeResponse,
    response_model_exclude={"total_scans"},
    dependencies=[Depends(verify_csrf_origin)],
)
async def move_qr_code(
    qr_id: UUID,
    data: MoveQr,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if data.folder_id is not None:
        await ensure_folder_owned(db, data.folder_id, current_user.id)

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
    qr_code.folder_id = data.folder_id
    try:
        await db.commit()
        await db.refresh(qr_code)
    except IntegrityError:
        logger.exception(
            "Integrity error, QR code with this name already exists in the folder"
        )
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": ErrorCode.CONFLICT,
                "message": "QR code with this name already exists in the folder",
            },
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


@router.patch(
    "/{qr_id}/",
    response_model=QrCodeResponse,
    response_model_exclude={"total_scans"},
    dependencies=[Depends(verify_csrf_origin)],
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
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "code": ErrorCode.VALIDATION_ERROR,
                    "message": "QR code destination cannot be null",
                },
            )
        qr_code.destination = str(data.destination)

    if "name" in data.model_fields_set:
        if data.name is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "code": ErrorCode.VALIDATION_ERROR,
                    "message": "QR code name cannot be null",
                },
            )
        qr_name = data.name.strip()
        if not qr_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "code": ErrorCode.VALIDATION_ERROR,
                    "message": "QR code name cannot be empty or whitespace only",
                },
            )
        qr_code.name = qr_name

    old_logo_url = (
        qr_code.design.get("logoUrl") if isinstance(qr_code.design, dict) else None
    )
    new_logo_url = old_logo_url

    if "design" in data.model_fields_set:
        new_design = (
            data.design.model_dump(mode="json", by_alias=True)
            if data.design is not None
            else None
        )
        qr_code.design = new_design
        new_logo_url = new_design.get("logoUrl") if isinstance(new_design, dict) else None

    if (
        "name" in data.model_fields_set
        or "destination" in data.model_fields_set
        or "design" in data.model_fields_set
    ):
        try:
            await db.commit()
            await db.refresh(qr_code)
        except IntegrityError:
            logger.exception("Integrity error, QR code with this name already exists")
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": ErrorCode.CONFLICT,
                    "message": "QR code with this name already exists",
                },
            )
        if old_logo_url and old_logo_url != new_logo_url:
            await delete_logo_by_url(old_logo_url)

    return qr_code_to_response(qr_code)


@router.delete(
    "/{qr_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_origin)],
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

    old_logo_url = (
        qr_code.design.get("logoUrl") if isinstance(qr_code.design, dict) else None
    )
    await db.delete(qr_code)
    await db.commit()
    if old_logo_url:
        await delete_logo_by_url(old_logo_url)
