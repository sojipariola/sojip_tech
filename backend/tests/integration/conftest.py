"""Fixtures shared by the integration tests in this directory."""
from types import SimpleNamespace

import pytest
import pytest_asyncio

from tests.integration._helpers import _tenant, _user


@pytest_asyncio.fixture
async def world(db_session):
    hq = await _tenant(db_session, "hq")
    a = await _tenant(db_session, "school-a", mode="invite_only")
    b = await _tenant(db_session, "school-b", mode="open")
    return SimpleNamespace(
        db=db_session, hq=hq, a=a, b=b,
        pa=await _user(db_session, hq, "pa@hq.edu", "admin", platform=True),
        hq_admin2=await _user(db_session, hq, "admin2@hq.edu", "admin"),
        a_admin=await _user(db_session, a, "admin@a.edu", "admin"),
        a_teacher=await _user(db_session, a, "teacher@a.edu", "teacher"),
        a_student=await _user(db_session, a, "student@a.edu", "student"),
        b_admin=await _user(db_session, b, "admin@b.edu", "admin"),
        b_student=await _user(db_session, b, "student@b.edu", "student"),
    )


@pytest_asyncio.fixture(autouse=True)
async def _isolated_rate_limits():
    """Throttle counters live in Redis and would otherwise leak between tests
    (every test signs in from the same address). Clear them before and after;
    if Redis isn't running the limiter fails open and there is nothing to clear."""
    await _clear_rate_limit_keys()
    yield
    await _clear_rate_limit_keys()


async def _clear_rate_limit_keys() -> None:
    from redis.asyncio import Redis
    from redis.exceptions import RedisError

    from app.config import settings

    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        try:
            keys = [k async for k in client.scan_iter("rl:*")]
            if keys:
                await client.delete(*keys)
        finally:
            await client.aclose()
    except (RedisError, OSError):
        pass


@pytest_asyncio.fixture
async def smtp():
    """Factory for in-process fake SMTP servers; all are stopped afterwards."""
    from tests.integration._fake_smtp import FakeSMTP

    started = []

    async def make(**kwargs):
        server = FakeSMTP(**kwargs)
        await server.start()
        started.append(server)
        return server

    yield make
    for server in started:
        await server.stop()


@pytest_asyncio.fixture
async def redis_up():
    """Skip the test cleanly where there is no Redis (throttling can't be observed)."""
    from redis.asyncio import Redis
    from redis.exceptions import RedisError

    from app.config import settings

    try:
        r = Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        await r.ping()
        await r.aclose()
    except (RedisError, OSError):
        pytest.skip("Redis is not reachable")
