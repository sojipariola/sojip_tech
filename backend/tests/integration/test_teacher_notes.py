"""
Integration tests for the teacher notes feature.

Teacher notes are per-tenant, per-phase teaching material. Only
teachers and admins can write them. Students see the published note
for their current phase.
"""
import pytest

pytestmark = pytest.mark.integration


# ─── Helpers ─────────────────────────────────────────────

async def _login(client, email: str, tenant_slug: str = "alpha-test") -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "tenant_slug": tenant_slug,
            "email": email,
            "password": "password123",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


NOTE_BODY = (
    "Start with the person, not the problem. A specific person with a "
    "specific frustration beats a category every time.\n\n"
    "Try this: name three real people who would use your idea. If you "
    "can't, the problem isn't narrow enough yet."
)


# ─── Tests ───────────────────────────────────────────────

async def test_teacher_can_create_published_note(auth_client, alpha_tenant):
    """A teacher creates a published note for the Idea phase."""
    resp = await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "idea",
            "title": "How to write a strong Problem statement",
            "body": NOTE_BODY,
            "links": [
                {
                    "label": "The Mom Test (book)",
                    "url": "https://www.momtestbook.com/",
                    "kind": "docs",
                }
            ],
            "is_published": True,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["phase"] == "idea"
    assert body["is_published"] is True
    assert body["title"] == "How to write a strong Problem statement"
    assert len(body["links"]) == 1
    assert body["links"][0]["kind"] == "docs"


async def test_student_cannot_create_note(client, alpha_tenant):
    """A student cannot create a teacher note — 403."""
    token = await _login(client, "bob@test.edu")
    resp = await client.post(
        "/api/v1/teacher-notes",
        headers=_auth(token),
        json={
            "phase": "idea",
            "title": "I shouldn't be able to do this",
            "body": "But I'm trying anyway to make sure the API is safe.",
            "links": [],
            "is_published": True,
        },
    )
    assert resp.status_code == 403
    assert "teacher" in resp.text.lower()


async def test_multiple_published_notes_per_phase_allowed(auth_client, alpha_tenant):
    """
    Publishing a second note for a phase that already has one is fine
    now — several notes (e.g. one per tech topic) can be live for the
    same phase at once.
    """
    first = await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "plan",
            "title": "First published note",
            "body": NOTE_BODY,
            "links": [],
            "is_published": True,
        },
    )
    assert first.status_code == 201, first.text

    second = await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "plan",
            "topic": "js-react",
            "title": "Second published note",
            "body": NOTE_BODY,
            "links": [],
            "is_published": True,
        },
    )
    assert second.status_code == 201, second.text
    assert second.json()["topic"] == "js-react"

    for note_id in (first.json()["id"], second.json()["id"]):
        send = await auth_client.post(f"/api/v1/teacher-notes/{note_id}/send", json={})
        assert send.status_code == 200, send.text

    resp = await auth_client.get("/api/v1/teacher-notes/phase/plan")
    assert resp.status_code == 200, resp.text
    titles = {n["title"] for n in resp.json()}
    assert titles == {"First published note", "Second published note"}


async def test_drafts_can_coexist_with_published(auth_client, alpha_tenant):
    """A draft can exist alongside a published note for the same phase."""
    published = await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "blueprint",
            "title": "Published architecture guide",
            "body": NOTE_BODY,
            "links": [],
            "is_published": True,
        },
    )
    assert published.status_code == 201, published.text

    draft = await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "blueprint",
            "title": "Draft — next semester's version",
            "body": NOTE_BODY,
            "links": [],
            "is_published": False,
        },
    )
    assert draft.status_code == 201, draft.text
    assert draft.json()["is_published"] is False


async def test_student_sees_published_not_draft(
    auth_client, client, alpha_tenant
):
    """
    When both a published and a draft exist for a phase, a student
    sees only the published one — the draft never appears in the list.
    """
    # Teacher creates both, and sends only the published one — a draft
    # has no "send" to call, it's just never published in the first place.
    published = await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "idea",
            "title": "The published guide",
            "body": NOTE_BODY,
            "links": [],
            "is_published": True,
        },
    )
    send = await auth_client.post(
        f"/api/v1/teacher-notes/{published.json()['id']}/send", json={}
    )
    assert send.status_code == 200, send.text
    await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "idea",
            "title": "The secret draft",
            "body": NOTE_BODY,
            "links": [],
            "is_published": False,
        },
    )

    # Student fetches the notes for the phase
    token = await _login(client, "bob@test.edu")
    resp = await client.get(
        "/api/v1/teacher-notes/phase/idea",
        headers=_auth(token),
    )
    assert resp.status_code == 200, resp.text
    notes = resp.json()
    titles = {n["title"] for n in notes}
    assert "The published guide" in titles
    assert "The secret draft" not in titles
    assert all(n["is_published"] for n in notes)


async def test_topic_filters_notes_within_a_phase(auth_client, alpha_tenant):
    """A topic query param narrows the phase list to matching notes only."""
    react_note = await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "development",
            "topic": "js-react",
            "title": "React unit notes",
            "body": NOTE_BODY,
            "links": [],
            "is_published": True,
        },
    )
    django_note = await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "development",
            "topic": "py-django",
            "title": "Django unit notes",
            "body": NOTE_BODY,
            "links": [],
            "is_published": True,
        },
    )
    for note_id in (react_note.json()["id"], django_note.json()["id"]):
        send = await auth_client.post(f"/api/v1/teacher-notes/{note_id}/send", json={})
        assert send.status_code == 200, send.text

    resp = await auth_client.get(
        "/api/v1/teacher-notes/phase/development?topic=js-react"
    )
    assert resp.status_code == 200, resp.text
    notes = resp.json()
    assert len(notes) == 1
    assert notes[0]["title"] == "React unit notes"


async def test_cross_tenant_notes_are_isolated(
    auth_client, client, db_session, alpha_tenant
):
    """
    A teacher in Alpha writes a note. A user in Beta (different tenant)
    must not see it when querying their own tenant's notes.
    """
    # Alpha teacher creates a note
    await auth_client.post(
        "/api/v1/teacher-notes",
        json={
            "phase": "idea",
            "title": "Alpha-only note",
            "body": NOTE_BODY,
            "links": [],
            "is_published": True,
        },
    )

    # Create Beta tenant + a teacher
    from app.core.security import hash_password
    from app.models.tenant import Tenant
    from app.models.user import User

    beta = Tenant(name="Beta Notes Test", slug="beta-notes-test", tier="free")
    db_session.add(beta)
    await db_session.flush()

    beta_teacher = User(
        tenant_id=beta.id,
        email="teach@beta-notes.io",
        full_name="Beta Teacher",
        hashed_password=hash_password("password123"),
        role="teacher",
        skill_tier="professional",
    )
    db_session.add(beta_teacher)
    await db_session.flush()

    beta_token = await _login(
        client, "teach@beta-notes.io", tenant_slug="beta-notes-test"
    )

    # Beta teacher lists all notes — should see zero
    resp = await client.get(
        "/api/v1/teacher-notes",
        headers=_auth(beta_token),
    )
    assert resp.status_code == 200, resp.text
    notes = resp.json()
    assert notes == [], (
        f"Tenant isolation broken: Beta teacher saw {len(notes)} note(s) "
        f"belonging to Alpha. Titles: {[n['title'] for n in notes]}"
    )

    # Beta teacher asks for the idea-phase notes — empty list (not theirs)
    resp = await client.get(
        "/api/v1/teacher-notes/phase/idea",
        headers=_auth(beta_token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json() == []
