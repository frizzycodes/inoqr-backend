from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, HttpUrl


class QrCodeCreate(BaseModel):
    destination: HttpUrl
    folder_id: UUID | None = None


class QrCodeUpdate(BaseModel):
    destination: HttpUrl | None = None
    folder_id: UUID | None = None


class QrCodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    folder_id: UUID | None
    slug: str
    destination: str
    resolver_url: str | None = None
    total_scans: int | None = None
    created_at: datetime
    updated_at: datetime


class QrCodeListResponse(BaseModel):
    items: list[QrCodeResponse]
    total: int
    page: int
    page_size: int
