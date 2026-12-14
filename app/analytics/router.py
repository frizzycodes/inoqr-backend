from app.database import get_db
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends, Query, HTTPException, APIRouter
import uuid
from app.utils.types import ErrorCode
from app.models import QrScans, User, QrCode
from app.auth.dependencies import get_current_user
from sqlalchemy import select, func
from datetime import timedelta, timezone, datetime
from app.schemas.analytics import DailyScan, QrAnalyticsResponse

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/{qr_id}/", response_model=QrAnalyticsResponse)
async def get_qr_analytics(
    qr_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    days: int = Query(default=30, ge=1, le=365, alias="days"),
    current_user: User = Depends(get_current_user),
):

    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    cutoff = today_start - timedelta(days=days - 1)
    stmt = (
        select(
            func.date_trunc("day", func.timezone("UTC", QrScans.scanned_at)).label(
                "date"
            ),
            func.count(QrScans.id).label("count"),
        )
        .select_from(QrCode)
        .outerjoin(QrCode.qr_scans.and_(QrScans.scanned_at >= cutoff))
        .where(QrCode.id == qr_id, current_user.id == QrCode.user_id)
        .group_by(func.date_trunc("day", func.timezone("UTC", QrScans.scanned_at)))
        .order_by(
            func.date_trunc("day", func.timezone("UTC", QrScans.scanned_at)).desc()
        )
    )

    result = await db.execute(stmt)
    rows = result.all()
    if not rows:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.NOT_FOUND,
                "message": "QR code not found",
            },
        )
    daily_scans: list[DailyScan] = [
        DailyScan(date=date.date(), count=count)
        for date, count in rows
        if date is not None
    ]
    return {
        "qr_id": qr_id,
        "total_scans": sum(count for date, count in rows),
        "period_days": days,
        "daily_scans": daily_scans,
    }
