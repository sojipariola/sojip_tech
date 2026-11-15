"""
Integration tests for the AI field-critique flow.

As of this change, POST .../critique no longer blocks on the AI call —
it enqueues a Celery task and returns a job id immediately; the result
(a persisted Remark) is fetched by polling GET /ai/jobs/{job_id}.

conftest.py sets ENVIRONMENT=test, which makes the Celery app run
tasks eagerly (see app/workers/celery_app.py) — .delay() executes the
task synchronously, in-process, so these tests don't need a running
worker container and don't need to sleep/retry a poll loop.
"""
import pytest

pytestmark = pytest.mark.integration


async def _create_project(auth_client, name: str = "Critique Test Project") -> dict:
    resp = await auth_client.post(
        "/api/v1/projects",
        json={"name": name, "description": "Test project"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _fill_canvas(auth_client, project_id: str):
    resp = await auth_client.patch(
        f"/api/v1/projects/{project_id}/artifacts/lean_canvas",
        json={"data": {"problem": "A test problem statement."}},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_critique_field_returns_job_id_immediately(auth_client):
    """The endpoint returns 202 + a job id — it never awaits the AI call."""
    project = await _create_project(auth_client)
    await _fill_canvas(auth_client, project["id"])

    resp = await auth_client.post(
        f"/api/v1/projects/{project['id']}/artifacts/lean_canvas/critique",
        json={"field_path": "problem"},
    )
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["status"] == "pending"
    assert body["job_id"]


async def test_critique_job_completes_and_persists_a_remark(auth_client):
    """
    Polling the job id eventually reports "done" with a RemarkRead-shaped
    result, AND that Remark is actually persisted (visible via the
    ordinary list-remarks endpoint) — the task's DB write really
    happened, not just the AI call.
    """
    project = await _create_project(auth_client)
    await _fill_canvas(auth_client, project["id"])

    submit = await auth_client.post(
        f"/api/v1/projects/{project['id']}/artifacts/lean_canvas/critique",
        json={"field_path": "problem"},
    )
    assert submit.status_code == 202, submit.text
    job_id = submit.json()["job_id"]

    poll = await auth_client.get(f"/api/v1/ai/jobs/{job_id}")
    assert poll.status_code == 200, poll.text
    poll_body = poll.json()
    assert poll_body["status"] == "done", poll_body
    result = poll_body["result"]
    assert result["field_path"] == "problem"
    assert result["author_role"] == "ai"
    assert result["kind"] == "critique"
    # conftest.py's mock_ai fixture default
    assert "Test default critique." in result["body"]

    remarks = await auth_client.get(f"/api/v1/projects/{project['id']}/remarks")
    assert remarks.status_code == 200, remarks.text
    assert any(r["id"] == result["id"] for r in remarks.json())


async def test_critique_unknown_field_is_rejected_before_any_job_is_created(
    auth_client,
):
    """An unknown field_path still 400s synchronously — no job is enqueued."""
    project = await _create_project(auth_client)
    await _fill_canvas(auth_client, project["id"])

    resp = await auth_client.post(
        f"/api/v1/projects/{project['id']}/artifacts/lean_canvas/critique",
        json={"field_path": "not_a_real_field"},
    )
    assert resp.status_code == 400
    assert "job_id" not in resp.json()


async def test_polling_an_unknown_job_id_reports_pending_not_an_error(auth_client):
    """
    A job id Celery has never heard of reads as PENDING, not FAILURE —
    the poll endpoint treats that the same as "still working" rather
    than surfacing it as an error to the student.
    """
    resp = await auth_client.get("/api/v1/ai/jobs/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "pending"
