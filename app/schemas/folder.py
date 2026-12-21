from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class FolderCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)


class FolderUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)


class FolderResponse(BaseModel):
    model_config = {"from_attributes": True}
    id: UUID
    user_id: UUID
    name: str
    qr_count: int = 0
    total_scans: int = 0
    created_at: datetime
    updated_at: datetime


class FolderListResponse(BaseModel):
    items: list[FolderResponse]
    total: int
    page: int
    page_size: int
