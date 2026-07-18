from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    pass


engine = create_async_engine(settings.database_url, pool_size=20, max_overflow=0)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
