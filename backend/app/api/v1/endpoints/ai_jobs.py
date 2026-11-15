"""
Generic status/result polling for background AI jobs.

Any endpoint that enqueues a Celery AI task (see app.workers.ai_tasks)
returns a job id from the same id-space Celery generates; poll it here
rather than adding a bespoke status route per task type.
"""
from celery.result import AsyncResult
from fastapi import APIRouter, Depends

from app.api.v1.dependencies import get_tenant_context
from app.core.tenant_context import TenantContext
from app.workers.celery_app import celery_app

router = APIRouter()


@router.get("/{job_id}")
async def get_job_status(
    job_id: str,
    # Requires a valid session, same as every other endpoint, but does
    # NOT check that this job "belongs" to this tenant/user: a job id
    # is an unguessable Celery-generated UUID, this API never exposes a
    # way to list job ids, and the id itself carries no data — only
    # the result does, and that's only ever handed to whoever already
    # holds the id. Knowing one already implies you were the one who
    # created it.
    ctx: TenantContext = Depends(get_tenant_context),
):
    """
    Poll a background AI job.

    Returns one of:
      {"status": "pending"}
      {"status": "done", "result": {...}}
      {"status": "error", "detail": "..."}
    """
    result = AsyncResult(job_id, app=celery_app)

    if result.state == "SUCCESS":
        return {"status": "done", "result": result.result}

    if result.state == "FAILURE":
        # The worker already logs the real traceback; don't relay
        # internal exception details to the client.
        return {
            "status": "error",
            "detail": "The AI mentor couldn't complete this request. Please try again.",
        }

    # PENDING, STARTED, RETRY, or any state we don't specifically
    # recognise yet — treat as still pending rather than erroring the
    # poll loop over an unfamiliar Celery state.
    return {"status": "pending"}
