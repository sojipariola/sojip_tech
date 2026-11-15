"""
POST /projects/{id}/phase/advance — the one place a project's phase
actually changes.

  200  advanced
  409  gate not met (body lists exactly what's missing; phase unchanged)
  202  Idea gate only: the AI Mentor's verdict on the canvas as it stands
       right now isn't stored yet. A worker asks the model; the client
       polls the job and calls advance again, which then decides
       instantly. The phase change always happens in the advance
       request itself, never in a worker.

Fixture note: auth_client / student_client share one underlying client,
so every multi-persona test takes the bare `client` and switches with
`_login_as` (see test_notifications_and_targeting.py).
"""
import pytest
from sqlalchemy import select

from app.models.project import Project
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
VALIDATORS = ["bob@test.edu", "carol@test.edu", "dan@test.edu"]


# ─── helpers ────────────────────────────────────────────────

async def _login_as(client, email):
    r = await client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": "alpha-test", "email": email, "password": "password123"},
    )
    assert r.status_code == 200, r.text
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"


async def _project(client, name="Advance Project") -> str:
    r = await client.post("/api/v1/projects", json={"name": name, "description": "Test"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _phase(client, pid) -> str:
    r = await client.get(f"/api/v1/projects/{pid}")
    assert r.status_code == 200, r.text
    return r.json()["current_phase"]


async def _set_phase(db_session, pid, phase, **fields):
    row = (await db_session.execute(select(Project).where(Project.id == pid))).scalar_one()
    row.current_phase = phase
    for k, v in fields.items():
        setattr(row, k, v)
    await db_session.flush()


async def _prepare_idea(client, pid):
    """A canvas the rules accept plus 3 peer validations: only the AI verdict is left."""
    r = await client.patch(
        f"/api/v1/projects/{pid}/artifacts/lean_canvas", json={"data": FULL_CANVAS}
    )
    assert r.status_code == 200, r.text
    for email in VALIDATORS:
        login = await client.post(
            "/api/v1/auth/login",
            json={"tenant_slug": "alpha-test", "email": email, "password": "password123"},
        )
        v = await client.post(
            f"/api/v1/projects/{pid}/validations",
            json={"comment": f"Looks good — {email}"},
            headers={"Authorization": f"Bearer {login.json()['access_token']}"},
        )
        assert v.status_code == 201, v.text


def _advance(client, pid):
    return client.post(f"/api/v1/projects/{pid}/phase/advance")


async def _advance_via_verdict(client, pid):
    """What the UI does: advance; if told to wait for the AI, poll, then advance again."""
    first = await _advance(client, pid)
    if first.status_code != 202:
        return first
    job = await client.get(f"/api/v1/ai/jobs/{first.json()['job_id']}")
    assert job.status_code == 200 and job.json()["status"] == "done", job.text
    return await _advance(client, pid)


# ─── access ─────────────────────────────────────────────────

async def test_advance_requires_sign_in(client):
    r = await client.post("/api/v1/projects/00000000-0000-0000-0000-000000000000/phase/advance")
    assert r.status_code in (401, 403)


async def test_another_student_cannot_advance_your_project(client, alpha_tenant):
    await _login_as(client, "bob@test.edu")
    pid = await _project(client, "Bob's project")
    await _login_as(client, "carol@test.edu")
    r = await _advance(client, pid)
    assert r.status_code in (403, 404), r.text
    await _login_as(client, "bob@test.edu")
    assert await _phase(client, pid) == "idea"


# ─── Idea → Plan (rules + the AI verdict) ───────────────────

async def test_idea_not_ready_is_refused_instantly_and_lists_what_is_missing(auth_client, mock_ai):
    pid = await _project(auth_client)  # empty canvas, no validations
    r = await _advance(auth_client, pid)
    assert r.status_code == 409, r.text
    detail = r.json()["detail"]
    assert detail["gate"] == "idea_to_plan"
    assert any("Lean Canvas" in m for m in detail["missing"])
    assert any("peer validation" in m for m in detail["missing"])
    mock_ai.chat_json.assert_not_called()  # the rules said no; nobody waited on a model
    assert await _phase(auth_client, pid) == "idea"


async def test_idea_hands_off_for_the_verdict_then_advances(auth_client, mock_ai):
    pid = await _project(auth_client)
    await _prepare_idea(auth_client, pid)

    first = await _advance(auth_client, pid)
    assert first.status_code == 202, first.text
    assert first.json()["status"] == "pending" and first.json()["job_id"]
    assert await _phase(auth_client, pid) == "idea"  # asking is not advancing

    job = await auth_client.get(f"/api/v1/ai/jobs/{first.json()['job_id']}")
    assert job.json()["status"] == "done", job.text

    second = await _advance(auth_client, pid)
    assert second.status_code == 200, second.text
    body = second.json()
    assert (body["previous_phase"], body["current_phase"]) == ("idea", "plan")
    assert body["gate"]["passed"] is True
    assert await _phase(auth_client, pid) == "plan"
    assert mock_ai.chat_json.await_count == 1  # asked once, by the worker


async def test_advancing_versions_the_artifact(auth_client):
    pid = await _project(auth_client)
    await _prepare_idea(auth_client, pid)
    before = await auth_client.get(f"/api/v1/projects/{pid}/artifacts/lean_canvas")
    r = await _advance_via_verdict(auth_client, pid)
    assert r.status_code == 200, r.text
    after = await auth_client.get(f"/api/v1/projects/{pid}/artifacts/lean_canvas")
    assert after.json()["version"] == before.json()["version"] + 1


async def test_ai_objection_blocks_the_advance(auth_client, mock_ai):
    mock_ai.chat_json.return_value = {"passed": False, "question": "Which school, specifically?"}
    pid = await _project(auth_client)
    await _prepare_idea(auth_client, pid)

    r = await _advance_via_verdict(auth_client, pid)
    assert r.status_code == 409, r.text
    detail = r.json()["detail"]
    assert "AI Mentor has a follow-up question" in detail["missing"]
    assert detail["ai_feedback"] == "Which school, specifically?"
    assert await _phase(auth_client, pid) == "idea"


async def test_ai_outage_does_not_trap_a_student_who_met_every_rule(auth_client, mock_ai):
    mock_ai.chat_json.side_effect = AIServiceError("model busy")
    pid = await _project(auth_client)
    await _prepare_idea(auth_client, pid)

    r = await _advance_via_verdict(auth_client, pid)
    assert r.status_code == 200, r.text
    assert await _phase(auth_client, pid) == "plan"


async def test_an_edit_after_the_check_cannot_ride_on_the_old_approval(auth_client, mock_ai):
    pid = await _project(auth_client)
    await _prepare_idea(auth_client, pid)
    first = await _advance(auth_client, pid)  # 202: verdict requested...
    await auth_client.get(f"/api/v1/ai/jobs/{first.json()['job_id']}")  # ...and stored

    edited = dict(FULL_CANVAS, problem="A completely different problem statement, written afterwards.")
    r = await auth_client.patch(
        f"/api/v1/projects/{pid}/artifacts/lean_canvas", json={"data": edited}
    )
    assert r.status_code == 200, r.text

    again = await _advance(auth_client, pid)
    assert again.status_code == 202, again.text  # the old approval was for different text
    assert await _phase(auth_client, pid) == "idea"
    assert mock_ai.chat_json.await_count == 2  # judged the new canvas on its own merits


async def test_a_stored_verdict_makes_the_advisory_check_instant_too(auth_client):
    pid = await _project(auth_client)
    await _prepare_idea(auth_client, pid)
    first = await _advance(auth_client, pid)
    await auth_client.get(f"/api/v1/ai/jobs/{first.json()['job_id']}")

    check = await auth_client.post(f"/api/v1/projects/{pid}/gates/idea/validate")
    assert check.status_code == 200, check.text  # no second wait for the same canvas
    assert check.json()["passed"] is True


# ─── Plan → Blueprint → Scaffold → Development → Deployment ──

async def test_plan_without_owned_tasks_is_refused(auth_client, db_session):
    pid = await _project(auth_client)
    await _set_phase(db_session, pid, "plan")
    r = await _advance(auth_client, pid)
    assert r.status_code == 409, r.text
    assert await _phase(auth_client, pid) == "plan"


async def test_plan_advances_to_blueprint_with_no_ai_wait(auth_client, db_session, alpha_tenant, mock_ai):
    pid = await _project(auth_client)
    await _set_phase(db_session, pid, "plan")
    t = await auth_client.post(
        f"/api/v1/projects/{pid}/plan/tasks",
        json={"name": "Build signup form", "estimate_days": 2,
              "owner_id": str(alpha_tenant["alice"].id)},
    )
    assert t.status_code in (200, 201), t.text
    r = await _advance(auth_client, pid)
    assert r.status_code == 200, r.text  # never 202: Plan's rules decide alone
    assert r.json()["current_phase"] == "blueprint"
    mock_ai.chat_json.assert_not_called()


async def test_blueprint_advances_to_scaffold(auth_client, db_session):
    pid = await _project(auth_client)
    await _set_phase(db_session, pid, "blueprint")
    assert (await _advance(auth_client, pid)).status_code == 409  # empty diagram
    saved = await auth_client.patch(f"/api/v1/projects/{pid}/blueprint", json=DIAGRAM)
    assert saved.status_code == 200, saved.text
    r = await _advance(auth_client, pid)
    assert r.status_code == 200, r.text
    assert r.json()["current_phase"] == "scaffold"


async def test_scaffold_needs_a_generated_repository(auth_client, db_session):
    pid = await _project(auth_client)
    await _set_phase(db_session, pid, "scaffold")
    refused = await _advance(auth_client, pid)
    assert refused.status_code == 409, refused.text
    assert any("repository" in m.lower() for m in refused.json()["detail"]["missing"])
    assert await _phase(auth_client, pid) == "scaffold"

    await _set_phase(db_session, pid, "scaffold", github_repo="https://github.com/o/r")
    r = await _advance(auth_client, pid)
    assert r.status_code == 200, r.text
    assert r.json()["current_phase"] == "development"


async def test_development_advances_to_deployment(auth_client, db_session):
    pid = await _project(auth_client)
    await _set_phase(db_session, pid, "development")
    r = await _advance(auth_client, pid)
    assert r.status_code == 200, r.text
    assert r.json()["current_phase"] == "deployment"


async def test_deployment_needs_a_healthy_documented_deployment(auth_client, db_session):
    pid = await _project(auth_client)
    await _set_phase(db_session, pid, "deployment")
    r = await _advance(auth_client, pid)
    assert r.status_code == 409, r.text
    assert any("deployment" in m.lower() for m in r.json()["detail"]["missing"])
    assert await _phase(auth_client, pid) == "deployment"


async def test_maintenance_is_the_last_phase(auth_client, db_session):
    pid = await _project(auth_client)
    await _set_phase(db_session, pid, "maintenance")
    r = await _advance(auth_client, pid)
    assert r.status_code == 409, r.text
    assert "No phase after" in r.json()["detail"]


# ─── a teacher moving a student's project is never silent ───

async def test_teacher_advancing_a_students_project_notifies_the_student(client, alpha_tenant, db_session):
    await _login_as(client, "alice@test.edu")
    pushed = await client.post(
        "/api/v1/projects/push",
        json={"student_id": str(alpha_tenant["bob"].id), "name": "Bob's pushed project"},
    )
    assert pushed.status_code == 201, pushed.text
    pid = pushed.json()["id"]
    await _set_phase(db_session, pid, "development")

    assert (await _advance(client, pid)).status_code == 200

    await _login_as(client, "bob@test.edu")
    notes = (await client.get("/api/v1/notifications")).json()
    moved = [n for n in notes if n["kind"] == "phase_advanced"]
    assert len(moved) == 1
    assert "Bob's pushed project" in moved[0]["message"]
    assert moved[0]["link"].endswith("/deployment")


async def test_owner_advancing_their_own_project_sends_no_notification(auth_client, db_session):
    pid = await _project(auth_client)
    await _set_phase(db_session, pid, "development")
    assert (await _advance(auth_client, pid)).status_code == 200
    assert (await auth_client.get("/api/v1/notifications")).json() == []
