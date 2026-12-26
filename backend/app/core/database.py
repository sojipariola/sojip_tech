from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=settings.environment == "development",
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Base database session. Does NOT include tenant context.

    Use only for:
    - Auth endpoints (looking up user before tenant is known)
    - Admin operations that intentionally cross tenants

    For all tenant-scoped operations, use `get_tenant_db`.

    Same transaction contract as `get_tenant_db`: commits when the request
    succeeds, rolls back if it raises. (It used to do neither — it just
    closed the session, which silently discarded every write. Registration
    and password reset returned success and saved nothing.)
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def get_task_session_factory():
    """
    Returns the session factory a Celery task should call to open its
    own DB session (see app/workers/ai_tasks.py).

    A task runs in a separate process from the API request that
    enqueued it, so it always needs its OWN session — it can't reuse
    the request's. In production that's just `AsyncSessionLocal`
    directly.

    tests/conftest.py monkeypatches this function (inside the same
    `client` fixture that overrides `get_db`/`get_tenant_db`) to return
    the test's own shared, rolled-back session instead — otherwise, in
    Celery's eager test mode, a task's independent session can never
    see a row the test created moments earlier in its own
    not-yet-committed transaction.

    It is NOT the API's pooled `AsyncSessionLocal`: each Celery task runs
    in its own `asyncio.run()` loop, and asyncpg connections belong to the
    loop that opened them. A pooled connection kept from one task and handed
    to the next fails with "attached to a different loop" (the first AI
    check after a worker restart worked; the next one crashed). So tasks get
    an engine with no pool: every session opens a fresh connection on the
    current loop and closes it when the session ends.
    """
    global _task_session_factory
    if _task_session_factory is None:
        task_engine = create_async_engine(settings.database_url, poolclass=NullPool)
        _task_session_factory = async_sessionmaker(
            task_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _task_session_factory


_task_session_factory: async_sessionmaker[AsyncSession] | None = None
