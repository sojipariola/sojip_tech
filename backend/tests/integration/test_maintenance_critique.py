"""
Integration tests for the Maintenance-phase retrospective critique.

As of this change, POST .../maintenance/critique no longer blocks on
the AI call — it enqueues a Celery task and returns a job id
immediately; the result (written back onto the retrospective
artifact) is fetched by polling GET /ai/jobs/{job_id}.

conftest.py sets ENVIRONMENT=test, which makes Celery run tasks eagerly
(see app/workers/celery_app.py) — .delay() executes synchronously,
in-process, so these tests don't need a running worker container.
"""
import pytest

pytestmark = pytest.mark.integration

# Comfortably over MIN_WORDS (100) once all three fields are combined.
LONG_ENOUGH_CONTENT = {
    "surprise": (
        "I was surprised by how much time we spent on the deployment "
        "pipeline compared to the actual feature work, and how many "
        "small configuration details turned out to matter more than "
        "the core logic we were so worried about getting right."
    ),
    "differently": (
        "I would start integration testing much earlier in the project "
        "instead of treating it as a final step, because most of our "
        "bugs came from how pieces connected rather than from any "
        "single component behaving incorrectly on its own."
    ),
    "lesson": (
        "The biggest lesson is that a working deployment pipeline is "
        "not optional infrastructure to add later — it is part of the "
        "product from day one, and skipping it early just moves the "
        "cost to a much less convenient point later in the project."
    ),
}


async def _create_project(auth_client, name: str = "Retro Test Project") -> dict:
    resp = await auth_client.post(
        "/api/v1/projects",
        json={"name": name, "description": "Test project"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _fill_retrospective(auth_client, project_id: str):
    resp = await auth_client.patch(
        f"/api/v1/projects/{project_id}/maintenance",
        json=LONG_ENOUGH_CONTENT,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_critique_retrospective_returns_job_id_immediately(auth_client):
    project = await _create_project(auth_client)
    await _fill_retrospective(auth_client, project["id"])

    resp = await auth_client.post(
        f"/api/v1/projects/{project['id']}/maintenance/critique"
    )
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["status"] == "pending"
    assert body["job_id"]


async def test_critique_retrospective_job_completes_and_persists(auth_client):
    """
    Polling the job id eventually reports "done" with a
    CritiqueResponse-shaped result, AND the critique is actually
    written back onto the retrospective artifact (visible via GET).
    """
    project = await _create_project(auth_client)
    await _fill_retrospective(auth_client, project["id"])

    submit = await auth_client.post(
        f"/api/v1/projects/{project['id']}/maintenance/critique"
    )
    assert submit.status_code == 202, submit.text
    job_id = submit.json()["job_id"]

    poll = await auth_client.get(f"/api/v1/ai/jobs/{job_id}")
    assert poll.status_code == 200, poll.text
    poll_body = poll.json()
    assert poll_body["status"] == "done", poll_body
    result = poll_body["result"]
    assert result["passed"] is True  # conftest.py's mock_ai default
    assert result["reasoning"] == "Test default: approved."

    fetched = await auth_client.get(f"/api/v1/projects/{project['id']}/maintenance")
    assert fetched.status_code == 200, fetched.text
    saved = fetched.json()
    assert saved["data"]["ai_passed"] is True
    assert saved["data"]["submitted_at"] is not None


async def test_critique_retrospective_rejects_too_short_before_any_job(auth_client):
    """Below MIN_WORDS still 409s synchronously — no job is enqueued."""
    project = await _create_project(auth_client)
    resp = await auth_client.patch(
        f"/api/v1/projects/{project['id']}/maintenance",
        json={"surprise": "Too short.", "differently": "Also short.", "lesson": "Short."},
    )
    assert resp.status_code == 200, resp.text

    critique = await auth_client.post(
        f"/api/v1/projects/{project['id']}/maintenance/critique"
    )
    assert critique.status_code == 409
    assert "job_id" not in critique.json()
