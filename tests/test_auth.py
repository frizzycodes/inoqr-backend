from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.config import config
from app.models.folder import Folder
from app.models.qr_code import QrCode
from app.models.qr_scans import QrScans
from app.models.session import UserSession
from app.utils.types import AuthProvider
from tests.conftest import create_user_with_session


async def test_me_requires_valid_non_expired_session(db, client, user_a_data):
    user_a, valid_token = user_a_data

    # Missing cookie -> 401
    res = await client.get("/api/v1/auth/me/")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"

    # Expired session (valid wrt chk_session_expiry: created 2 days ago, expired 1 day ago) -> 401
    _, expired_token = await create_user_with_session(
        db,
        name="Expired User",
        email="expired@example.com",
        provider=AuthProvider.google,
        provider_user_id="google-expired",
        created_at=datetime.now(timezone.utc) - timedelta(days=2),
        expires_delta=timedelta(days=1),
    )
    client.cookies.set(config.session_cookie_name, expired_token)
    res = await client.get("/api/v1/auth/me/")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"

    # Valid session -> 200
    client.cookies.set(config.session_cookie_name, valid_token)
    res = await client.get("/api/v1/auth/me/")
    assert res.status_code == 200
    assert res.json() == {
        "name": user_a.name,
        "email": user_a.email,
        "image_url": user_a.image_url,
        "provider": user_a.provider.value,
    }


async def test_logout_invalidates_session_server_side(db, client, user_a_data):
    _, token = user_a_data

    client.cookies.set(config.session_cookie_name, token)
    res = await client.post("/api/v1/auth/logout/")
    assert res.status_code == 200

    # Session row deleted from DB
    count = (
        await db.execute(select(func.count()).select_from(UserSession))
    ).scalar_one()
    assert count == 0

    # Reusing the raw token still fails
    client.cookies.set(config.session_cookie_name, token)
    res = await client.get("/api/v1/auth/me/")
    assert res.status_code == 401


async def test_delete_account_cascades_all_user_data(db, auth_client_a):
    folder_res = await auth_client_a.post("/api/v1/folders/", json={"name": "Work"})
    assert folder_res.status_code == 201
    folder_id = folder_res.json()["id"]

    qr_res = await auth_client_a.post(
        "/api/v1/qrs/",
        json={
            "name": "Site",
            "destination": "https://example.com",
            "folder_id": folder_id,
        },
    )
    assert qr_res.status_code == 201
    qr_id = qr_res.json()["id"]

    db.add(QrScans(qr_id=qr_id))
    await db.commit()

    del_res = await auth_client_a.delete("/api/v1/auth/account/")
    assert del_res.status_code == 200

    for model in (UserSession, Folder, QrCode, QrScans):
        count = (await db.execute(select(func.count()).select_from(model))).scalar_one()
        assert count == 0


async def test_csrf_guard_rejects_mismatched_origin(auth_client_a):
    headers = {"Origin": "https://evil.example.com"}

    for method, path, payload in [
        ("POST", "/api/v1/folders/", {"name": "Blocked"}),
        ("POST", "/api/v1/qrs/", {"name": "Blocked", "destination": "https://example.com"}),
        ("POST", "/api/v1/auth/logout/", None),
        ("DELETE", "/api/v1/auth/account/", None),
    ]:
        res = await auth_client_a.request(method, path, json=payload, headers=headers)
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "FORBIDDEN"
