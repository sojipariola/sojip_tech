"""
Integration tests for the AI Blueprint (system diagram) critique.

As of this change, POST .../blueprint/critique no longer blocks on the
AI call — it enqueues a Celery task and returns a job id immediately;
the result is fetched by polling GET /ai/jobs/{job_id}.
"""
import pytest

pytestmark = pytest.mark.integration

DIAGRAM_WITH_NODES = {
    "nodes": [
        {"id": "n-frontend", "label": "Web App", "kind": "frontend", "tech_stack": ["Next.js"]},
        {"id": "n-backend", "label": "API", "kind": "backend", "tech_stack": ["FastAPI"]},
    ],
    "edges": [
        {"id": "e-1", "source": "n-frontend", "target": "n-backend", "kind": "data_flow"},
    ],
}


async def _create_project(auth_client, name: str = "Blueprint Test Project") -> dict:
    resp = await auth_client.post(
        "/api/v1/projects",
        json={"name": name, "description": "Test project"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _save_diagram(auth_client, project_id: str, diagram: dict):
    resp = await auth_client.patch(
        f"/api/v1/projects/{project_id}/blueprint", json=diagram
    )
    assert resp.status_code == 200, resp.text


async def test_critique_blueprint_returns_job_id_immediately(auth_client):
    project = await _create_project(auth_client)
    await _save_diagram(auth_client, project["id"], DIAGRAM_WITH_NODES)

    resp = await auth_client.post(
        f"/api/v1/projects/{project['id']}/blueprint/critique"
    )
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["status"] == "pending"
    assert body["job_id"]


async def test_critique_blueprint_job_completes(auth_client, mock_ai):
    mock_ai.chat.return_value = (
        "The biggest concern is that the API has no visible auth layer. "
        "Can you explain how a request is authenticated end to end?"
    )
    project = await _create_project(auth_client)
    await _save_diagram(auth_client, project["id"], DIAGRAM_WITH_NODES)

    submit = await auth_client.post(
        f"/api/v1/projects/{project['id']}/blueprint/critique"
    )
    assert submit.status_code == 202, submit.text
    job_id = submit.json()["job_id"]

    poll = await auth_client.get(f"/api/v1/ai/jobs/{job_id}")
    assert poll.status_code == 200, poll.text
    poll_body = poll.json()
    assert poll_body["status"] == "done", poll_body
    result = poll_body["result"]
    assert "auth layer" in result["critique"]
    assert result["model"] == "test-model"


async def test_critique_blueprint_without_nodes_is_rejected_before_any_job(
    auth_client,
):
    """An empty diagram (the default for a fresh project) still 409s
    synchronously — no job is enqueued."""
    project = await _create_project(auth_client)

    resp = await auth_client.post(
        f"/api/v1/projects/{project['id']}/blueprint/critique"
    )
    assert resp.status_code == 409
    assert "job_id" not in resp.json()
