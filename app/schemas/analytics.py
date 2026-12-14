from pydantic import BaseModel
from uuid import UUID
from datetime import date


class DailyScan(BaseModel):
    date: date
    count: int


class QrAnalyticsResponse(BaseModel):
    qr_id: UUID
    total_scans: int
    period_days: int
    daily_scans: list[DailyScan]
