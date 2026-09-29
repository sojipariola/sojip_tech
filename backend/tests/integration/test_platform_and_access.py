"""
Integration tests — platform administration, institution user management,
and the registration rules that keep both safe.

Shared setup: three institutions.
  hq       the SOJIP home tenant; `pa` is the ONLY platform admin
  school_a invite-only institution (admin, teacher, student)
  school_b open institution (admin, student)
"""
import io

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models.plan import Subscription
from app.models.project import Project
from app.models.tenant import Tenant
from app.models.user import User
from app.services.tenant_admin_service import apply_user_update
from tests.integration._helpers import API, PASSWORD, _login, _user

pytestmark = pytest.mark.integration

# ─── 1. Registration can't be used to become staff ───────

@pytest.mark.parametrize("role", ["teacher", "admin"])
async def test_self_registration_cannot_pick_a_staff_role(client, world, role):
    r = await client.post(f"{API}/auth/register", json={
        "tenant_slug": "school-b", "email": f"sneaky-{role}@x.edu",
        "full_name": "Sneaky Person", "password": PASSWORD, "role": role, "accept_terms": True})
    assert r.status_code == 403, r.text
    assert "administrator" in r.json()["detail"]
    made = (await world.db.execute(select(User).where(User.email == f"sneaky-{role}@x.edu"))).first()
    assert made is None, "a refused registration must not create an account"


@pytest.mark.parametrize("role", ["student", "innovator"])
async def test_self_registration_still_works_for_non_staff_roles(client, world, role):
    r = await client.post(f"{API}/auth/register", json={
        "tenant_slug": "school-b", "email": f"new-{role}@x.edu",
        "full_name": "New Person", "password": PASSWORD, "role": role, "accept_terms": True})
    assert r.status_code == 201, r.text
    await _login(client, "school-b", f"new-{role}@x.edu")


async def test_unknown_role_is_a_400_not_a_403(client, world):
    r = await client.post(f"{API}/auth/register", json={
        "tenant_slug": "school-b", "email": "who@x.edu",
        "full_name": "Who Knows", "password": PASSWORD, "role": "superuser", "accept_terms": True})
    assert r.status_code == 400


async def test_invite_only_institution_refuses_all_self_registration(client, world):
    r = await client.post(f"{API}/auth/register", json={
        "tenant_slug": "school-a", "email": "outsider@x.edu",
        "full_name": "Random Outsider", "password": PASSWORD, "role": "student", "accept_terms": True})
    assert r.status_code == 403
    assert "administrator" in r.json()["detail"].lower()


# ─── 2. Who may use the platform API ─────────────────────

async def test_platform_api_requires_authentication(client, world):
    assert (await client.get(f"{API}/platform/tenants")).status_code == 401


@pytest.mark.parametrize("who", [
    ("school-a", "admin@a.edu"),      # an institution admin is NOT a platform admin
    ("school-a", "teacher@a.edu"),
    ("school-a", "student@a.edu"),
    ("hq", "admin2@hq.edu"),          # admin in the platform's own tenant, still not flagged
])
async def test_platform_api_rejects_everyone_who_is_not_a_platform_admin(client, world, who):
    h = await _login(client, *who)
    for method, url in [("get", "/platform/tenants"),
                        ("post", f"/platform/tenants/{world.a.id}/suspend")]:
        r = await getattr(client, method)(f"{API}{url}", headers=h)
        assert r.status_code == 403, f"{who} got {r.status_code} on {url}"


async def test_the_platform_flag_alone_is_not_enough(client, world):
    """A student account that somehow gets the flag still can't use it."""
    world.a_student.is_platform_admin = True
    await world.db.flush()
    h = await _login(client, "school-a", "student@a.edu")
    assert (await client.get(f"{API}/platform/tenants", headers=h)).status_code == 403


async def test_revoking_the_flag_takes_effect_immediately(client, world):
    h = await _login(client, "hq", "pa@hq.edu")
    assert (await client.get(f"{API}/platform/tenants", headers=h)).status_code == 200
    world.pa.is_platform_admin = False           # same token, no re-login
    await world.db.flush()
    assert (await client.get(f"{API}/platform/tenants", headers=h)).status_code == 403


# ─── 3. What the platform admin sees ─────────────────────

async def test_platform_admin_sees_every_institution_with_plan_size_and_dates(client, world):
    world.db.add(Project(tenant_id=world.a.id, owner_id=world.a_student.id,
                         name="A Secret Idea", slug="a-secret-idea", current_phase="idea"))
    await world.db.flush()

    h = await _login(client, "hq", "pa@hq.edu")
    r = await client.get(f"{API}/platform/tenants", headers=h)
    assert r.status_code == 200, r.text
    rows = {t["slug"]: t for t in r.json()}
    assert {"hq", "school-a", "school-b"} <= set(rows)

    a = rows["school-a"]
    assert a["user_count"] == 3 and a["project_count"] == 1
    assert a["plan_slug"] == "free" and a["subscription_status"] == "active"
    assert a["registration_mode"] == "invite_only" and a["is_active"] is True
    assert a["registered_at"] and a["subscription_started_at"]
    assert a["admin_emails"] == ["admin@a.edu"]


async def test_platform_overview_never_contains_student_work(client, world):
    world.db.add(Project(tenant_id=world.a.id, owner_id=world.a_student.id,
                         name="Confidential Robot Plan", slug="conf-robot", current_phase="idea"))
    await world.db.flush()
    h = await _login(client, "hq", "pa@hq.edu")
    for url in ["/platform/tenants", f"/platform/tenants/{world.a.id}/users"]:
        body = (await client.get(f"{API}{url}", headers=h)).text
        assert "Confidential Robot Plan" not in body and "conf-robot" not in body


# ─── 4. Institution lifecycle ────────────────────────────

async def test_provisioning_creates_a_working_isolated_institution(client, world):
    h = await _login(client, "hq", "pa@hq.edu")
    r = await client.post(f"{API}/platform/tenants", headers=h, json={
        "name": "Gamma Ltd", "slug": "gamma-ltd", "admin_email": "admin@gamma.edu",
        "admin_full_name": "Gamma Admin", "admin_password": "gamma-pass-1", "plan_slug": "pro"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["slug"] == "gamma-ltd" and body["plan_slug"] == "pro"
    assert body["registration_mode"] == "invite_only", "new institutions default to invite-only"
    assert body["user_count"] == 1 and body["admin_emails"] == ["admin@gamma.edu"]

    # its admin can sign in and administers only their own institution
    gh = await _login(client, "gamma-ltd", "admin@gamma.edu", "gamma-pass-1")
    users = (await client.get(f"{API}/admin/users", headers=gh)).json()
    assert [u["email"] for u in users] == ["admin@gamma.edu"]


async def test_provisioning_validates_its_input(client, world):
    h = await _login(client, "hq", "pa@hq.edu")
    base = {"name": "Delta", "slug": "delta", "admin_email": "a@delta.edu",
            "admin_full_name": "Delta Admin", "admin_password": "delta-pass-1"}
    assert (await client.post(f"{API}/platform/tenants", headers=h,
            json={**base, "slug": "school-a"})).status_code == 409         # taken
    for bad in ["Bad Slug", "-lead", "trail-", "x", "UPPER"]:
        assert (await client.post(f"{API}/platform/tenants", headers=h,
                json={**base, "slug": bad})).status_code == 422, bad       # malformed
    assert (await client.post(f"{API}/platform/tenants", headers=h,
            json={**base, "plan_slug": "no-such-plan"})).status_code == 404
    gone = (await world.db.execute(select(Tenant).where(Tenant.slug == "delta"))).first()
    assert gone is None, "a rejected provisioning request must leave nothing behind"


async def test_suspending_an_institution_cuts_off_existing_sessions_at_once(client, world):
    teacher = await _login(client, "school-a", "teacher@a.edu")
    assert (await client.get(f"{API}/projects", headers=teacher)).status_code == 200

    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.post(f"{API}/platform/tenants/{world.a.id}/suspend", headers=pa)
    assert r.status_code == 200 and r.json()["is_active"] is False

    # the SAME token, well within its 24h life, is now refused — with a REASON (403 +
    # code), not a bare 401 that would just bounce them to the login page …
    cut = await client.get(f"{API}/projects", headers=teacher)
    assert cut.status_code == 403 and cut.json()["code"] == "institution_suspended"
    # … and so is a fresh login, with the right password: told why, not "invalid credentials"
    fresh = await client.post(f"{API}/auth/login", json={
        "tenant_slug": "school-a", "email": "teacher@a.edu", "password": PASSWORD})
    assert fresh.status_code == 403 and fresh.json()["code"] == "institution_suspended"
    assert "access_token" not in fresh.text

    await client.post(f"{API}/platform/tenants/{world.a.id}/reactivate", headers=pa)
    assert (await client.get(f"{API}/projects", headers=teacher)).status_code == 200


async def test_a_platform_admin_cannot_suspend_their_own_institution(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.post(f"{API}/platform/tenants/{world.hq.id}/suspend", headers=pa)
    assert r.status_code == 400
    assert (await client.get(f"{API}/platform/tenants", headers=pa)).status_code == 200


async def test_changing_a_plan_keeps_history(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.put(f"{API}/platform/tenants/{world.b.id}/plan", headers=pa,
                         json={"plan_slug": "pro", "note": "upgraded by sales"})
    assert r.status_code == 200 and r.json()["plan_slug"] == "pro"

    subs = (await world.db.execute(
        select(Subscription).where(Subscription.tenant_id == world.b.id)
        .order_by(Subscription.created_at))).scalars().all()
    assert [s.status for s in subs] == ["canceled", "active"]
    assert subs[-1].note == "upgraded by sales"

    again = await client.put(f"{API}/platform/tenants/{world.b.id}/plan", headers=pa,
                             json={"plan_slug": "pro"})
    assert again.status_code == 200
    n = len((await world.db.execute(
        select(Subscription).where(Subscription.tenant_id == world.b.id))).scalars().all())
    assert n == 2, "re-selecting the current plan must not add a subscription"


async def test_platform_admin_can_recover_a_locked_out_institution_admin(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.post(
        f"{API}/platform/tenants/{world.a.id}/users/{world.a_admin.id}/reset-link", headers=pa)
    assert r.status_code == 200 and r.json()["expires_in_minutes"] == 60
    token = r.json()["reset_link"].split("token=")[1]

    done = await client.post(f"{API}/auth/reset-password",
                             json={"token": token, "new_password": "recovered-pass-1"})
    assert done.status_code == 200
    await _login(client, "school-a", "admin@a.edu", "recovered-pass-1")


# ─── 5. An institution's admin managing their own people ─

@pytest.mark.parametrize("who", [("school-a", "teacher@a.edu"), ("school-a", "student@a.edu")])
async def test_only_admins_can_manage_users(client, world, who):
    h = await _login(client, *who)
    assert (await client.get(f"{API}/admin/users", headers=h)).status_code == 403
    assert (await client.post(f"{API}/admin/users", headers=h, json={
        "email": "x@a.edu", "full_name": "Xavier X", "password": PASSWORD})).status_code == 403


async def test_an_admin_sees_only_their_own_institution(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    emails = {u["email"] for u in (await client.get(f"{API}/admin/users", headers=h)).json()}
    assert emails == {"admin@a.edu", "teacher@a.edu", "student@a.edu"}


async def test_an_admin_creates_a_teacher_who_can_then_sign_in(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    r = await client.post(f"{API}/admin/users", headers=h, json={
        "email": "newteacher@a.edu", "full_name": "New Teacher",
        "role": "teacher", "skill_tier": "professional", "password": "teacher-pass-1"})
    assert r.status_code == 201 and r.json()["role"] == "teacher"
    th = await _login(client, "school-a", "newteacher@a.edu", "teacher-pass-1")
    # …and as staff they can see the roster their role entitles them to
    assert (await client.get(f"{API}/users/students", headers=th)).status_code == 200

    dup = await client.post(f"{API}/admin/users", headers=h, json={
        "email": "newteacher@a.edu", "full_name": "Again Person", "password": PASSWORD})
    assert dup.status_code == 409
    bad = await client.post(f"{API}/admin/users", headers=h, json={
        "email": "z@a.edu", "full_name": "Zed Person", "role": "wizard", "password": PASSWORD})
    assert bad.status_code == 400


async def test_an_admin_cannot_touch_another_institutions_users(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    for call in [
        client.patch(f"{API}/admin/users/{world.b_student.id}", headers=h, json={"is_active": False}),
        client.post(f"{API}/admin/users/{world.b_student.id}/reset-link", headers=h),
    ]:
        assert (await call).status_code == 404
    assert world.b_student.is_active is True


async def test_role_changes_take_effect_and_are_validated(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    r = await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=h,
                           json={"role": "teacher", "skill_tier": "advanced"})
    assert r.status_code == 200 and r.json()["role"] == "teacher"
    bad = await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=h,
                             json={"role": "overlord", "accept_terms": True})
    assert bad.status_code == 400


async def test_an_admin_cannot_demote_or_deactivate_themselves(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    for body in [{"role": "student"}, {"is_active": False}]:
        r = await client.patch(f"{API}/admin/users/{world.a_admin.id}", headers=h, json=body)
        assert r.status_code == 400, body
    assert world.a_admin.role == "admin" and world.a_admin.is_active


async def test_an_institution_can_never_be_left_without_an_admin(world):
    """The API can't reach this (the acting admin is always a second admin),
    but the rule is enforced in the service so no future caller can either —
    here, a platform admin from another tenant acting on a one-admin school."""
    with pytest.raises(HTTPException) as e:
        await apply_user_update(world.db, actor=world.pa, target=world.a_admin,
                                role="student", skill_tier=None, is_active=None)
    assert e.value.status_code == 400 and "only active admin" in e.value.detail
    with pytest.raises(HTTPException):
        await apply_user_update(world.db, actor=world.pa, target=world.a_admin,
                                role=None, skill_tier=None, is_active=False)


async def test_deactivating_a_user_locks_them_out_on_their_next_request(client, world):
    student = await _login(client, "school-a", "student@a.edu")
    assert (await client.get(f"{API}/projects", headers=student)).status_code == 200
    admin = await _login(client, "school-a", "admin@a.edu")
    r = await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=admin,
                           json={"is_active": False})
    assert r.status_code == 200
    out = await client.get(f"{API}/projects", headers=student)
    assert out.status_code == 403 and out.json()["code"] == "account_deactivated"


async def test_only_a_platform_admin_can_modify_or_reset_a_platform_admin(client, world):
    h = await _login(client, "hq", "admin2@hq.edu")     # ordinary admin in the SAME tenant
    assert (await client.patch(f"{API}/admin/users/{world.pa.id}", headers=h,
            json={"is_active": False})).status_code == 403
    assert (await client.post(f"{API}/admin/users/{world.pa.id}/reset-link",
            headers=h)).status_code == 403
    assert world.pa.is_active and world.pa.is_platform_admin


async def test_an_admin_can_issue_a_reset_link_for_a_student(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    r = await client.post(f"{API}/admin/users/{world.a_student.id}/reset-link", headers=h)
    assert r.status_code == 200
    token = r.json()["reset_link"].split("token=")[1]
    assert (await client.post(f"{API}/auth/reset-password",
            json={"token": token, "new_password": "fresh-pass-123"})).status_code == 200
    await _login(client, "school-a", "student@a.edu", "fresh-pass-123")


async def test_an_admin_controls_how_people_join_their_institution(client, world):
    h = await _login(client, "school-b", "admin@b.edu")
    assert (await client.patch(f"{API}/admin/settings", headers=h,
            json={"registration_mode": "invite_only"})).json()["registration_mode"] == "invite_only"
    closed = await client.post(f"{API}/auth/register", json={
        "tenant_slug": "school-b", "email": "late@b.edu",
        "full_name": "Late Joiner", "password": PASSWORD, "role": "student", "accept_terms": True})
    assert closed.status_code == 403
    await client.patch(f"{API}/admin/settings", headers=h, json={"registration_mode": "open"})
    reopened = await client.post(f"{API}/auth/register", json={
        "tenant_slug": "school-b", "email": "late@b.edu",
        "full_name": "Late Joiner", "password": PASSWORD, "role": "student", "accept_terms": True})
    assert reopened.status_code == 201
    assert (await client.patch(f"{API}/admin/settings", headers=h,
            json={"registration_mode": "sideways"})).status_code == 400


# ─── 6. The current-user payload ─────────────────────────

def _png():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 90, 58)).save(buf, format="PNG")
    return buf.getvalue()


async def test_me_reports_the_platform_flag_and_avatar_endpoints_keep_it(client, world):
    """The UI decides whether to show the Platform link from this field, so
    it must survive every endpoint that returns the current user."""
    h = await _login(client, "hq", "pa@hq.edu")
    assert (await client.get(f"{API}/auth/me", headers=h)).json()["is_platform_admin"] is True
    plain = await _login(client, "school-a", "admin@a.edu")
    assert (await client.get(f"{API}/auth/me", headers=plain)).json()["is_platform_admin"] is False

    up = await client.post(f"{API}/users/me/avatar", headers=h,
                           files={"file": ("me.png", _png(), "image/png")})
    try:
        assert up.status_code == 200, up.text
        assert up.json()["is_platform_admin"] is True and up.json()["avatar_url"]
    finally:
        rm = await client.delete(f"{API}/users/me/avatar", headers=h)
    assert rm.json()["is_platform_admin"] is True and rm.json()["avatar_url"] is None



async def test_public_institution_list_reveals_only_name_slug_and_join_policy(client, world):
    """Unauthenticated (it powers the login/register pickers): must carry
    how people may join, and nothing about users, plans or counts."""
    r = await client.get(f"{API}/tenants/public")
    assert r.status_code == 200
    rows = {t["slug"]: t for t in r.json()}
    assert set(rows["school-a"]) == {"slug", "name", "registration_mode"}
    assert rows["school-a"]["registration_mode"] == "invite_only"
    assert rows["school-b"]["registration_mode"] == "open"
