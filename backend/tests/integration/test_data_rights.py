"""
Integration tests — people's rights over their data.

Consent at sign-up, "download my data", "delete my account", an institution
admin erasing someone, and the platform closing an institution.

The shape of the important ones: build a small world of related data, do the
thing, then assert on exactly what is gone, what is kept, and what nobody else
can see.
"""
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select

from app.config import settings
from app.legal import TERMS_VERSION
from app.models.artifact import Artifact
from app.models.audit_event import AuditEvent
from app.models.game_score import GameScore
from app.models.password_reset_token import PasswordResetToken
from app.models.plan import Subscription
from app.models.project import Project
from app.models.remark import Remark
from app.models.teacher_note import TeacherNote
from app.models.tenant import Tenant
from app.models.user import User
from app.models.validation import PeerValidation
from app.services import account_deletion
from app.services.audit_service import record_audit
from app.services.avatar_service import AVATARS_DIR
from tests.integration._helpers import API, PASSWORD, _login, _user

pytestmark = pytest.mark.integration


# ─── helpers ─────────────────────────────────────────────

async def _count(db, model, *where):
    return (await db.execute(select(func.count()).select_from(model).where(*where))).scalar_one()


async def _project(db, tenant, owner, name):
    p = Project(tenant_id=tenant.id, owner_id=owner.id, name=name,
                slug=name.lower().replace(" ", "-"), description=f"about {name}",
                current_phase="idea", tier="beginner")
    db.add(p)
    await db.flush()
    art = Artifact(tenant_id=tenant.id, project_id=p.id, phase="idea", kind="lean_canvas",
                   version=1, is_current=True, data={"problem": f"the problem of {name}"})
    db.add(art)
    await db.flush()
    return p, art


@pytest_asyncio.fixture
async def story(world):
    """A student with a full life on the platform, plus a classmate and a teacher
    who interact with it — so we can check what leaves with her and what stays."""
    db, tenant = world.db, world.a
    sam = world.a_student                                   # the person we'll erase
    cam = await _user(db, tenant, "classmate@a.edu", "student")
    sam.full_name, cam.full_name = "Sam Student", "Cam Classmate"
    world.a_teacher.full_name = "Tia Teacher"

    sam_p, sam_art = await _project(db, tenant, sam, "Sam Robot")
    sam_p2, _ = await _project(db, tenant, sam, "Sam Garden App")
    cam_p, cam_art = await _project(db, tenant, cam, "Cam Chess Club")

    db.add(PeerValidation(tenant_id=tenant.id, project_id=sam_p.id, validator_id=cam.id,
                          phase="idea", comment="Cam says: solid problem statement"))
    db.add(PeerValidation(tenant_id=tenant.id, project_id=cam_p.id, validator_id=sam.id,
                          phase="idea", comment="Sam says: needs a clearer user"))
    db.add(Remark(tenant_id=tenant.id, project_id=sam_p.id, artifact_id=sam_art.id,
                  author_id=world.a_teacher.id, author_role="teacher", field_path="problem",
                  body="Tia says: be more specific", kind="comment"))
    db.add(Remark(tenant_id=tenant.id, project_id=cam_p.id, artifact_id=cam_art.id,
                  author_id=world.a_teacher.id, author_role="teacher", field_path="problem",
                  body="Tia's note on Cam", kind="comment"))
    db.add(GameScore(tenant_id=tenant.id, user_id=sam.id, phase="idea", correct_count=4,
                     total_questions=5, duration_seconds=60, score=420))
    db.add(PasswordResetToken(user_id=sam.id, token_hash="x" * 64,
                              expires_at=datetime(2030, 1, 1, tzinfo=UTC)))
    db.add(TeacherNote(tenant_id=tenant.id, author_id=world.a_teacher.id, phase="idea",
                       title="How to write a problem statement", body="Be specific."))
    await db.flush()
    world.cam, world.sam_projects, world.cam_project = cam, [sam_p, sam_p2], cam_p
    return world


# ─── consent at sign-up ──────────────────────────────────

async def test_registration_requires_and_records_acceptance_of_the_terms(client, world):
    body = {"tenant_slug": "school-b", "email": "new@b.edu", "full_name": "New Person",
            "password": PASSWORD, "role": "student"}
    refused = await client.post(f"{API}/auth/register", json=body)
    assert refused.status_code == 400 and "accept the Terms" in refused.json()["detail"]
    assert await _count(world.db, User, User.email == "new@b.edu") == 0

    ok = await client.post(f"{API}/auth/register", json={**body, "accept_terms": True})
    assert ok.status_code == 201
    row = (await world.db.execute(select(User).where(User.email == "new@b.edu"))).scalar_one()
    assert row.terms_version == TERMS_VERSION
    assert abs((datetime.now(UTC) - row.terms_accepted_at).total_seconds()) < 60


async def test_an_omitted_or_false_acceptance_is_refused_not_assumed(client, world):
    for extra in ({}, {"accept_terms": False}):
        r = await client.post(f"{API}/auth/register", json={
            "tenant_slug": "school-b", "email": "x@b.edu", "full_name": "Some One",
            "password": PASSWORD, "role": "student", **extra})
        assert r.status_code == 400


async def test_accounts_created_by_an_admin_record_no_acceptance_rather_than_faking_one(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    made = await client.post(f"{API}/admin/users", headers=h, json={
        "email": "made@a.edu", "full_name": "Made By Admin", "password": "made-pass-123"})
    assert made.status_code == 201
    row = (await world.db.execute(select(User).where(User.email == "made@a.edu"))).scalar_one()
    assert row.terms_accepted_at is None and row.terms_version is None


def test_the_backend_and_frontend_agree_on_which_terms_version_is_current():
    legal = Path(__file__).resolve().parents[3] / "frontend" / "src" / "lib" / "legal.ts"
    if not legal.exists():
        pytest.skip("frontend sources not present")
    assert f'effectiveDate: "{TERMS_VERSION}"' in legal.read_text(encoding="utf-8"), (
        "app/legal.py TERMS_VERSION and frontend/src/lib/legal.ts effectiveDate must match")


# ─── download my data ────────────────────────────────────

async def test_the_export_holds_my_data_and_withholds_other_peoples_identities(client, story):
    sam = story.a_student
    sam.github_username, sam.github_token_encrypted = "sam-octo", "SECRET-CIPHERTEXT-DO-NOT-LEAK"
    await story.db.flush()
    h = await _login(client, "school-a", "student@a.edu")

    r = await client.get(f"{API}/users/me/export", headers=h)
    assert r.status_code == 200
    data, raw = r.json(), r.text

    assert data["account"]["email"] == "student@a.edu" and data["account"]["github_username"] == "sam-octo"
    assert {p["name"] for p in data["projects"]} == {"Sam Robot", "Sam Garden App"}
    robot = next(p for p in data["projects"] if p["name"] == "Sam Robot")
    assert robot["artifacts"][0]["content"] == {"problem": "the problem of Sam Robot"}
    assert [f["text"] for f in robot["feedback_you_received"]] == ["Tia says: be more specific"]
    assert robot["feedback_you_received"][0]["from"] == "your teacher"
    assert [v["comment"] for v in robot["peer_reviews_you_received"]] == ["Cam says: solid problem statement"]
    assert robot["peer_reviews_you_received"][0]["from"] == "a classmate"
    assert [v["comment"] for v in data["peer_reviews_you_wrote"]] == ["Sam says: needs a clearer user"]
    assert data["game_scores"][0]["score"] == 420

    # What must NOT be in there:
    for forbidden in ("Cam Classmate", "classmate@a.edu", "Tia Teacher", "teacher@a.edu",
                      "Cam Chess Club", "Tia's note on Cam",                     # someone else's work
                      "SECRET-CIPHERTEXT-DO-NOT-LEAK", "hashed_password", "$2b$", "password_hash"):
        assert forbidden not in raw, f"{forbidden!r} leaked into the export"


async def test_the_export_is_a_no_store_download_and_is_recorded(client, story):
    h = await _login(client, "school-a", "student@a.edu")
    r = await client.get(f"{API}/users/me/export", headers=h)
    assert r.headers["content-disposition"].startswith('attachment; filename="sojip-data-')
    assert r.headers["cache-control"] == "no-store"
    events = (await story.db.execute(
        select(AuditEvent).where(AuditEvent.action == "user.data_exported",
                                 AuditEvent.target_id == story.a_student.id))).scalars().all()
    assert len(events) == 1 and events[0].scope == "self"


async def test_exports_are_limited_to_a_few_an_hour(client, story, redis_up):
    h = await _login(client, "school-a", "student@a.edu")
    codes = [(await client.get(f"{API}/users/me/export", headers=h)).status_code for _ in range(6)]
    assert codes == [200, 200, 200, 200, 200, 429]


async def test_the_export_needs_a_login(client, world):
    assert (await client.get(f"{API}/users/me/export")).status_code == 401


# ─── delete my account ───────────────────────────────────

async def test_a_wrong_password_deletes_nothing(client, story, redis_up):
    h = await _login(client, "school-a", "student@a.edu")
    for _ in range(8):
        r = await client.request("DELETE", f"{API}/users/me", headers=h, json={"password": "nope"})
        assert r.status_code == 403
    assert (await client.request("DELETE", f"{API}/users/me", headers=h,
                                 json={"password": PASSWORD})).status_code == 429, "guessing is limited"
    assert await _count(story.db, User, User.email == "student@a.edu") == 1


async def test_deleting_my_account_removes_me_and_what_is_mine_but_not_anyone_elses(client, story):
    db, sam = story.db, story.a_student
    h = await _login(client, "school-a", "student@a.edu")

    r = await client.request("DELETE", f"{API}/users/me", headers=h, json={"password": PASSWORD})
    assert r.status_code == 200 and r.json()["deleted"] is True
    assert "backups" in r.json()["message"], "be honest that backups keep copies for a while"

    # gone: her, her projects and their contents, her scores, tokens and the reviews she wrote
    assert await _count(db, User, User.id == sam.id) == 0
    assert await _count(db, Project, Project.owner_id == sam.id) == 0
    assert await _count(db, Artifact, Artifact.project_id.in_([p.id for p in story.sam_projects])) == 0
    assert await _count(db, GameScore, GameScore.user_id == sam.id) == 0
    assert await _count(db, PasswordResetToken, PasswordResetToken.user_id == sam.id) == 0
    assert await _count(db, PeerValidation, PeerValidation.validator_id == sam.id) == 0
    # the review a classmate wrote ABOUT her project goes with the project
    assert await _count(db, PeerValidation, PeerValidation.project_id == story.sam_projects[0].id) == 0

    # kept: everyone else's work and the institution's content
    assert await _count(db, Project, Project.id == story.cam_project.id) == 1
    assert await _count(db, User, User.id == story.cam.id) == 1
    assert await _count(db, Remark, Remark.project_id == story.cam_project.id) == 1
    assert await _count(db, TeacherNote, TeacherNote.tenant_id == story.a.id) == 1

    # and her session is dead at once, not at token expiry
    assert (await client.get(f"{API}/auth/me", headers=h)).status_code == 401


async def test_the_avatar_file_goes_and_github_is_asked_to_revoke(client, story, monkeypatch):
    sam = story.a_student
    AVATARS_DIR.mkdir(parents=True, exist_ok=True)
    avatar = AVATARS_DIR / f"{sam.id}.webp"
    avatar.write_bytes(b"RIFF....WEBPfake")
    sam.avatar_path, sam.github_token_encrypted = f"avatars/{sam.id}.webp", "CIPHERTEXT-123"
    await story.db.flush()

    revoked: list[str] = []

    async def spy(token, **_):
        revoked.append(token)
        return True

    monkeypatch.setattr(account_deletion, "revoke_github_grant", spy)
    h = await _login(client, "school-a", "student@a.edu")
    try:
        r = await client.request("DELETE", f"{API}/users/me", headers=h, json={"password": PASSWORD})
        assert r.status_code == 200 and r.json()["github_revocation_requested"] is True
        assert not avatar.exists(), "the uploaded picture must not be left on disk"
        assert revoked == ["CIPHERTEXT-123"]
    finally:
        avatar.unlink(missing_ok=True)


async def test_the_audit_log_keeps_what_happened_but_forgets_who(client, story):
    db, sam = story.db, story.a_student
    await record_audit(db, actor=story.a_admin, scope="institution", action="user.updated",
                       tenant_id=story.a.id, target_type="user", target_id=sam.id,
                       target_label=sam.email, detail={"changes": {"role": {"from": "a", "to": "b"}},
                                                        "note": f"contact {sam.email} about it"})
    await record_audit(db, actor=sam, scope="self", action="user.password_reset_completed",
                       tenant_id=story.a.id, target_type="user", target_id=sam.id,
                       target_label=sam.email)
    before = await _count(db, AuditEvent)

    h = await _login(client, "school-a", "student@a.edu")
    await client.request("DELETE", f"{API}/users/me", headers=h, json={"password": PASSWORD})

    events = (await db.execute(select(AuditEvent))).scalars().all()
    assert len(events) == before + 1, "the events stay, plus one recording the deletion"
    everything = json.dumps([[e.actor_email, e.target_label, e.detail] for e in events], default=str)
    assert "student@a.edu" not in everything, "the email must be gone from the log entirely"
    assert "Sam Student" not in everything
    deleted = next(e for e in events if e.action == "user.deleted")
    assert deleted.target_label == "deleted-user" and deleted.actor_email == "deleted-user"
    assert deleted.detail == {"role": "student", "requested_by": "self"}


async def test_an_institution_cannot_be_left_without_an_admin_and_the_platform_admin_stays(
    client, world
):
    lone = await _login(client, "school-a", "admin@a.edu")
    r = await client.request("DELETE", f"{API}/users/me", headers=lone, json={"password": PASSWORD})
    assert r.status_code == 400 and "only active admin" in r.json()["detail"]

    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.request("DELETE", f"{API}/users/me", headers=pa, json={"password": PASSWORD})
    assert r.status_code == 400 and "platform administrator" in r.json()["detail"]
    assert await _count(world.db, User, User.email.in_(["admin@a.edu", "pa@hq.edu"])) == 2

    second = await _user(world.db, world.a, "admin2@a.edu", "admin")     # now there IS another admin
    assert (await client.request("DELETE", f"{API}/users/me", headers=lone,
                                 json={"password": PASSWORD})).status_code == 200
    assert second.id


async def test_deleting_a_teacher_keeps_the_institutions_notes_but_not_their_authorship(client, story):
    h = await _login(client, "school-a", "teacher@a.edu")
    r = await client.request("DELETE", f"{API}/users/me", headers=h, json={"password": PASSWORD})
    assert r.status_code == 200
    note = (await story.db.execute(
        select(TeacherNote).where(TeacherNote.tenant_id == story.a.id))).scalar_one()
    assert note.title == "How to write a problem statement" and note.author_id is None


# ─── an institution's admin erasing someone ──────────────

async def test_an_admin_can_erase_a_person_but_only_by_typing_their_email(client, story):
    h = await _login(client, "school-a", "admin@a.edu")
    sam = story.a_student
    url = f"{API}/admin/users/{sam.id}"

    wrong = await client.request("DELETE", url, headers=h, json={"confirm_email": "someone@else.edu"})
    assert wrong.status_code == 400 and await _count(story.db, User, User.id == sam.id) == 1

    ok = await client.request("DELETE", url, headers=h, json={"confirm_email": "STUDENT@a.edu"})
    assert ok.status_code == 200, "the confirmation is case-insensitive, like email"
    assert await _count(story.db, User, User.id == sam.id) == 0
    assert await _count(story.db, Project, Project.owner_id == sam.id) == 0

    deleted = (await story.db.execute(
        select(AuditEvent).where(AuditEvent.action == "user.deleted",
                                 AuditEvent.tenant_id == story.a.id))).scalar_one()
    assert deleted.scope == "institution" and deleted.actor_email == "admin@a.edu"
    assert deleted.detail["requested_by"] == "admin" and "student@a.edu" not in json.dumps(deleted.detail)


async def test_erasing_someone_is_an_admin_only_and_own_institution_only_power(client, story):
    body = {"confirm_email": "student@a.edu"}
    for who in [("school-a", "teacher@a.edu"), ("school-a", "student@a.edu")]:
        h = await _login(client, *who)
        assert (await client.request("DELETE", f"{API}/admin/users/{story.cam.id}", headers=h,
                                     json={"confirm_email": "classmate@a.edu"})).status_code == 403

    other_admin = await _login(client, "school-b", "admin@b.edu")
    assert (await client.request("DELETE", f"{API}/admin/users/{story.a_student.id}",
                                 headers=other_admin, json=body)).status_code == 404

    # A SECOND admin exists, so the "only admin" rule can't be what stops this —
    # it is the self-erasure rule under test.
    await _user(story.db, story.a, "admin2@a.edu", "admin")
    mine = await _login(client, "school-a", "admin@a.edu")
    own = await client.request("DELETE", f"{API}/admin/users/{story.a_admin.id}", headers=mine,
                               json={"confirm_email": "admin@a.edu"})
    assert own.status_code == 400 and "Delete my account" in own.json()["detail"]
    assert await _count(story.db, User, User.email == "admin@a.edu") == 1
    assert await _count(story.db, User, User.email == "student@a.edu") == 1


async def test_an_ordinary_admin_cannot_erase_a_platform_admin(client, world):
    h = await _login(client, "hq", "admin2@hq.edu")
    r = await client.request("DELETE", f"{API}/admin/users/{world.pa.id}", headers=h,
                             json={"confirm_email": "pa@hq.edu"})
    assert r.status_code == 403 and await _count(world.db, User, User.id == world.pa.id) == 1


# ─── closing an institution ──────────────────────────────

async def test_the_platform_can_close_an_institution_but_only_deliberately(client, story):
    pa = await _login(client, "hq", "pa@hq.edu")
    url = f"{API}/platform/tenants/{story.a.id}"

    ordinary = await _login(client, "school-a", "admin@a.edu")
    assert (await client.request("DELETE", url, headers=ordinary,
                                 json={"confirm_slug": "school-a"})).status_code == 403

    active = await client.request("DELETE", url, headers=pa, json={"confirm_slug": "school-a"})
    assert active.status_code == 400 and "Suspend" in active.json()["detail"]

    own = await client.request("DELETE", f"{API}/platform/tenants/{story.hq.id}", headers=pa,
                               json={"confirm_slug": "hq"})
    assert own.status_code == 400

    await client.post(f"{url}/suspend", headers=pa)
    wrong = await client.request("DELETE", url, headers=pa, json={"confirm_slug": "school-b"})
    assert wrong.status_code == 400 and await _count(story.db, Tenant, Tenant.id == story.a.id) == 1


async def test_closing_an_institution_erases_everything_it_owned_and_nothing_else(client, story):
    db, a, b = story.db, story.a, story.b
    b_users_before = await _count(db, User, User.tenant_id == b.id)
    people = await _count(db, User, User.tenant_id == a.id)
    pa = await _login(client, "hq", "pa@hq.edu")
    await client.post(f"{API}/platform/tenants/{a.id}/suspend", headers=pa)
    # someone in it appears in the audit log by email; that must be redacted too
    await record_audit(db, actor=story.a_admin, scope="institution", action="settings.updated",
                       tenant_id=a.id, target_type="settings", target_id=a.id, target_label=a.name)

    r = await client.request("DELETE", f"{API}/platform/tenants/{a.id}", headers=pa,
                             json={"confirm_slug": "school-a"})
    assert r.status_code == 200 and r.json()["people"] == people and r.json()["projects"] == 3

    for model, col in [(User, User.tenant_id), (Project, Project.tenant_id), (Artifact, Artifact.tenant_id),
                       (Subscription, Subscription.tenant_id), (PeerValidation, PeerValidation.tenant_id),
                       (Remark, Remark.tenant_id), (GameScore, GameScore.tenant_id),
                       (TeacherNote, TeacherNote.tenant_id)]:
        assert await _count(db, model, col == a.id) == 0, f"{model.__name__} rows survived"
    assert await _count(db, Tenant, Tenant.id == a.id) == 0
    assert await _count(db, User, User.tenant_id == b.id) == b_users_before, "another institution was touched"

    events = (await db.execute(select(AuditEvent))).scalars().all()
    dump = json.dumps([[e.actor_email, e.target_label, e.detail] for e in events], default=str)
    for gone in ("admin@a.edu", "teacher@a.edu", "student@a.edu", "classmate@a.edu"):
        assert gone not in dump, f"{gone} survived in the audit log"
    closed = next(e for e in events
                  if e.action == "tenant.deleted" and (e.detail or {}).get("slug") == "school-a")
    assert closed.tenant_id is None, "the link is cleared by the database"
    assert closed.detail["slug"] == "school-a" and closed.detail["people"] == people
    assert closed.actor_email == "pa@hq.edu", "the record of WHO closed it stays"


async def test_closing_an_institution_removes_its_peoples_avatar_files(client, story):
    AVATARS_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    for u in (story.a_student, story.cam):
        f = AVATARS_DIR / f"{u.id}.webp"
        f.write_bytes(b"x")
        u.avatar_path = f"avatars/{u.id}.webp"
        files.append(f)
    await story.db.flush()
    pa = await _login(client, "hq", "pa@hq.edu")
    await client.post(f"{API}/platform/tenants/{story.a.id}/suspend", headers=pa)
    try:
        await client.request("DELETE", f"{API}/platform/tenants/{story.a.id}", headers=pa,
                             json={"confirm_slug": "school-a"})
        assert not any(f.exists() for f in files)
    finally:
        for f in files:
            f.unlink(missing_ok=True)


# ─── disconnecting GitHub ────────────────────────────────

async def test_disconnecting_github_clears_our_copy_and_says_whether_github_confirmed(
    client, world, monkeypatch
):
    from app.api.v1.endpoints import github_oauth

    world.a_student.github_username, world.a_student.github_token_encrypted = "octo", "CT"
    world.a_student.github_connected_at = datetime.now(UTC)
    await world.db.flush()
    h = await _login(client, "school-a", "student@a.edu")

    for github_says in (True, False):
        async def fake(token, _says=github_says, **_):
            return _says

        monkeypatch.setattr(github_oauth, "revoke_github_grant", fake)
        world.a_student.github_token_encrypted = "CT"
        await world.db.flush()
        r = await client.post(f"{API}/auth/github/disconnect", headers=h)
        assert r.status_code == 200
        assert r.json() == {"connected": False, "revoked": github_says}, \
            "GitHub failing to confirm must be reported, not hidden"
        row = (await world.db.execute(select(User).where(User.id == world.a_student.id))).scalar_one()
        assert (row.github_token_encrypted, row.github_username, row.github_connected_at) == (None,) * 3
