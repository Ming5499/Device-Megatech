from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# RQ jobs run as plain synchronous callables in a separate worker process — no event loop,
# so they cannot use the async engine from app/db/base.py. This engine talks to the same
# Postgres database via the sync psycopg2 driver instead of asyncpg.
sync_database_url = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")

sync_engine = create_engine(sync_database_url, pool_size=5, max_overflow=0)
SyncSessionLocal = sessionmaker(bind=sync_engine, expire_on_commit=False)
