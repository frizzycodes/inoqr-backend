import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-f]{3}|[0-9a-f]{6})$", re.IGNORECASE)


def _normalize_hex(value: str, *, allow_empty: bool = False) -> str:
    cleaned = value.strip()
    if allow_empty and cleaned == "":
        return ""
    if not _HEX_COLOR_RE.fullmatch(cleaned):
        raise ValueError("Color must be a 3- or 6-digit hex string (e.g. #000000)")
    hex_digits = cleaned[1:]
    if len(hex_digits) == 3:
        hex_digits = "".join(ch * 2 for ch in hex_digits)
    return f"#{hex_digits.upper()}"


QrModuleStyle = Literal[
    "square",
    "rounded",
    "dots",
    "extra-rounded",
    "classy",
    "classy-rounded",
]
QrEyeBorderStyle = Literal[
    "square",
    "extra-rounded",
    "circle",
    "leaf",
    "dome",
    "dome-br",
    "arch",
    "soft-br",
    "petal",
    "shield",
    "skewed",
    "teardrop",
    "cut-corner",
    "cut-corner-br",
    "brush",
]
QrEyeCenterStyle = Literal[
    "square",
    "dot",
    "diamond",
    "round",
    "leaf",
    "dome",
    "dome-br",
    "skewed",
    "brush",
    "star",
    "burst",
    "notched-x",
    "rounded-x",
    "plus",
    "clover",
    "heart",
]
QrLogoType = Literal["none", "builtin", "upload"]
QrLogoSize = Literal["sm", "md", "lg"]
QrErrorCorrection = Literal["L", "M", "Q", "H"]

QrGeometryId = Literal[
    "dot-matrix",
    "soft-blocks",
    "diamond-grid",
    "hexa",
    "star-pixels",
    "pill-code",
    "micro-pixel",
    "triad",
    "crosspoint",
    "cutline",
    "bubbles",
    "stardust",
    "gem",
    "maze",
    "hearts",
    "leaf",
    "dash-bars",
    "notched-x",
    "rounded-x",
    "sparkles",
    "tilted",
]

QrModuleMotif = Literal[
    "none",
    "dot-matrix",
    "diamond-grid",
    "hexa",
    "star-pixels",
    "pill-code",
    "triad",
    "crosspoint",
    "cutline",
    "bubbles",
    "stardust",
    "gem",
    "maze",
    "hearts",
    "leaf",
    "dash-bars",
    "notched-x",
    "rounded-x",
    "sparkles",
    "tilted",
]

QrBuiltinLogo = Literal[
    "link",
    "globe",
    "wifi",
    "mail",
    "phone",
    "contact",
    "location",
    "download",
    "document",
    "calendar",
]


class QrForegroundGradient(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    from_color: str = Field(..., alias="from")
    to: str
    rotation: float = Field(default=45, ge=0, le=360)

    @field_validator("from_color", "to")
    @classmethod
    def validate_gradient_hex(cls, value: str) -> str:
        return _normalize_hex(value)


class QrDesign(BaseModel):
    """Mirrors frontend QRCustomization (uses object-storage logoUrl, never base64)."""

    model_config = ConfigDict(extra="forbid")

    geometryId: QrGeometryId | None = None
    fgGradient: QrForegroundGradient | None = None
    moduleStyle: QrModuleStyle = "square"
    foregroundColor: str = "#000000"
    backgroundColor: str = "#FFFFFF"
    eyeBorderStyle: QrEyeBorderStyle = "square"
    eyeCenterStyle: QrEyeCenterStyle = "square"
    eyeBorderColor: str = ""
    eyeCenterColor: str = ""
    logoType: QrLogoType = "none"
    builtinLogo: QrBuiltinLogo | None = None
    builtinLogoColor: str = ""
    logoUrl: HttpUrl | None = None
    logoSize: QrLogoSize = "md"
    errorCorrection: QrErrorCorrection = "M"
    moduleMotif: QrModuleMotif = "none"

    @field_validator("foregroundColor", "backgroundColor")
    @classmethod
    def validate_required_hex(cls, value: str) -> str:
        return _normalize_hex(value)

    @field_validator("eyeBorderColor", "eyeCenterColor", "builtinLogoColor")
    @classmethod
    def validate_optional_hex(cls, value: str) -> str:
        return _normalize_hex(value, allow_empty=True)

    @model_validator(mode="after")
    def normalize_logo_fields(self) -> "QrDesign":
        # Clear inactive logo fields (frontend may leave stale values when switching)
        if self.logoType == "none":
            self.builtinLogo = None
            self.logoUrl = None
        elif self.logoType == "builtin":
            if self.builtinLogo is None:
                raise ValueError("builtinLogo is required when logoType is 'builtin'")
            self.logoUrl = None
        elif self.logoType == "upload":
            if self.logoUrl is None:
                raise ValueError("logoUrl is required when logoType is 'upload'")
            self.builtinLogo = None
        return self


class LogoUploadResponse(BaseModel):
    logo_url: str


class QrCodeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    destination: HttpUrl
    folder_id: UUID | None = None
    design: QrDesign | None = None


class QrCodeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    destination: HttpUrl | None = None
    design: QrDesign | None = None


class QrCodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    folder_id: UUID | None
    slug: str
    destination: str
    resolver_url: str | None = None
    design: QrDesign | None = None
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
