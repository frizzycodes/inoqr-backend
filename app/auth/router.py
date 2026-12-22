from fastapi import APIRouter, Request, Depends, Query, Response
from authlib.integrations.base_client.errors import MismatchingStateError, OAuthError
from app.config import config
from app.auth.oauth import oauth
from app.auth.dependencies import (
    get_current_user,
    session_cookie_scheme,
    verify_csrf_origin,
)
from app.schemas.user import UserResponse
from app.schemas.error import ErrorResponse
from app.models.qr_code import QrCode
from app.models.user import User
from app.storage import delete_logo_by_url
from sqlalchemy import select
from app.database import get_db
from app.utils.url import validate_return_to, redirect_to_frontend
from app.auth.service import (
    get_or_create_user,
    create_session,
    discard_session,
    delete_user,
)
from app.utils.types import AuthProvider
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.get("/login/google/", status_code=302, description=(
        "Redirects to Google OAuth.\n\n"
        "# [Open Google Login](/api/v1/auth/login/google/?return_to=/docs/)\n\n"
        "(don't use **Execute** — browsers block cross-origin `fetch()` redirects)."
    ),)
async def login_with_google(request: Request, return_to: str = Query("/")):
    request.session["return_to"] = validate_return_to(return_to)
    redirect_uri = request.url_for("google_auth_callback")
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/google/callback/", status_code=302)
async def google_auth_callback(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        token = await oauth.google.authorize_access_token(request)
        profile: dict = token["userinfo"]
        user = await get_or_create_user(profile, AuthProvider.google, db)
        session_token = await create_session(user, db)
        await db.commit()

    except MismatchingStateError:
        logger.exception("Google authentication failed")
        return redirect_to_frontend("/?error=authentication_failed")

    except OAuthError:
        logger.exception("Google authentication failed")
        return redirect_to_frontend("/?error=authentication_failed")

    except IntegrityError:
        await db.rollback()
        logger.exception("Integrity error during Google OAuth callback")
        return redirect_to_frontend("/?error=authentication_failed")

    except Exception:
        logger.exception("Unexpected error during Google OAuth callback")
        return redirect_to_frontend("/?error=server_error")

    redirect = redirect_to_frontend(request.session.pop("return_to", "/"))
    redirect.set_cookie(
        key=config.session_cookie_name,
        value=session_token,
        secure=config.session_cookie_secure,
        httponly=True,
        path="/",
        samesite=config.session_cookie_samesite,
        max_age=604800,
    )
    return redirect


@router.get("/login/github/", status_code=302, description=(
        "Redirects to GitHub OAuth.\n\n"
        "# [Open GitHub Login](/api/v1/auth/login/github/?return_to=/docs/) \n\n"
        "(don't use **Execute** — browsers block cross-origin `fetch()` redirects)."
    ),)
async def login_with_github(request: Request, return_to: str = Query("/")):
    request.session["return_to"] = validate_return_to(return_to)
    redirect_uri = request.url_for("github_auth_callback")
    return await oauth.github.authorize_redirect(request, redirect_uri)


@router.get("/github/callback/", status_code=302)
async def github_auth_callback(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        token = await oauth.github.authorize_access_token(request)
        profile_response = await oauth.github.get("user", token=token)
        email_response = await oauth.github.get(
            "user/emails",
            token=token,
        )
        profile_response.raise_for_status()
        email_response.raise_for_status()
        verified_email = None
        for item in email_response.json():
            if item.get("primary") and item.get("verified"):
                verified_email = item.get("email")
                break
        if verified_email is None:
            return redirect_to_frontend("/?error=authentication_failed")

        profile: dict = profile_response.json()
        profile["email"] = verified_email
        user = await get_or_create_user(profile, AuthProvider.github, db)
        session_token = await create_session(user, db)
        await db.commit()
    except MismatchingStateError:
        logger.exception("GitHub authentication failed")
        return redirect_to_frontend("/?error=authentication_failed")

    except OAuthError:
        logger.exception("GitHub authentication failed")
        return redirect_to_frontend("/?error=authentication_failed")

    except IntegrityError:
        await db.rollback()
        logger.exception("Integrity error during GitHub OAuth callback")
        return redirect_to_frontend("/?error=authentication_failed")

    except Exception:
        logger.exception("Unexpected error during GitHub OAuth callback")
        return redirect_to_frontend("/?error=server_error")

    redirect = redirect_to_frontend(request.session.pop("return_to", "/"))
    redirect.set_cookie(
        key=config.session_cookie_name,
        value=session_token,
        secure=config.session_cookie_secure,
        httponly=True,
        path="/",
        samesite=config.session_cookie_samesite,
        max_age=604800,
    )
    return redirect


@router.get(
    "/me/",
    response_model=UserResponse,
    status_code=200,
    responses={
        401: {"model": ErrorResponse},
    },
)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post(
    "/logout/",
    status_code=200,
    dependencies=[Depends(verify_csrf_origin)],
)
async def logout(
    response: Response,
    db: AsyncSession = Depends(get_db),
    session_token: str | None = Depends(session_cookie_scheme),
):
    if session_token is not None:
        await discard_session(session_token, db)
        await db.commit()
    response.delete_cookie(
        key=config.session_cookie_name,
        path="/",
        secure=config.session_cookie_secure,
        httponly=True,
        samesite=config.session_cookie_samesite,
    )
    return {"message": "Logged out successfully"}


@router.delete(
    "/account/",
    status_code=200,
    dependencies=[Depends(verify_csrf_origin)],
)
async def delete_account(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    designs_result = await db.execute(
        select(QrCode.design).where(QrCode.user_id == current_user.id)
    )
    old_logo_urls = [
        d.get("logoUrl")
        for d in designs_result.scalars().all()
        if isinstance(d, dict) and d.get("logoUrl")
    ]
    await delete_user(current_user, db)
    await db.commit()
    for url in old_logo_urls:
        await delete_logo_by_url(url)
    response.delete_cookie(
        key=config.session_cookie_name,
        path="/",
        secure=config.session_cookie_secure,
        httponly=True,
        samesite=config.session_cookie_samesite,
    )
    return {"message": "Account deleted successfully"}
