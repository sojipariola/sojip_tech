"""
Test fixtures.

Design:
  - One session-scoped event loop.
  - Migrations run once per session against the test database.
  - Each test runs inside a transaction that is rolled back at teardown.
  - The AI service is patched so no Ollama/vLLM calls happen.
  - `auth_client` provides an authenticated httpx AsyncClient.
"""
import asyncio
import os

# ─── Never touch a real database ─────────────────────────
# The tests roll back almost everything, but not everything (the plan seeding
# below commits, migrations run, avatar files are written), and a suite that
# can be pointed at your dev or production data will eventually be. So it is
# NOT possible to: the suite always runs against a database whose name ends in
# "_test", and creates it if it doesn't exist.
#
#   * TEST_DATABASE_URL set  -> used, but must end in "_test" or we refuse.
#   * otherwise              -> DATABASE_URL with "_test" appended to the
#                               database name (sojip_db -> sojip_db_test), unless
#                               it already ends in "_test" (CI: sojip_test).
#
# Redis likewise: TEST_REDIS_URL, else database 15, never the dev app's database
# 0 (the tests clear and create sign-in throttling counters).
import re  # noqa: E402
import subprocess
from collections.abc import AsyncGenerator
from pathlib import Path
from unittest.mock import AsyncMock, patch
from urllib.parse import urlparse, urlunparse  # noqa: E402

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

_DEFAULT_DB = "postgresql+asyncpg://sojip_user:sojip_pass@postgres:5432/sojip_test"


def _isolate_test_infrastructure() -> tuple[str, str]:
    explicit = os.environ.get("TEST_DATABASE_URL")
    url = make_url(explicit or os.environ.get("DATABASE_URL", _DEFAULT_DB))
    name = url.database or ""
    if explicit:
        if not name.endswith("_test"):
            raise RuntimeError(
                f"TEST_DATABASE_URL must point at a database whose name ends in '_test' "
                f"(got '{name}'). The tests refuse to run against anything else."
            )
    elif not name.endswith("_test"):
        name = f"{name}_test"
        url = url.set(database=name)
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise RuntimeError(f"Unsafe test database name: {name!r}")

    # Create the database if it isn't there yet (needs CREATEDB; the compose
    # Postgres user is a superuser). A private loop: this runs at import time,
    # before pytest-asyncio owns one.
    import asyncpg

    async def _ensure() -> None:
        admin = url.set(drivername="postgresql", database="postgres")
        conn = await asyncpg.connect(admin.render_as_string(hide_password=False))
        try:
            if not await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name):
                await conn.execute(f'CREATE DATABASE "{name}"')
        finally:
            await conn.close()

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_ensure())
    finally:
        loop.close()

    redis_url = os.environ.get("TEST_REDIS_URL")
    if not redis_url:
        base = urlparse(os.environ.get("REDIS_URL", "redis://redis:6379/0"))
        redis_url = urlunparse(base._replace(path="/15"))
    return url.render_as_string(hide_password=False), redis_url


_TEST_DATABASE_URL, _TEST_REDIS_URL = _isolate_test_infrastructure()
os.environ["DATABASE_URL"] = _TEST_DATABASE_URL     # override, not setdefault: the dev
os.environ["REDIS_URL"] = _TEST_REDIS_URL           # container sets these to REAL services
os.environ["ENVIRONMENT"] = "test"


def pytest_report_header(config):
    return (
        f"test database: {make_url(_TEST_DATABASE_URL).database} | "
        f"test redis: {urlparse(_TEST_REDIS_URL).path}  (isolated from your dev data)"
    )


from app.core.database import AsyncSessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

# Resolve the backend root (parent of tests/) so subprocess calls
# work both in the local container (/app) and in CI (~/work/.../backend).
BACKEND_ROOT = Path(__file__).resolve().parent.parent

# ─── Test-only engine with NullPool ──────────────────────
# A pooled asyncpg connection cannot be cleanly closed across event
# loops, and pytest-asyncio creates a fresh loop per test. NullPool
# opens a new connection per checkout and closes it immediately,
# which removes the cross-loop state entirely.
from sqlalchemy.pool import NullPool  # noqa: E402

import app.core.database as _db_module  # noqa: E402

_test_engine = create_async_engine(
    os.environ["DATABASE_URL"],
    poolclass=NullPool,
    echo=False,
)
_db_module.engine = _test_engine
engine = _test_engine  # noqa: F811  (deliberate: rebind the name conftest imports too)


# ─── Alembic migrations ──────────────────────────────────
@pytest.fixture(scope="session", autouse=True)
def _apply_migrations():
    """
    Run `alembic upgrade head` against the test DB once per session.

    We shell out rather than importing alembic's internals — the CLI is
    the documented interface and handles env.py properly.
    """
    result = subprocess.run(
        ["alembic", "upgrade", "head"],
        cwd=str(BACKEND_ROOT),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Alembic upgrade failed:\nSTDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )

    # Seed the three standard plans (idempotent — checks slug first).
    from app.models.plan import PLAN_FREE, PLAN_INSTITUTION, PLAN_PRO, Plan

    async def _seed_plans():
        async with AsyncSessionLocal() as s:
            for slug, name, cents, limits in [
                (PLAN_FREE, "Free", 0,
                 {"projects": 1, "ai_calls_per_day": 20, "deployments": 1,
                  "games": True, "teacher_notes": False, "peer_validations": 3}),
                (PLAN_PRO, "Pro", 1900,
                 {"projects": 10, "ai_calls_per_day": 200, "deployments": 5,
                  "games": True, "teacher_notes": True, "peer_validations": 3}),
                (PLAN_INSTITUTION, "Institution", 9900,
                 {"projects": None, "ai_calls_per_day": 2000, "deployments": None,
                  "games": True, "teacher_notes": True, "peer_validations": 3}),
            ]:
                existing = (await s.execute(
                    select(Plan).where(Plan.slug == slug)
                )).scalar_one_or_none()
                if existing is None:
                    # plan_group is NOT NULL since graded pricing; these
                    # single-interval test plans are each their own group.
                    s.add(Plan(slug=slug, plan_group=slug, name=name,
                               price_cents=cents, limits=limits, is_active=True))
            await s.commit()

    asyncio.get_event_loop().run_until_complete(_seed_plans())
    yield


# ─── Per-test transaction rollback ───────────────────────
@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Yield a session bound to a transaction that will be rolled back.

    Every test starts from a clean DB (whatever the migrations left
    behind, usually nothing) and leaves no trace.
    """
    async with engine.connect() as connection:
        trans = await connection.begin()
        Session = async_sessionmaker(
            bind=connection, expire_on_commit=False, class_=AsyncSession
        )
        session = Session()
        try:
            yield session
        finally:
            await session.close()
            await trans.rollback()


# ─── Override get_db / get_tenant_db ─────────────────────
class _SharedTestSession:
    """
    Stands in for a Celery task's own DB session during tests (see
    app.core.database.get_task_session_factory).

    In production a task always gets a genuinely separate connection
    and really commits. In tests, Celery's eager mode runs the task
    synchronously inside the same request that enqueued it — reusing
    the SAME rolled-back `db_session` lets the task see whatever that
    request already flushed (e.g. the artifact `_fill_canvas` just
    wrote), which a real second connection never could.

    Two adjustments for sharing it this way:
      * commit() becomes flush(): an actual commit would end the
        shared transaction early, breaking the outer test's
        rollback-based cleanup for anything that runs after.
      * Exiting the `async with` block does NOT close the real
        session — the `db_session` fixture closes it at teardown.
    Everything else (add, refresh, execute, ...) passes straight
    through to the real session.
    """

    def __init__(self, session: AsyncSession):
        self._session = session

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def commit(self):
        await self._session.flush()

    def __getattr__(self, name):
        return getattr(self._session, name)


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    An httpx AsyncClient pointed at the FastAPI app.

    Overrides the app's `get_db` to use our rolled-back session so
    changes made during a test vanish at teardown. Also points any
    Celery task's own session (see get_task_session_factory) at that
    same session, for the same reason.
    """
    from app.api.v1.dependencies.tenant import get_tenant_db
    from app.core.database import get_db

    async def _override_get_db():
        yield db_session

    async def _override_get_tenant_db():
        # For the unit/integration tests we skip the SET LOCAL tenant
        # context; the tenant filter in repository code still applies.
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_tenant_db] = _override_get_tenant_db

    with patch(
        "app.core.database.get_task_session_factory",
        return_value=lambda: _SharedTestSession(db_session),
    ):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    app.dependency_overrides.clear()


# ─── Mock AI service ─────────────────────────────────────
@pytest.fixture(autouse=True)
def mock_ai():
    """
    Patch `get_ai_service()` so no real AI calls happen in tests.

    Any test that wants a specific AI response can override this by
    using `with patch.object(ai, 'chat_json', ...)` inside the test.
    """
    mock_service = AsyncMock()

    # Default responses that satisfy every gate.
    mock_service.chat = AsyncMock(return_value="Looks good.")
    mock_service.chat_json = AsyncMock(return_value={
        "passed": True,
        "reasoning": "Test default: approved.",
        "question": None,
    })
    mock_service.critique_field = AsyncMock(return_value={
        "severity": "info",
        "body": "Test default critique.",
    })
    mock_service.model = "test-model"

    with patch("app.services.ai_service.get_ai_service", return_value=mock_service):
        # Also patch where the module-level singleton lives, in case any
        # endpoint imported it directly.
        with patch("app.services.ai_service._ai_service", mock_service):
            yield mock_service


# ─── Seeded test data ────────────────────────────────────
@pytest_asyncio.fixture
async def alpha_tenant(db_session: AsyncSession):
    """Insert Alpha tenant + 4 users. Returns a small object."""
    from app.core.security import hash_password
    from app.models.tenant import Tenant
    from app.models.user import User

    tenant = Tenant(name="Alpha Test", slug="alpha-test", tier="institution")
    db_session.add(tenant)
    await db_session.flush()

    pw = hash_password("password123")
    alice = User(
        tenant_id=tenant.id,
        email="alice@test.edu",
        full_name="Alice Tester",
        hashed_password=pw,
        role="teacher",
        skill_tier="professional",
    )
    bob = User(
        tenant_id=tenant.id,
        email="bob@test.edu",
        full_name="Bob Tester",
        hashed_password=pw,
        role="student",
        skill_tier="intermediate",
    )
    carol = User(
        tenant_id=tenant.id,
        email="carol@test.edu",
        full_name="Carol Tester",
        hashed_password=pw,
        role="student",
        skill_tier="intermediate",
    )
    dan = User(
        tenant_id=tenant.id,
        email="dan@test.edu",
        full_name="Dan Tester",
        hashed_password=pw,
        role="student",
        skill_tier="intermediate",
    )
    db_session.add_all([alice, bob, carol, dan])
    await db_session.flush()

    # Free subscription so the tenant isn't stuck without a plan.
    from app.models.plan import PLAN_FREE, Plan, Subscription

    plan = (await db_session.execute(
        select(Plan).where(Plan.slug == PLAN_FREE)
    )).scalar_one_or_none()
    if plan is None:
        plan = Plan(
            slug=PLAN_FREE,
            name="Free",
            price_cents=0,
            limits={"projects": 100, "games": True, "teacher_notes": True},
            is_active=True,
        )
        db_session.add(plan)
        await db_session.flush()

    db_session.add(Subscription(
        tenant_id=tenant.id, plan_id=plan.id, status="active",
    ))
    await db_session.flush()

    return {"tenant": tenant, "alice": alice, "bob": bob, "carol": carol, "dan": dan}


@pytest_asyncio.fixture
async def auth_client(client: AsyncClient, alpha_tenant):
    """An httpx client already authenticated as Alice (teacher)."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "tenant_slug": "alpha-test",
            "email": "alice@test.edu",
            "password": "password123",
        },
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    yield client


@pytest_asyncio.fixture
async def student_client(client: AsyncClient, alpha_tenant):
    """An httpx client already authenticated as Bob (student)."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "tenant_slug": "alpha-test",
            "email": "bob@test.edu",
            "password": "password123",
        },
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    yield client
