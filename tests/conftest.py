import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import config
from app.database import get_db
from app.models.session import UserSession
from app.models.user import User
from app.resolver.router import _recent_scans
from app.utils.types import AuthProvider
from main import app

TEST_DB_URL = URL.create(
    drivername=config.DB_DRIVER,
    username=config.DB_USER,
    password=config.DB_PASSWORD,
    host=config.DB_HOST,
    port=config.DB_PORT,
    database=os.getenv("TEST_DB_NAME", "inoqr_test"),
)

test_engine = create_async_engine(TEST_DB_URL, poolclass=NullPool)
TestSessionLocal = async_sessionmaker(
    bind=test_engine, class_=AsyncSession, expire_on_commit=False
)


async def override_get_db():
    async with TestSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


@pytest.fixture(autouse=True)
def clear_recent_scans():
    _recent_scans.clear()
    yield
    _recent_scans.clear()


@pytest_asyncio.fixture
async def db():
    async with TestSessionLocal() as session:
        await session.execute(text("TRUNCATE TABLE users RESTART IDENTITY CASCADE"))
        await session.commit()
        yield session
        await session.rollback()
        await session.execute(text("TRUNCATE TABLE users RESTART IDENTITY CASCADE"))
        await session.commit()


@pytest_asyncio.fixture
async def client(db):
    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1:8000",
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


async def create_user_with_session(
    db: AsyncSession,
    *,
    name: str,
    email: str,
    provider: AuthProvider,
    provider_user_id: str,
    expires_delta: timedelta = timedelta(days=7),
    created_at: datetime | None = None,
) -> tuple[User, str]:
    user = User(
        name=name,
        email=email,
        provider=provider,
        provider_user_id=provider_user_id,
    )
    db.add(user)
    await db.flush()

    session_created_at = created_at or datetime.now(timezone.utc)
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    db.add(
        UserSession(
            user_id=user.id,
            session_token_hash=token_hash,
            created_at=session_created_at,
            expires_at=session_created_at + expires_delta,
        )
    )
    await db.commit()
    return user, token


@pytest_asyncio.fixture
async def user_a_data(db):
    return await create_user_with_session(
        db,
        name="User A",
        email="user.a@example.com",
        provider=AuthProvider.google,
        provider_user_id="google-user-a",
    )


@pytest_asyncio.fixture
async def user_b_data(db):
    return await create_user_with_session(
        db,
        name="User B",
        email="user.b@example.com",
        provider=AuthProvider.github,
        provider_user_id="github-user-b",
    )


@pytest_asyncio.fixture
async def auth_client_a(user_a_data, client):
    _, token = user_a_data
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1:8000",
        cookies={config.session_cookie_name: token},
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def auth_client_b(user_b_data, client):
    _, token = user_b_data
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1:8000",
        cookies={config.session_cookie_name: token},
    ) as ac:
        yield ac
