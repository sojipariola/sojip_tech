"""
The advisory gate checks for Idea, Plan and Blueprint ("Ask AI Mentor").

Each runs its rule-based checks instantly. Only when the rules accept
the work does the AI get asked for a quality judgment, which can take
up to ~2 minutes — so that part runs in a worker:

  rules fail the work  -> 200 with the finished result, AI never called
  rules accept it      -> 202 + job id; poll GET /ai/jobs/{id} for the
                          same GateCheckResult shape

Nothing here changes a project's phase or any artifact.
"""
import pytest

from app.services.ai_service import AIServiceError

pytestmark = pytest.mark.integration

FULL_CANVAS = {
    "problem": "High school students in rural districts have no access to hands-on robotics experience.",
    "solution": "An after-school drone program using open-source kits under $150 per student.",
    "unique_value": "Curriculum is designed by students who built drones themselves, not textbook authors.",
    "unfair_advantage": "Partnership with the state community college gives us free weekend lab access.",
}

DIAGRAM = {
    "nodes": [
        {"id": "n-web", "label": "Web App", "kind": "frontend", "tech_stack": ["Next.js"]},
        {"id": "n-api", "label": "API", "kind": "backend", "tech_stack": ["FastAPI"]},
    ],
    "edges": [{"id": "e-1", "source": "n-web", "target": "n-api", "kind": "data_flow"}],
}


async def _project(auth_client, name="Gate Async Project") -> dict:
    resp = await auth_client.post("/api/v1/projects", json={"name": name, "description": "Test"})
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _finished(client, resp) -> dict:
    """Follow a 202 to its finished result."""
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["status"] == "pending" and body["job_id"]
    poll = await client.get(f"/api/v1/ai/jobs/{body['job_id']}")
    assert poll.status_code == 200, poll.text
    assert poll.json()["status"] == "done", poll.json()
    return poll.json()["result"]


# ─── Idea ───────────────────────────────────────────────────

async def test_idea_rules_failing_is_instant_and_never_asks_the_ai(auth_client, mock_ai):
    p = await _project(auth_client)  # fresh project: canvas is empty
    resp = await auth_client.post(f"/api/v1/projects/{p['id']}/gates/idea/validate")
    assert resp.status_code == 200, resp.text
    assert resp.json()["passed"] is False
    mock_ai.chat_json.assert_not_called()


async def test_idea_complete_canvas_hands_off_and_the_ai_really_runs(auth_client, mock_ai):
    p = await _project(auth_client)
    await auth_client.patch(
        f"/api/v1/projects/{p['id']}/artifacts/lean_canvas", json={"data": FULL_CANVAS}
    )
    resp = await auth_client.post(f"/api/v1/projects/{p['id']}/gates/idea/validate")
    result = await _finished(auth_client, resp)

    assert result["gate"] == "idea"
    assert result["ai_feedback"] == "Test default: approved."  # came from the AI call
    assert mock_ai.chat_json.await_count == 1  # asked exactly once, in the worker


async def test_idea_ai_objection_is_carried_into_the_result(auth_client, mock_ai):
    mock_ai.chat_json.return_value = {"passed": False, "question": "Which school, specifically?"}
    p = await _project(auth_client)
    await auth_client.patch(
        f"/api/v1/projects/{p['id']}/artifacts/lean_canvas", json={"data": FULL_CANVAS}
    )
    resp = await auth_client.post(f"/api/v1/projects/{p['id']}/gates/idea/validate")
    result = await _finished(auth_client, resp)

    assert result["passed"] is False
    assert result["ai_feedback"] == "Which school, specifically?"


async def test_idea_ai_outage_still_yields_a_normal_result_not_an_error(auth_client, mock_ai):
    mock_ai.chat_json.side_effect = AIServiceError("model busy")
    p = await _project(auth_client)
    await auth_client.patch(
        f"/api/v1/projects/{p['id']}/artifacts/lean_canvas", json={"data": FULL_CANVAS}
    )
    resp = await auth_client.post(f"/api/v1/projects/{p['id']}/gates/idea/validate")
    result = await _finished(auth_client, resp)  # asserts status == "done", not "error"

    assert "unavailable" in (result["ai_feedback"] or "").lower()


async def test_someone_elses_project_is_refused_before_any_job_is_queued(
    client, alpha_tenant
):
    """The hand-off must not become a way around project privacy."""
    async def login(email):
        r = await client.post(
            "/api/v1/auth/login",
            json={"tenant_slug": "alpha-test", "email": email, "password": "password123"},
        )
        client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"

    await login("bob@test.edu")
    p = await _project(client, "Bob's private project")
    await client.patch(
        f"/api/v1/projects/{p['id']}/artifacts/lean_canvas", json={"data": FULL_CANVAS}
    )

    await login("carol@test.edu")  # another student, not staff
    resp = await client.post(f"/api/v1/projects/{p['id']}/gates/idea/validate")
    assert resp.status_code in (403, 404), resp.text
    assert "job_id" not in resp.json()


# ─── Plan ───────────────────────────────────────────────────

async def test_plan_with_no_tasks_is_instant_and_never_asks_the_ai(auth_client, mock_ai):
    p = await _project(auth_client)
    resp = await auth_client.post(f"/api/v1/projects/{p['id']}/gates/plan/validate")
    assert resp.status_code == 200, resp.text
    assert resp.json()["passed"] is False
    mock_ai.chat_json.assert_not_called()


async def test_plan_that_passes_the_rules_hands_off_to_the_ai(auth_client, alpha_tenant, mock_ai):
    mock_ai.chat_json.return_value = {"passed": True, "reasoning": "Sensible order of work."}
    p = await _project(auth_client)
    created = await auth_client.post(
        f"/api/v1/projects/{p['id']}/plan/tasks",
        json={"name": "Build signup form", "estimate_days": 2,
              "owner_id": str(alpha_tenant["alice"].id)},
    )
    assert created.status_code in (200, 201), created.text

    resp = await auth_client.post(f"/api/v1/projects/{p['id']}/gates/plan/validate")
    result = await _finished(auth_client, resp)

    assert result["gate"] == "plan"
    assert result["passed"] is True
    assert result["ai_feedback"] == "Sensible order of work."


# ─── Blueprint ──────────────────────────────────────────────

async def test_blueprint_with_no_nodes_is_instant_and_never_asks_the_ai(auth_client, mock_ai):
    p = await _project(auth_client)
    resp = await auth_client.post(f"/api/v1/projects/{p['id']}/gates/blueprint/validate")
    assert resp.status_code == 200, resp.text
    assert resp.json()["passed"] is False
    mock_ai.chat_json.assert_not_called()


async def test_blueprint_that_passes_the_rules_hands_off_to_the_ai(auth_client, mock_ai):
    mock_ai.chat_json.return_value = {"passed": True, "reasoning": "Clean separation."}
    p = await _project(auth_client)
    saved = await auth_client.patch(f"/api/v1/projects/{p['id']}/blueprint", json=DIAGRAM)
    assert saved.status_code == 200, saved.text

    resp = await auth_client.post(f"/api/v1/projects/{p['id']}/gates/blueprint/validate")
    result = await _finished(auth_client, resp)

    assert result["gate"] == "blueprint"
    assert result["ai_feedback"] == "Clean separation."
