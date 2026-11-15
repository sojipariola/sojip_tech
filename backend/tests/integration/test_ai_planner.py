"""
Integration tests for the AI task planner.

As of this change, POST .../plan/ai-propose no longer blocks on the
AI call — it enqueues a Celery task and returns a job id immediately;
the result is fetched by polling GET /ai/jobs/{job_id}.

No "canvas missing" 409 test here (unlike the analogous tests for the
other two AI flows): project creation always auto-seeds an empty Lean
Canvas artifact (data={"problem": "", ...} — a non-empty dict), so
the endpoint's `if artifact is None or not artifact.data` check can
never actually trigger through the real API. That's a pre-existing
behavior, not something this change touches.
"""
import pytest

pytestmark = pytest.mark.integration

TASKS_RESPONSE = {
    "tasks": [
        {"name": "Set up the project repo", "estimate_days": 1, "must_have": True},
        {"name": "Build the sign-up form", "estimate_days": 3, "must_have": True},
        {"name": "Write the landing page copy", "estimate_days": 2, "must_have": False},
    ],
    "reasoning": "Starting with infrastructure, then the core signup flow.",
}


async def _create_project(auth_client, name: str = "Planner Test Project") -> dict:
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


async def test_propose_tasks_returns_job_id_immediately(auth_client, mock_ai):
    mock_ai.chat_json.return_value = TASKS_RESPONSE
    project = await _create_project(auth_client)
    await _fill_canvas(auth_client, project["id"])

    resp = await auth_client.post(f"/api/v1/projects/{project['id']}/plan/ai-propose")
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["status"] == "pending"
    assert body["job_id"]


async def test_propose_tasks_job_completes_with_parsed_tasks(auth_client, mock_ai):
    mock_ai.chat_json.return_value = TASKS_RESPONSE
    project = await _create_project(auth_client)
    await _fill_canvas(auth_client, project["id"])

    submit = await auth_client.post(f"/api/v1/projects/{project['id']}/plan/ai-propose")
    assert submit.status_code == 202, submit.text
    job_id = submit.json()["job_id"]

    poll = await auth_client.get(f"/api/v1/ai/jobs/{job_id}")
    assert poll.status_code == 200, poll.text
    poll_body = poll.json()
    assert poll_body["status"] == "done", poll_body
    result = poll_body["result"]
    assert len(result["tasks"]) == 3
    assert result["tasks"][0]["name"] == "Set up the project repo"
    assert result["tasks"][0]["must_have"] is True
    assert result["reasoning"] == TASKS_RESPONSE["reasoning"]
    # Never persisted — this project's task graph is still whatever it
    # started as, the client decides what to accept separately.


async def test_propose_tasks_job_fails_when_ai_returns_no_usable_tasks(
    auth_client, mock_ai
):
    """
    An AI response with no usable tasks (e.g. all names too short) is a
    genuine failure that can only be discovered after calling the AI —
    it surfaces as a job error, not a synchronous 500.
    """
    mock_ai.chat_json.return_value = {"tasks": [{"name": "x"}], "reasoning": ""}
    project = await _create_project(auth_client)
    await _fill_canvas(auth_client, project["id"])

    submit = await auth_client.post(f"/api/v1/projects/{project['id']}/plan/ai-propose")
    job_id = submit.json()["job_id"]

    poll = await auth_client.get(f"/api/v1/ai/jobs/{job_id}")
    assert poll.status_code == 200, poll.text
    assert poll.json()["status"] == "error"
