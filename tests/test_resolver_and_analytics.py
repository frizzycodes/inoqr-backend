from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.config import config
from app.models.qr_scans import QrScans


async def test_resolver_redirects_and_handles_invalid_slugs(db, client, auth_client_a):
    qr = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Home", "destination": "https://example.com/home"},
        )
    ).json()

    # Valid slug -> 302 to destination + 1 scan row
    res = await client.get(f"/r/{qr['slug']}/", follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["location"] == "https://example.com/home"

    count = (await db.execute(select(func.count()).select_from(QrScans))).scalar_one()
    assert count == 1

    # Invalid format & unknown slug -> 302 to frontend error notice, no new scans
    expected_error = f"{config.FRONTEND_URL.rstrip('/')}/?error=qr_not_found"
    for bad_slug in ("bad-slug!", "a" * 26, "NotFound1"):
        res = await client.get(f"/r/{bad_slug}/", follow_redirects=False)
        assert res.status_code == 302
        assert res.headers["location"] == expected_error

    count = (await db.execute(select(func.count()).select_from(QrScans))).scalar_one()
    assert count == 1


async def test_resolver_deduplicates_repeat_hits_within_window(db, client, auth_client_a):
    qr = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Dedup", "destination": "https://example.com/dedup"},
        )
    ).json()

    first = await client.get(f"/r/{qr['slug']}/", follow_redirects=False)
    second = await client.get(f"/r/{qr['slug']}/", follow_redirects=False)

    assert first.status_code == 302
    assert second.status_code == 302
    assert first.headers["location"] == "https://example.com/dedup"
    assert second.headers["location"] == "https://example.com/dedup"

    count = (await db.execute(select(func.count()).select_from(QrScans))).scalar_one()
    assert count == 1


async def test_analytics_zero_scans_returns_200_empty(auth_client_a):
    qr = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "NoScans", "destination": "https://example.com/empty"},
        )
    ).json()

    res = await auth_client_a.get(f"/api/v1/analytics/{qr['id']}/")
    assert res.status_code == 200
    assert res.json() == {
        "qr_id": qr["id"],
        "total_scans": 0,
        "period_days": 30,
        "daily_scans": [],
    }


async def test_analytics_respects_days_window(db, auth_client_a):
    qr = (
        await auth_client_a.post(
            "/api/v1/qrs/",
            json={"name": "Window", "destination": "https://example.com/window"},
        )
    ).json()

    now = datetime.now(timezone.utc)
    yesterday = now - timedelta(days=1)
    too_old = now - timedelta(days=10)

    db.add_all(
        [
            QrScans(qr_id=qr["id"], scanned_at=now),
            QrScans(qr_id=qr["id"], scanned_at=now),
            QrScans(qr_id=qr["id"], scanned_at=yesterday),
            QrScans(qr_id=qr["id"], scanned_at=too_old),
        ]
    )
    await db.commit()

    res = await auth_client_a.get(f"/api/v1/analytics/{qr['id']}/?days=7")
    assert res.status_code == 200
    body = res.json()
    assert body["period_days"] == 7
    assert body["total_scans"] == 3
    assert body["daily_scans"] == [
        {"date": now.date().isoformat(), "count": 2},
        {"date": yesterday.date().isoformat(), "count": 1},
    ]
