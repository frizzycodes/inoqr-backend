import hashlib
import hmac
import re
import time

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import config
from app.database import get_db
from app.models import QrCode, QrScans
from app.utils.url import redirect_to_frontend

router = APIRouter(tags=["Resolver"])

# Matches generate_qr_slug() charset (alphanumeric) and DB column VARCHAR(25)
SLUG_PATTERN = re.compile(r"^[A-Za-z0-9]{1,25}$")

# Per-process, privacy-preserving duplicate-scan guard (salted HMAC of client IP held only in RAM)
DEDUP_WINDOW_SECONDS = 10.0
_MAX_TRACKED_KEYS = 10_000

_recent_scans: dict[tuple[str, object], float] = {}


def _client_key(request: Request) -> str | None:
    host = request.client.host if request.client else None
    if not host:
        return None
    return hmac.new(
        config.SECRET_KEY.encode("utf-8"),
        host.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _is_duplicate_scan(client_key: str, qr_id: object, now: float) -> bool:
    if len(_recent_scans) > _MAX_TRACKED_KEYS:
        cutoff = now - DEDUP_WINDOW_SECONDS
        expired = [k for k, ts in _recent_scans.items() if ts <= cutoff]
        for k in expired:
            del _recent_scans[k]
        if len(_recent_scans) > _MAX_TRACKED_KEYS:
            _recent_scans.pop(next(iter(_recent_scans)))

    key = (client_key, qr_id)
    last_seen = _recent_scans.get(key)
    if last_seen is not None and (now - last_seen) < DEDUP_WINDOW_SECONDS:
        return True
    _recent_scans[key] = now
    return False


@router.get("/r/{slug}/")
async def resolve_qr(
    slug: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    if not SLUG_PATTERN.fullmatch(slug):
        return redirect_to_frontend(
            "/?error=qr_not_found",
            status_code=302,
        )

    stmt = select(QrCode.id, QrCode.destination).where(QrCode.slug == slug)

    result = await db.execute(stmt)
    row = result.one_or_none()

    if row is None:
        return redirect_to_frontend(
            "/?error=qr_not_found",
            status_code=302,
        )

    qr_id, destination_url = row

    client_key = _client_key(request)
    if client_key is None or not _is_duplicate_scan(client_key, qr_id, time.monotonic()):
        db.add(QrScans(qr_id=qr_id))
        await db.commit()

    return RedirectResponse(
        url=destination_url,
        status_code=302,
    )
