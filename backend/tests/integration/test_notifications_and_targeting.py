"""
Integration tests for:
- Notifications (list mine, mark read, mark all read)
- Teacher Notes targeted sending (publishing alone no longer implies
  visible-to-everyone; a separate "send" step controls who actually
  sees it, and notifies them)
- The Students page project drill-down (list a specific student's
  projects) and the "teacher viewed a student's project" notification

Note on fixtures: auth_client and student_client both wrap the SAME
underlying httpx client (just re-authenticated), so a test that needs
to act as more than one persona must never request both of those
fixtures together — whichever one's login runs last silently wins for
both. Instead, every multi-persona test below takes the bare `client`
fixture and switches identity explicitly with `_login_as`.
"""
import pytest

pytestmark = pytest.mark.integration


async def _login_as(client, email: str):
    resp = await client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": "alpha-test", "email": email, "password": "password123"},
    )
    assert resp.status_code == 200, resp.text
    client.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"
    return client


# ─── Notifications ──────────────────────────────────────────

async def test_list_notifications_empty_by_default(student_client):
    resp = await student_client.get("/api/v1/notifications")
    assert resp.status_code == 200, resp.text
    assert resp.json() == []


async def test_unread_count_and_mark_read(client, alpha_tenant):
    await _login_as(client, "alice@test.edu")
    create = await client.post(
        "/api/v1/teacher-notes",
        json={"phase": "idea", "title": "Test note", "body": "Some real body text here."},
    )
    assert create.status_code == 201, create.text
    note_id = create.json()["id"]
    send = await client.post(f"/api/v1/teacher-notes/{note_id}/send", json={})
    assert send.status_code == 200, send.text

    await _login_as(client, "bob@test.edu")
    count = await client.get("/api/v1/notifications/unread-count")
    assert count.json()["count"] == 1

    notifs = await client.get("/api/v1/notifications")
    notif_id = notifs.json()[0]["id"]
    assert notifs.json()[0]["is_read"] is False

    mark = await client.post(f"/api/v1/notifications/{notif_id}/read")
    assert mark.status_code == 200, mark.text
    assert mark.json()["is_read"] is True

    count2 = await client.get("/api/v1/notifications/unread-count")
    assert count2.json()["count"] == 0


async def test_mark_all_read(client, alpha_tenant):
    await _login_as(client, "alice@test.edu")
    for i in range(3):
        create = await client.post(
            "/api/v1/teacher-notes",
            json={"phase": "idea", "title": f"Note {i}", "body": "Some real body text here."},
        )
        assert create.status_code == 201, create.text
        send = await client.post(f"/api/v1/teacher-notes/{create.json()['id']}/send", json={})
        assert send.status_code == 200, send.text

    await _login_as(client, "bob@test.edu")
    assert (await client.get("/api/v1/notifications/unread-count")).json()["count"] == 3
    resp = await client.post("/api/v1/notifications/read-all")
    assert resp.status_code == 200, resp.text
    assert (await client.get("/api/v1/notifications/unread-count")).json()["count"] == 0


async def test_cannot_read_someone_elses_notification(client, alpha_tenant):
    await _login_as(client, "alice@test.edu")
    create = await client.post(
        "/api/v1/teacher-notes",
        json={"phase": "idea", "title": "For Bob only", "body": "Some real body text here."},
    )
    note_id = create.json()["id"]
    send = await client.post(
        f"/api/v1/teacher-notes/{note_id}/send",
        json={"recipient_user_ids": [str(alpha_tenant["bob"].id)]},
    )
    assert send.status_code == 200, send.text

    await _login_as(client, "bob@test.edu")
    bob_notif_id = (await client.get("/api/v1/notifications")).json()[0]["id"]

    await _login_as(client, "carol@test.edu")
    resp = await client.post(f"/api/v1/notifications/{bob_notif_id}/read")
    assert resp.status_code == 404


# ─── Teacher Notes: publish vs. send, and targeting ─────────

async def test_publishing_alone_is_not_visible_to_students(client, alpha_tenant):
    await _login_as(client, "alice@test.edu")
    create = await client.post(
        "/api/v1/teacher-notes",
        json={"phase": "idea", "title": "Not sent yet", "body": "Some real body text here.",
              "is_published": True},
    )
    assert create.status_code == 201, create.text

    await _login_as(client, "bob@test.edu")
    phase_notes = await client.get("/api/v1/teacher-notes/phase/idea")
    assert phase_notes.status_code == 200, phase_notes.text
    assert phase_notes.json() == []  # published, but never sent — invisible to the student


async def test_send_to_whole_class_makes_it_visible_to_everyone(auth_client, client, alpha_tenant):
    create = await auth_client.post(
        "/api/v1/teacher-notes",
        json={"phase": "idea", "title": "For everyone", "body": "Some real body text here."},
    )
    note_id = create.json()["id"]
    send = await auth_client.post(f"/api/v1/teacher-notes/{note_id}/send", json={})
    assert send.status_code == 200, send.text
    assert send.json()["recipient_user_ids"] is None

    for email in ("bob@test.edu", "carol@test.edu"):
        await _login_as(client, email)
        phase_notes = await client.get("/api/v1/teacher-notes/phase/idea")
        titles = [n["title"] for n in phase_notes.json()]
        assert "For everyone" in titles


async def test_send_to_specific_student_hides_it_from_others(client, alpha_tenant):
    await _login_as(client, "alice@test.edu")
    create = await client.post(
        "/api/v1/teacher-notes",
        json={"phase": "idea", "title": "For Bob only", "body": "Some real body text here."},
    )
    note_id = create.json()["id"]
    send = await client.post(
        f"/api/v1/teacher-notes/{note_id}/send",
        json={"recipient_user_ids": [str(alpha_tenant["bob"].id)]},
    )
    assert send.status_code == 200, send.text

    await _login_as(client, "bob@test.edu")
    bob_notes = await client.get("/api/v1/teacher-notes/phase/idea")
    assert "For Bob only" in [n["title"] for n in bob_notes.json()]

    await _login_as(client, "carol@test.edu")
    carol_notes = await client.get("/api/v1/teacher-notes/phase/idea")
    assert "For Bob only" not in [n["title"] for n in carol_notes.json()]


async def test_teachers_see_every_sent_note_regardless_of_targeting(auth_client, alpha_tenant):
    create = await auth_client.post(
        "/api/v1/teacher-notes",
        json={"phase": "idea", "title": "For Bob only, staff view", "body": "Real body text."},
    )
    note_id = create.json()["id"]
    await auth_client.post(
        f"/api/v1/teacher-notes/{note_id}/send",
        json={"recipient_user_ids": [str(alpha_tenant["bob"].id)]},
    )
    resp = await auth_client.get("/api/v1/teacher-notes/phase/idea")
    assert "For Bob only, staff view" in [n["title"] for n in resp.json()]


async def test_cannot_send_an_unpublished_note(auth_client):
    create = await auth_client.post(
        "/api/v1/teacher-notes",
        json={"phase": "idea", "title": "Draft", "body": "Real body text.", "is_published": False},
    )
    note_id = create.json()["id"]
    resp = await auth_client.post(f"/api/v1/teacher-notes/{note_id}/send", json={})
    assert resp.status_code == 409


async def test_send_rejects_a_non_student_recipient(auth_client, alpha_tenant):
    create = await auth_client.post(
        "/api/v1/teacher-notes",
        json={"phase": "idea", "title": "Bad recipient", "body": "Real body text."},
    )
    note_id = create.json()["id"]
    resp = await auth_client.post(
        f"/api/v1/teacher-notes/{note_id}/send",
        json={"recipient_user_ids": [str(alpha_tenant["alice"].id)]},
    )
    assert resp.status_code == 400


# ─── Students page: project drill-down + notify-viewed ──────

async def test_list_student_projects(auth_client, alpha_tenant):
    pushed = await auth_client.post(
        "/api/v1/projects/push",
        json={"student_id": str(alpha_tenant["bob"].id), "name": "Pushed Project"},
    )
    assert pushed.status_code == 201, pushed.text

    resp = await auth_client.get(f"/api/v1/users/students/{alpha_tenant['bob'].id}/projects")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["student"]["full_name"] == "Bob Tester"
    assert "Pushed Project" in [p["name"] for p in body["projects"]]


async def test_list_student_projects_requires_staff(student_client, alpha_tenant):
    resp = await student_client.get(f"/api/v1/users/students/{alpha_tenant['bob'].id}/projects")
    assert resp.status_code == 403


async def test_notify_viewed_creates_a_notification_for_the_owner(client, alpha_tenant):
    await _login_as(client, "alice@test.edu")
    pushed = await client.post(
        "/api/v1/projects/push",
        json={"student_id": str(alpha_tenant["bob"].id), "name": "Watched Project"},
    )
    assert pushed.status_code == 201, pushed.text
    project_id = pushed.json()["id"]

    resp = await client.post(f"/api/v1/projects/{project_id}/notify-viewed")
    assert resp.status_code == 204, resp.text

    await _login_as(client, "bob@test.edu")
    notifs = await client.get("/api/v1/notifications")
    assert any("Watched Project" in n["message"] for n in notifs.json())


async def test_notify_viewed_is_a_noop_for_the_projects_own_owner(auth_client):
    """A teacher opening their own project never notifies themself."""
    create = await auth_client.post(
        "/api/v1/projects", json={"name": "Alice's Own Project", "description": "Test"}
    )
    assert create.status_code == 201, create.text
    project_id = create.json()["id"]

    resp = await auth_client.post(f"/api/v1/projects/{project_id}/notify-viewed")
    assert resp.status_code == 204, resp.text

    notifs = await auth_client.get("/api/v1/notifications")
    assert notifs.json() == []
