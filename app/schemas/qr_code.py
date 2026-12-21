from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class QrCodeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    destination: HttpUrl
    folder_id: UUID | None = None


class QrCodeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    destination: HttpUrl | None = None


class QrCodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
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


class DeleteQrList(BaseModel):
    items: list[UUID] = Field(..., min_length=1, max_length=100)


class DeleteQrListResponse(BaseModel):
    deleted_count: int


class MoveQr(BaseModel):
    folder_id: UUID | None


class MoveQrList(BaseModel):
    items: list[UUID] = Field(..., min_length=1, max_length=100)
    folder_id: UUID | None


class MoveQrListResponse(BaseModel):
    moved_count: int
