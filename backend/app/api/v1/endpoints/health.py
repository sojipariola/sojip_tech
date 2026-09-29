"""
Health check.

Actually verifies the two things this service depends on — Postgres and
Redis — rather than returning a static "ok" regardless of whether either
is reachable. Returns 503 (not 200) when something's actually down, so
a load balancer or orchestrator's health probe reacts correctly instead
of routing traffic to a backend that can't serve it.
"""
import time

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text

from app.config import settings
from app.core.database import AsyncSessionLocal

router = APIRouter()


async def _check_database() -> dict:
    start = time.perf_counter()
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "response_time_ms": round((time.perf_counter() - start) * 1000, 1),
        }
    except Exception as e:
        return {"status": "error", "error": f"{type(e).__name__}: {str(e)[:200]}"}


async def _check_redis() -> dict:
    start = time.perf_counter()
    client = Redis.from_url(
        settings.redis_url, socket_connect_timeout=2, socket_timeout=2
    )
    try:
        await client.ping()
        return {
            "status": "ok",
            "response_time_ms": round((time.perf_counter() - start) * 1000, 1),
        }
    except Exception as e:
        return {"status": "error", "error": f"{type(e).__name__}: {str(e)[:200]}"}
    finally:
        await client.aclose()


@router.get("/health")
async def health_check():
    """Checks Postgres and Redis connectivity for real — returns 503,
    not 200, when either is actually unreachable. See the two checks
    below for exactly what "healthy" means here."""
    database, redis_check = await _check_database(), await _check_redis()
    checks = {"database": database, "redis": redis_check}
    healthy = all(c["status"] == "ok" for c in checks.values())

    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": "ok" if healthy else "degraded",
            "service": "sojip-backend",
            "environment": settings.environment,
            "checks": checks,
        },
    )
