"""Celery tasks each run in their own asyncio.run() loop (app/workers/ai_tasks.py
_run_async). Their database sessions must work in every one of those loops, not
just the first: a pooled asyncpg connection carried over from an earlier loop
fails with "attached to a different loop" (the live AI mentor gate check did)."""

import asyncio

from sqlalchemy import text

from app.core.database import get_task_session_factory


def test_task_sessions_work_across_separate_event_loops():
    factory = get_task_session_factory()

    async def one_task() -> int:
        async with factory() as db:
            return (await db.execute(text("SELECT 1"))).scalar_one()

    # Three tasks in a row, each in a fresh loop, exactly like the worker.
    assert [asyncio.run(one_task()) for _ in range(3)] == [1, 1, 1]
