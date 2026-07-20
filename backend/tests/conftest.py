import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.core.config import settings
from app.core.redis_client import get_redis
from app.db.deps import get_db
from app.main import app

test_engine = create_async_engine(settings.test_database_url)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def db_session():
    # join_transaction_mode="create_savepoint" is required here: if any code under
    # test calls session.commit() (every service function from Task 4 onward does),
    # a plain bind-to-connection session would commit the outer transaction for real
    # and leak data across tests. This mode wraps each commit in a SAVEPOINT instead,
    # keeping the outer transaction intact for the final rollback below.
    async with test_engine.connect() as conn:
        await conn.begin()
        session = AsyncSession(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")
        yield session
        await session.close()
        await conn.rollback()


@pytest_asyncio.fixture
async def client(db_session, monkeypatch):
    async def _get_db_override():
        yield db_session

    # Mock Redis for tests - tracks blacklisted tokens
    class MockRedis:
        def __init__(self):
            self.blacklist = {}

        async def exists(self, key: str) -> bool:
            return key in self.blacklist

        async def set(self, key: str, value: str = None, ex: int = None) -> None:
            self.blacklist[key] = True

        async def expire(self, key: str, seconds: int) -> None:
            pass

        async def flushdb(self) -> None:
            self.blacklist.clear()

    mock_redis_instance = MockRedis()

    def mock_get_redis():
        return mock_redis_instance

    monkeypatch.setattr("app.api.deps.get_redis", mock_get_redis)
    monkeypatch.setattr("app.api.auth.get_redis", mock_get_redis)

    app.dependency_overrides[get_db] = _get_db_override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(autouse=True)
async def _flush_redis():
    from app.core.redis_client import get_redis

    r = get_redis()
    yield
    try:
        await r.flushdb()
    except Exception:
        # Redis might not be available in test environment
        pass
