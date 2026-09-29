"""
Integration tests — students can't see each other's work.

Built on the shared `alpha_tenant` fixture: alice (teacher), and
bob / carol / dan (students) in one institution.

The one deliberate exception to "you only see your own projects" is peer
validation: a student may read a classmate's Idea-phase CANVAS through the
review queue — and nothing else about their project.
"""
import bcrypt
import pytest
from sqlalchemy import select

from app.models.artifact import Artifact
from app.models.plan import Plan, Subscription
from app.models.project import Project
from app.models.user import User
from app.models.validation import PeerValidation

pytestmark = pytest.mark.integration
API = "/api/v1"


async def _headers(client, email):
    r = await client.post(f"{API}/auth/login", json={
        "tenant_slug": "alpha-test", "email": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def _project(db, tenant, owner, slug, phase="idea", tier="beginner"):
    p = Project(tenant_id=tenant.id, owner_id=owner.id, name=slug.replace("-", " ").title(),
                slug=slug, description=f"private notes about {slug}",
                current_phase=phase, tier=tier)
    db.add(p)
    await db.flush()
    return p


async def _canvas(db, tenant, project, problem="A real problem"):
    db.add(Artifact(tenant_id=tenant.id, project_id=project.id, phase="idea",
                    kind="lean_canvas", version=1, is_current=True,
                    data={"problem": problem, "solution": "s", "unique_value": "u",
                          "unfair_advantage": "a"}))
    await db.flush()


async def _speed_up_logins(db, world):
    """conftest hashes fixture users at full bcrypt cost; re-hash them low so
    the many logins in these tests are fast (verification follows the hash)."""
    fast = bcrypt.hashpw(b"password123", bcrypt.gensalt(rounds=4)).decode()
    for u in (world["alice"], world["bob"], world["carol"], world["dan"]):
        u.hashed_password = fast
    await db.flush()


# ─── listing and reading ─────────────────────────────────

async def test_a_student_lists_only_their_own_projects_a_teacher_lists_all(
    client, db_session, alpha_tenant
):
    w = alpha_tenant
    await _speed_up_logins(db_session, w)
    await _project(db_session, w["tenant"], w["bob"], "bobs-app")
    await _project(db_session, w["tenant"], w["carol"], "carols-app")

    bob = await _headers(client, "bob@test.edu")
    mine = (await client.get(f"{API}/projects", headers=bob)).json()
    assert [p["slug"] for p in mine] == ["bobs-app"]
    assert mine[0]["owner_name"] is None

    alice = await _headers(client, "alice@test.edu")
    everyone = {p["slug"]: p for p in (await client.get(f"{API}/projects", headers=alice)).json()}
    assert set(everyone) == {"bobs-app", "carols-app"}
    assert everyone["carols-app"]["owner_name"] == "Carol Tester"


async def test_a_classmates_project_is_invisible_at_every_level(client, db_session, alpha_tenant):
    w = alpha_tenant
    await _speed_up_logins(db_session, w)
    theirs = await _project(db_session, w["tenant"], w["carol"], "carols-app", phase="blueprint")

    bob = await _headers(client, "bob@test.edu")
    for path in ["", "/blueprint", "/plan", "/dossier.pdf", "/validations"]:
        r = await client.get(f"{API}/projects/{theirs.id}{path}", headers=bob)
        assert r.status_code == 404, f"bob could reach carol's project via {path!r}: {r.status_code}"

    carol = await _headers(client, "carol@test.edu")
    assert (await client.get(f"{API}/projects/{theirs.id}", headers=carol)).status_code == 200
    alice = await _headers(client, "alice@test.edu")
    assert (await client.get(f"{API}/projects/{theirs.id}", headers=alice)).status_code == 200


# ─── the review queue: narrow by design ──────────────────

async def test_review_queue_shows_only_what_is_needed_to_review_an_idea(
    client, db_session, alpha_tenant
):
    w = alpha_tenant
    await _speed_up_logins(db_session, w)
    t = w["tenant"]

    needs_review = await _project(db_session, t, w["carol"], "needs-review")
    await _canvas(db_session, t, needs_review, problem="Carol's canvas problem")
    await _project(db_session, t, w["carol"], "later-phase", phase="blueprint")   # not an idea any more
    mine = await _project(db_session, t, w["bob"], "bobs-own")                    # own project
    await _canvas(db_session, t, mine)

    already = await _project(db_session, t, w["dan"], "already-reviewed")
    await _canvas(db_session, t, already)
    db_session.add(PeerValidation(tenant_id=t.id, project_id=already.id,
                                  validator_id=w["bob"].id, phase="idea", comment="I did this one"))
    # dan's other idea already has its three reviews, so it no longer needs more
    full = await _project(db_session, t, w["dan"], "fully-reviewed")
    await _canvas(db_session, t, full)
    eve = User(tenant_id=t.id, email="eve@test.edu", full_name="Eve", hashed_password="x",
               role="student", skill_tier="beginner")
    db_session.add(eve)
    await db_session.flush()
    for reviewer in (w["alice"], w["carol"], eve):
        db_session.add(PeerValidation(tenant_id=t.id, project_id=full.id,
                                      validator_id=reviewer.id, phase="idea", comment="ok"))
    await db_session.flush()

    bob = await _headers(client, "bob@test.edu")
    queue = (await client.get(f"{API}/projects/review-queue", headers=bob)).json()

    assert [q["project_slug"] for q in queue] == ["needs-review"], (
        "only other people's Idea-phase projects that bob hasn't reviewed and that still need "
        "reviews belong here"
    )
    item = queue[0]
    assert set(item) == {"project_id", "project_name", "project_slug", "owner_name",
                         "validation_count", "canvas"}, "the queue must not grow extra fields"
    assert item["canvas"]["problem"] == "Carol's canvas problem"
    assert "private notes" not in str(item), "the project description is not part of a review"


async def test_a_student_can_validate_a_classmate_but_not_themselves(
    client, db_session, alpha_tenant
):
    w = alpha_tenant
    await _speed_up_logins(db_session, w)
    theirs = await _project(db_session, w["tenant"], w["carol"], "carols-idea")
    mine = await _project(db_session, w["tenant"], w["bob"], "bobs-idea")

    bob = await _headers(client, "bob@test.edu")
    ok = await client.post(f"{API}/projects/{theirs.id}/validations", headers=bob,
                           json={"comment": "The problem is specific and real."})
    assert ok.status_code == 201, ok.text
    own = await client.post(f"{API}/projects/{mine.id}/validations", headers=bob,
                            json={"comment": "I think my own idea is great"})
    assert own.status_code == 403, "validating your own idea is refused"


# ─── teachers pushing projects to students ───────────────

async def _lift_project_limit(db, tenant):
    inst = (await db.execute(select(Plan).where(Plan.slug == "institution"))).scalar_one()
    sub = (await db.execute(select(Subscription).where(Subscription.tenant_id == tenant.id))).scalar_one()
    sub.plan_id = inst.id
    await db.flush()


async def test_a_teacher_can_push_a_project_to_a_student_and_only_a_teacher(
    client, db_session, alpha_tenant
):
    w = alpha_tenant
    await _speed_up_logins(db_session, w)
    await _lift_project_limit(db_session, w["tenant"])

    alice = await _headers(client, "alice@test.edu")
    r = await client.post(f"{API}/projects/push", headers=alice, json={
        "student_id": str(w["bob"].id), "name": "Line Following Robot"})
    assert r.status_code == 201, r.text
    assert r.json()["owner_id"] == str(w["bob"].id), "the STUDENT owns it, not the teacher"
    assert r.json()["tier"] == "intermediate", "defaults to the student's own tier"

    bob = await _headers(client, "bob@test.edu")
    assert [p["name"] for p in (await client.get(f"{API}/projects", headers=bob)).json()] == [
        "Line Following Robot"]

    nope = await client.post(f"{API}/projects/push", headers=bob, json={
        "student_id": str(w["carol"].id), "name": "Sneaky Gift"})
    assert nope.status_code == 403

    to_teacher = await client.post(f"{API}/projects/push", headers=alice, json={
        "student_id": str(w["alice"].id), "name": "Not For Teachers"})
    assert to_teacher.status_code == 400
