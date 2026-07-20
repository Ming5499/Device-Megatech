import asyncio

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.core.config import settings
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
async def client(db_session):
    async def _get_db_override():
        yield db_session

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
    await r.flushdb()


@pytest_asyncio.fixture
async def real_commit_session():
    # Unlike db_session (savepoint + rollback, same-connection-only visibility), this session
    # commits for real against fuwa_db_test -- required so the separate `rq worker` OS process
    # this task's test spawns can see the rows. Because nothing here is rolled back, the test
    # using this fixture is responsible for deleting exactly the rows it created.
    async with TestSessionLocal() as session:
        yield session
        await session.close()


@pytest_asyncio.fixture
async def real_commit_client(real_commit_session):
    async def _get_db_override():
        yield real_commit_session

    app.dependency_overrides[get_db] = _get_db_override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
