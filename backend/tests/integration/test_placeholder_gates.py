"""
Integration tests for the scaffold/development/maintenance gates.

These three are hard-blocked "coming soon" placeholders — `passed` is
always False regardless of the AI. The one-sentence AI tip is purely
decorative, so the endpoint returns its (already-final) result
immediately and defers the tip to a background job rather than
waiting for it — poll GET /ai/jobs/{ai_feedback_job_id} for the tip.
"""
import pytest

pytestmark = pytest.mark.integration

GATES = ["scaffold", "development", "maintenance"]


async def _create_project(auth_client, name: str = "Placeholder Gate Project") -> dict:
    resp = await auth_client.post(
        "/api/v1/projects",
        json={"name": name, "description": "Test project"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.parametrize("gate", GATES)
async def test_placeholder_gate_returns_result_immediately_with_a_job_id(
    auth_client, gate
):
    project = await _create_project(auth_client)

    resp = await auth_client.post(
        f"/api/v1/projects/{project['id']}/gates/{gate}/validate"
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["gate"] == gate
    assert body["passed"] is False
    assert body["ai_feedback"] is None  # not waited for
    assert body["ai_feedback_job_id"]  # but a job was started


@pytest.mark.parametrize("gate", GATES)
async def test_placeholder_gate_tip_job_completes(auth_client, mock_ai, gate):
    mock_ai.chat.return_value = "Keep your commits small and focused."
    project = await _create_project(auth_client)

    resp = await auth_client.post(
        f"/api/v1/projects/{project['id']}/gates/{gate}/validate"
    )
    job_id = resp.json()["ai_feedback_job_id"]

    poll = await auth_client.get(f"/api/v1/ai/jobs/{job_id}")
    assert poll.status_code == 200, poll.text
    poll_body = poll.json()
    assert poll_body["status"] == "done", poll_body
    assert poll_body["result"]["tip"] == "Keep your commits small and focused."


@pytest.mark.parametrize("gate", GATES)
async def test_placeholder_gate_tip_job_survives_ai_unavailable(
    auth_client, mock_ai, gate
):
    """
    If the AI is unavailable, the tip job still completes successfully
    with tip=None — this was never an error state in the original
    synchronous behavior (a bare try/except that silently dropped the
    tip), and polling preserves that exactly rather than surfacing a
    new error the frontend would have to handle.
    """
    from app.services.ai_service import AIServiceError

    mock_ai.chat.side_effect = AIServiceError("model busy")
    project = await _create_project(auth_client)

    resp = await auth_client.post(
        f"/api/v1/projects/{project['id']}/gates/{gate}/validate"
    )
    job_id = resp.json()["ai_feedback_job_id"]

    poll = await auth_client.get(f"/api/v1/ai/jobs/{job_id}")
    assert poll.status_code == 200, poll.text
    poll_body = poll.json()
    assert poll_body["status"] == "done", poll_body
    assert poll_body["result"]["tip"] is None
