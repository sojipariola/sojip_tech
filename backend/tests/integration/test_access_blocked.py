"""
What people experience when they can't come in.

A student at a suspended institution used to be told "Invalid credentials" — even
with the right password — and, mid-session, silently bounced to the login page.
They must instead be told, clearly, WHY and who to contact, without this turning
into a way for strangers to learn which institutions are suspended.
"""
import pytest
from sqlalchemy import func, select

from app.config import settings
from app.models.audit_event import AuditEvent
from app.models.user import User
from tests.integration._helpers import API, PASSWORD, _login, _user

pytestmark = pytest.mark.integration

LOGIN = f"{API}/auth/login"


async def _try(client, slug, email, password=PASSWORD):
    return await client.post(LOGIN, json={"tenant_slug": slug, "email": email, "password": password})


async def _suspend(client, tenant):
    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.post(f"{API}/platform/tenants/{tenant.id}/suspend", headers=pa)
    assert r.status_code == 200
    return pa


# ─── signing in ──────────────────────────────────────────

async def test_a_wrong_password_never_reveals_that_an_institution_is_suspended(client, world):
    """Otherwise the login form would tell strangers which institutions are suspended."""
    active = await _try(client, "school-b", "student@b.edu", "wrong")
    await _suspend(client, world.a)
    suspended = await _try(client, "school-a", "student@a.edu", "wrong")
    ghost = await _try(client, "school-a", "nobody@a.edu", "anything")
    assert active.status_code == suspended.status_code == ghost.status_code == 401
    assert active.json() == suspended.json() == ghost.json() == {"detail": "Invalid credentials"}


async def test_a_student_with_the_right_password_is_told_their_institution_is_suspended(client, world):
    await _suspend(client, world.a)
    r = await _try(client, "school-a", "student@a.edu")
    assert r.status_code == 403
    body = r.json()
    assert body["code"] == "institution_suspended"
    assert "suspended" in body["detail"] and "hasn't been deleted" in body["detail"]
    assert "administrator" in body["detail"], "a student can't fix this: point them at their administrator"
    assert "access_token" not in r.text


async def test_an_administrator_is_pointed_at_sojip_support_not_at_themselves(client, world):
    await _suspend(client, world.a)
    r = await _try(client, "school-a", "admin@a.edu")
    assert r.status_code == 403 and r.json()["code"] == "institution_suspended"
    assert "SOJIP support" in r.json()["detail"]
    assert "contact your institution's administrator" not in r.json()["detail"]


async def test_the_support_address_is_included_when_one_is_configured(client, world, monkeypatch):
    await _suspend(client, world.a)
    assert (await _try(client, "school-a", "student@a.edu")).json()["support_email"] is None
    monkeypatch.setattr(settings, "support_email", "help@sojip.com")
    assert (await _try(client, "school-a", "student@a.edu")).json()["support_email"] == "help@sojip.com"


async def test_a_deactivated_account_is_told_so_but_only_with_the_right_password(client, world):
    admin = await _login(client, "school-a", "admin@a.edu")
    await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=admin, json={"is_active": False})
    wrong = await _try(client, "school-a", "student@a.edu", "wrong")
    assert wrong.status_code == 401 and wrong.json() == {"detail": "Invalid credentials"}
    right = await _try(client, "school-a", "student@a.edu")
    assert right.status_code == 403 and right.json()["code"] == "account_deactivated"
    assert "deactivated" in right.json()["detail"] and "administrator" in right.json()["detail"]


async def test_a_suspended_institution_takes_precedence_over_a_deactivated_account(client, world):
    admin = await _login(client, "school-a", "admin@a.edu")
    await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=admin, json={"is_active": False})
    await _suspend(client, world.a)
    assert (await _try(client, "school-a", "student@a.edu")).json()["code"] == "institution_suspended"


async def test_blocked_sign_ins_do_not_use_up_the_throttle_so_confused_people_are_not_locked_out(
    client, world, monkeypatch, redis_up
):
    """Someone told 'suspended' will retry. They must keep seeing the explanation, not '429 too many'."""
    monkeypatch.setattr(settings, "login_attempts_per_account_ip", 3)
    await _suspend(client, world.a)
    codes = [(await _try(client, "school-a", "student@a.edu")).status_code for _ in range(8)]
    assert codes == [403] * 8


async def test_a_blocked_sign_in_leaves_no_audit_event_and_issues_nothing(client, world):
    before = (await world.db.execute(select(func.count()).select_from(AuditEvent))).scalar_one()
    await _suspend(client, world.a)          # this one IS an event
    after_suspend = (await world.db.execute(select(func.count()).select_from(AuditEvent))).scalar_one()
    for _ in range(3):
        await _try(client, "school-a", "student@a.edu")
    assert (await world.db.execute(select(func.count()).select_from(AuditEvent))).scalar_one() == after_suspend
    assert after_suspend == before + 1


# ─── already signed in ───────────────────────────────────

async def test_someone_signed_in_when_the_institution_is_suspended_gets_a_reason_on_every_request(client, world):
    student = await _login(client, "school-a", "student@a.edu")
    pa = await _suspend(client, world.a)
    for path in ("/auth/me", "/projects", "/tenants/me"):
        r = await client.get(f"{API}{path}", headers=student)
        assert r.status_code == 403, path
        assert r.json()["code"] == "institution_suspended", path
    await client.post(f"{API}/platform/tenants/{world.a.id}/reactivate", headers=pa)
    assert (await client.get(f"{API}/auth/me", headers=student)).status_code == 200, "reactivation restores it"


async def test_someone_deactivated_mid_session_gets_a_reason_and_can_be_restored(client, world):
    student = await _login(client, "school-a", "student@a.edu")
    admin = await _login(client, "school-a", "admin@a.edu")
    url = f"{API}/admin/users/{world.a_student.id}"
    await client.patch(url, headers=admin, json={"is_active": False})
    r = await client.get(f"{API}/auth/me", headers=student)
    assert r.status_code == 403 and r.json()["code"] == "account_deactivated"
    await client.patch(url, headers=admin, json={"is_active": True})
    assert (await client.get(f"{API}/auth/me", headers=student)).status_code == 200


async def test_a_deleted_account_is_still_just_a_401(client, world):
    """We no longer know who this is, so there's nothing personal to explain."""
    student = await _login(client, "school-a", "student@a.edu")
    await client.request("DELETE", f"{API}/users/me", headers=student, json={"password": PASSWORD})
    r = await client.get(f"{API}/auth/me", headers=student)
    assert r.status_code == 401 and "code" not in r.json()


async def test_the_platform_admins_own_access_is_unaffected(client, world):
    await _suspend(client, world.a)
    assert (await _try(client, "hq", "pa@hq.edu")).status_code == 200


# ─── the frontend must be able to trust `code` ───────────

async def test_ordinary_refusals_carry_no_block_code(client, world):
    """A wrong-password 403 on 'delete my account', or a student hitting an admin route, must NOT
    look like a suspension — the app logs people out on a block code."""
    student = await _login(client, "school-a", "student@a.edu")
    admin_route = await client.get(f"{API}/admin/users", headers=student)
    assert admin_route.status_code == 403 and "code" not in admin_route.json()
    wrong_pw = await client.request("DELETE", f"{API}/users/me", headers=student, json={"password": "nope"})
    assert wrong_pw.status_code == 403 and "code" not in wrong_pw.json()


async def test_the_block_response_has_a_stable_shape(client, world):
    await _suspend(client, world.a)
    body = (await _try(client, "school-a", "student@a.edu")).json()
    assert set(body) == {"detail", "code", "support_email"}


# ─── registering and finding your institution ────────────

async def test_registering_at_a_suspended_institution_is_refused_without_saying_why(client, world):
    await _suspend(client, world.a)
    r = await client.post(f"{API}/auth/register", json={
        "tenant_slug": "school-a", "email": "new@a.edu", "full_name": "New Person",
        "password": PASSWORD, "role": "student", "accept_terms": True})
    assert r.status_code == 403 and "isn't accepting new accounts" in r.json()["detail"]
    assert "suspend" not in r.text.lower(), "a stranger has proved nothing; don't tell them"
    assert (await world.db.execute(select(func.count()).select_from(User).where(User.email == "new@a.edu"))).scalar_one() == 0
    ghost = await client.post(f"{API}/auth/register", json={
        "tenant_slug": "no-such-school", "email": "n@x.edu", "full_name": "New Person",
        "password": PASSWORD, "role": "student", "accept_terms": True})
    assert ghost.status_code == 404


async def test_a_suspended_institution_stays_in_the_login_picker_but_closed_to_sign_ups(client, world):
    """Its students must still be able to FIND it — that's how they get the explanation."""
    world.a.registration_mode = "open"        # start from an institution that IS accepting sign-ups
    await world.db.flush()
    before = {t["slug"]: t for t in (await client.get(f"{API}/tenants/public")).json()}
    assert before["school-a"]["registration_mode"] == "open"
    await _suspend(client, world.a)
    after = {t["slug"]: t for t in (await client.get(f"{API}/tenants/public")).json()}
    assert "school-a" in after
    assert after["school-a"]["registration_mode"] == "invite_only"
    assert set(after["school-a"]) == {"name", "slug", "registration_mode"}, "nothing says it is suspended"


async def test_reactivation_puts_the_institution_back_as_it_was(client, world):
    await _user(world.db, world.a, "late@a.edu", "student")
    pa = await _suspend(client, world.a)
    await client.post(f"{API}/platform/tenants/{world.a.id}/reactivate", headers=pa)
    assert (await _try(client, "school-a", "student@a.edu")).status_code == 200
