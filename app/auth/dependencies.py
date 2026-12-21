from app.models.user import User
from app.models.session import UserSession
from fastapi import HTTPException, Depends, Request
from urllib.parse import urlsplit
from app.config import config
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database import get_db
from app.utils.types import ErrorCode
import hashlib
from fastapi.security import APIKeyCookie

session_cookie_scheme = APIKeyCookie(
    name=config.session_cookie_name,
    auto_error=False,
)


def verify_csrf_origin(request: Request) -> None:
    """Block cross-site browser requests that bypass CORS preflight."""
    allowed_origins = {config.FRONTEND_URL.rstrip("/")}
    if config.DEBUG:
        allowed_origins.add(config.API_BASE_URL.rstrip("/"))

    origin = request.headers.get("origin")
    if origin is not None:
        if origin.rstrip("/") not in allowed_origins:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": ErrorCode.HTTP_ERROR,
                    "message": "Invalid request origin",
                },
            )
        return

    referer = request.headers.get("referer")
    if referer is not None:
        parts = urlsplit(referer)
        referer_origin = f"{parts.scheme}://{parts.netloc}".rstrip("/")
        if referer_origin not in allowed_origins:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": ErrorCode.HTTP_ERROR,
                    "message": "Invalid request origin",
                },
            )

async def get_current_user(
    db: AsyncSession = Depends(get_db),
    session_token: str | None = Depends(session_cookie_scheme),
) -> User:
    if session_token is None:
        raise HTTPException(
            status_code=401,
            detail={
                "code": ErrorCode.UNAUTHORIZED,
                "message": "Authentication required",
            },
        )
    stmt = (
        select(User)
        .join(User.sessions)
        .where(
            UserSession.session_token_hash
            == hashlib.sha256(session_token.encode("utf-8")).hexdigest(),
            UserSession.expires_at > func.current_timestamp(),
        )
    )
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=401,
            detail={
                "code": ErrorCode.UNAUTHORIZED,
                "message": "Invalid session",
            },
        )
    return user
