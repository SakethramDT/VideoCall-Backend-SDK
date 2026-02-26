from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.settings import settings

DATABASE_URL = settings.database_url


engine = create_async_engine(
    DATABASE_URL,
    pool_size=10 if settings.environment == "production" else 5,
    max_overflow=20 if settings.environment == "production" else 10,
    echo=False,
)


AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Async database session dependency.
    """
    async with AsyncSessionLocal() as session:
        yield session
