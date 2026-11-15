"""
Celery application for background AI work.

The AI mentor can take anywhere from a few seconds to ~2 minutes to
respond (see AI_TIMEOUT_SECONDS in config.py), depending on model size
and hardware. Running that inline inside a FastAPI request ties up a
server worker for the whole wait and leaves the student staring at a
frozen tab.

Instead: an endpoint enqueues a job here and returns immediately with
a job id (see app.api.v1.endpoints.ai_jobs); a separate `worker`
process (the `worker` service in docker-compose) picks it up, runs the
AI call — and whatever DB write goes with it — and stores the result.
The frontend polls GET /ai/jobs/{job_id} until it's done.

Broker and result backend are both the Redis instance already used
elsewhere in this app (see app.services.rate_limiter) — no new
infrastructure to run, just a new process consuming from it.
"""
from celery import Celery

from app.config import settings

celery_app = Celery(
    "sojip",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.ai_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    # A job result only needs to survive long enough for the student's
    # poll loop (or a page refresh soon after) to pick it up.
    result_expires=3600,
    # Ollama itself only serves one request at a time either way
    # (AI_MAX_CONCURRENT, enforced inside AIService) — a worker
    # prefetching several tasks at once just means the 2nd/3rd sit
    # blocked on that semaphore instead of visibly queued in Celery.
    # Prefetch one at a time so Celery's own view of "pending" stays
    # honest.
    worker_prefetch_multiplier=1,
    # Tests set ENVIRONMENT=test (see tests/conftest.py) before this
    # module is ever imported. In that mode ONLY, .delay()/.apply_async()
    # run the task synchronously, in-process, instead of publishing to
    # Redis — there's no worker container consuming the queue during
    # pytest, so without this every job would sit "pending" forever.
    # Never set this outside tests: it's exactly the blocking-request
    # behavior this whole background-job system exists to avoid.
    task_always_eager=(settings.environment == "test"),
    # False even in tests: a task that raises (e.g. "AI returned no
    # usable tasks" — a real, expected failure mode, not a bug) should
    # be captured as a normal Celery FAILURE result, exactly like
    # production, so a test can submit → poll → see {"status": "error"}
    # the same way the real polling endpoint would show it. True would
    # instead make the exception propagate synchronously out of
    # .delay() itself, crashing the enqueueing request — a test-only
    # quirk that doesn't happen in production and breaks this pattern.
    task_eager_propagates=False,
    # Eager tasks skip the result backend by default; force-store them
    # so a test's separate AsyncResult(job_id) poll (mirroring exactly
    # what the real polling endpoint does) still finds the result,
    # instead of silently seeing "PENDING" forever.
    task_store_eager_result=(settings.environment == "test"),
)
