"""
Integration tests — the audit log.

Reuses the three-institution `world` from test_platform_and_access
(hq / school-a invite-only / school-b open; `pa` is the platform admin).
"""
import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, func, select

from app.models.audit_event import SCOPE_INSTITUTION, AuditEvent
from app.models.tenant import Tenant
from app.services.audit_service import record_audit
from tests.integration._helpers import API, _login, _user

pytestmark = pytest.mark.integration


async def _events(db, **where):
    stmt = select(AuditEvent).order_by(AuditEvent.created_at, AuditEvent.action)
    for col, val in where.items():
        stmt = stmt.where(getattr(AuditEvent, col) == val)
    return list((await db.execute(stmt)).scalars().all())


async def _count(db):
    return (await db.execute(select(func.count()).select_from(AuditEvent))).scalar_one()


# ─── every action is recorded, once, with what changed ───

async def test_every_platform_action_is_recorded_with_who_what_and_whom(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")

    r = await client.post(f"{API}/platform/tenants", headers=pa, json={
        "name": "Gamma Ltd", "slug": "gamma-ltd", "admin_email": "boss@gamma.edu",
        "admin_full_name": "Gamma Boss", "admin_password": "gamma-secret-1", "plan_slug": "pro"})
    gamma_id = r.json()["id"]
    await client.patch(f"{API}/platform/tenants/{world.a.id}", headers=pa,
                       json={"registration_mode": "open"})
    await client.post(f"{API}/platform/tenants/{world.a.id}/suspend", headers=pa)
    await client.post(f"{API}/platform/tenants/{world.a.id}/reactivate", headers=pa)
    await client.put(f"{API}/platform/tenants/{world.b.id}/plan", headers=pa,
                     json={"plan_slug": "pro", "note": "upgraded after invoice 42"})
    await client.post(
        f"{API}/platform/tenants/{world.a.id}/users/{world.a_student.id}/reset-link", headers=pa)

    by_action = {e.action: e for e in await _events(world.db, actor_id=world.pa.id)}
    assert set(by_action) == {"tenant.created", "tenant.updated", "tenant.suspended",
                              "tenant.reactivated", "tenant.plan_changed",
                              "user.reset_link_issued"}
    assert all(e.scope == "platform" and e.actor_email == "pa@hq.edu" for e in by_action.values())

    created = by_action["tenant.created"]
    assert str(created.tenant_id) == gamma_id and created.target_label == "Gamma Ltd"
    assert created.detail == {"slug": "gamma-ltd", "plan": "pro", "registration_mode": "invite_only",
                              "first_admin": "boss@gamma.edu"}
    assert by_action["tenant.updated"].detail == {
        "changes": {"registration_mode": {"from": "invite_only", "to": "open"}}}
    assert by_action["tenant.plan_changed"].detail == {
        "from": "free", "to": "pro", "note": "upgraded after invoice 42"}
    assert by_action["tenant.plan_changed"].tenant_id == world.b.id
    link = by_action["user.reset_link_issued"]
    assert (link.target_type, link.target_label, link.tenant_id) == (
        "user", "student@a.edu", world.a.id)


async def test_every_institution_admin_action_is_recorded_with_before_and_after(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    made = await client.post(f"{API}/admin/users", headers=h, json={
        "email": "new@a.edu", "full_name": "New Person", "role": "student", "password": "newpass-123"})
    uid = made.json()["id"]
    await client.patch(f"{API}/admin/users/{uid}", headers=h, json={"role": "teacher"})
    await client.patch(f"{API}/admin/users/{uid}", headers=h, json={"is_active": False})
    await client.post(f"{API}/admin/users/{uid}/reset-link", headers=h)
    await client.patch(f"{API}/admin/settings", headers=h, json={"registration_mode": "open"})

    events = await _events(world.db, actor_id=world.a_admin.id)
    assert sorted(e.action for e in events) == sorted([
        "user.created", "user.updated", "user.updated", "user.reset_link_issued",
        "settings.updated"])
    assert all(e.scope == SCOPE_INSTITUTION and e.tenant_id == world.a.id for e in events)

    updates = [e.detail for e in events if e.action == "user.updated"]
    assert {"changes": {"role": {"from": "student", "to": "teacher"}}} in updates
    assert {"changes": {"is_active": {"from": True, "to": False}}} in updates
    settings = next(e for e in events if e.action == "settings.updated")
    assert settings.detail == {"changes": {"registration_mode": {"from": "invite_only", "to": "open"}}}


async def test_finishing_a_password_reset_is_recorded_so_a_relayed_link_can_be_traced(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    link = (await client.post(f"{API}/admin/users/{world.a_student.id}/reset-link", headers=h)).json()
    token = link["reset_link"].split("token=")[1]
    await client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "brand-new-pw-1"})

    # Scoped to THIS institution: a test must not assume the table is otherwise empty.
    done = [e for e in await _events(world.db, action="user.password_reset_completed")
            if e.tenant_id == world.a.id]
    assert len(done) == 1
    assert (done[0].scope, done[0].actor_email, done[0].target_label) == (
        "self", "student@a.edu", "student@a.edu")
    assert done[0].tenant_id == world.a.id


# ─── what does NOT get recorded ──────────────────────────

async def test_requests_that_change_nothing_are_not_events(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")
    ah = await _login(client, "school-a", "admin@a.edu")
    baseline = await _count(world.db)

    await client.put(f"{API}/platform/tenants/{world.a.id}/plan", headers=pa, json={"plan_slug": "free"})
    await client.patch(f"{API}/platform/tenants/{world.a.id}", headers=pa,
                       json={"registration_mode": "invite_only", "name": world.a.name})
    await client.post(f"{API}/platform/tenants/{world.a.id}/reactivate", headers=pa)   # already active
    await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=ah, json={"role": "student"})
    await client.patch(f"{API}/admin/settings", headers=ah, json={"registration_mode": "invite_only"})

    assert await _count(world.db) == baseline


async def test_refused_and_failed_actions_leave_no_trace(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")
    ah = await _login(client, "school-a", "admin@a.edu")
    sh = await _login(client, "school-a", "student@a.edu")
    baseline = await _count(world.db)

    base = {"name": "Delta", "slug": "delta", "admin_email": "a@delta.edu",
            "admin_full_name": "Delta Admin", "admin_password": "delta-pass-1"}
    attempts = [
        client.post(f"{API}/platform/tenants", headers=pa, json={**base, "slug": "school-a"}),  # 409
        client.post(f"{API}/platform/tenants", headers=pa, json={**base, "plan_slug": "nope"}),  # 404
        client.post(f"{API}/platform/tenants/{world.hq.id}/suspend", headers=pa),                # 400
        client.patch(f"{API}/admin/users/{world.a_admin.id}", headers=ah, json={"role": "student"}),  # 400
        client.patch(f"{API}/admin/users/{world.b_student.id}", headers=ah, json={"is_active": False}),  # 404
        client.patch(f"{API}/admin/users/{world.a_teacher.id}", headers=sh, json={"role": "admin"}),  # 403
        client.post(f"{API}/platform/tenants/{world.a.id}/suspend", headers=sh),                 # 403
    ]
    codes = [(await a).status_code for a in attempts]
    assert codes == [409, 404, 400, 400, 404, 403, 403], codes
    assert await _count(world.db) == baseline


# ─── secrets never reach the log ─────────────────────────

async def test_no_password_token_or_link_is_ever_stored(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")
    ah = await _login(client, "school-a", "admin@a.edu")
    await client.post(f"{API}/platform/tenants", headers=pa, json={
        "name": "Gamma", "slug": "gamma-ltd", "admin_email": "boss@gamma.edu",
        "admin_full_name": "Gamma Boss", "admin_password": "SUPER-SECRET-provisioning-pw"})
    made = await client.post(f"{API}/admin/users", headers=ah, json={
        "email": "n@a.edu", "full_name": "New N", "password": "SUPER-SECRET-user-pw"})
    link = (await client.post(f"{API}/admin/users/{made.json()['id']}/reset-link", headers=ah)).json()
    token = link["reset_link"].split("token=")[1]
    await client.post(f"{API}/auth/reset-password",
                      json={"token": token, "new_password": "SUPER-SECRET-new-pw"})
    # the platform operator's reset-link path is a separate code path — cover it too
    plink = (await client.post(
        f"{API}/platform/tenants/{world.a.id}/users/{world.a_student.id}/reset-link", headers=pa
    )).json()
    platform_token = plink["reset_link"].split("token=")[1]

    dump = json.dumps([
        [str(e.actor_email), e.action, e.target_label, e.detail] for e in await _events(world.db)
    ])
    for secret in ("SUPER-SECRET", token, platform_token, "reset-password", "token=",
                   "hashed_password"):
        assert secret not in dump, f"{secret!r} leaked into the audit log"


# ─── who can read it, and what they see ──────────────────

async def _seed_events(db, tenant, actor, n, scope="institution"):
    """Explicit, distinct timestamps: Postgres now() is the TRANSACTION start,
    and these tests share one transaction."""
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    for i in range(n):
        db.add(AuditEvent(
            created_at=t0 + timedelta(minutes=i), tenant_id=tenant.id, scope=scope,
            actor_id=actor.id, actor_email=actor.email, action=f"seed.event{i}",
            target_type="user", target_label=f"t{i}", detail={}))
    await db.flush()


async def test_platform_audit_is_platform_only_ordered_newest_first_and_pageable(client, world):
    await _seed_events(world.db, world.a, world.a_admin, 5)
    pa = await _login(client, "hq", "pa@hq.edu")

    for who in [("school-a", "admin@a.edu"), ("school-a", "student@a.edu")]:
        assert (await client.get(f"{API}/platform/audit",
                headers=await _login(client, *who))).status_code == 403
    assert (await client.get(f"{API}/platform/audit")).status_code == 401

    rows = (await client.get(f"{API}/platform/audit?tenant_id={world.a.id}", headers=pa)).json()
    assert [r["action"] for r in rows if r["action"].startswith("seed.")] == [
        f"seed.event{i}" for i in (4, 3, 2, 1, 0)], "newest first"
    assert all(r["tenant_name"] == world.a.name for r in rows)

    page1 = (await client.get(f"{API}/platform/audit?tenant_id={world.a.id}&limit=2", headers=pa)).json()
    assert [r["action"] for r in page1] == ["seed.event4", "seed.event3"]
    page2 = (await client.get(
        f"{API}/platform/audit?tenant_id={world.a.id}&limit=2&before={page1[-1]['created_at']}",
        headers=pa)).json()
    assert [r["action"] for r in page2] == ["seed.event2", "seed.event1"]

    assert (await client.get(f"{API}/platform/audit?limit=0", headers=pa)).status_code == 422
    assert (await client.get(f"{API}/platform/audit?limit=201", headers=pa)).status_code == 422


async def test_an_institution_sees_only_its_own_history_and_platform_staff_stay_anonymous(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")
    ah = await _login(client, "school-a", "admin@a.edu")
    bh = await _login(client, "school-b", "admin@b.edu")

    await client.put(f"{API}/platform/tenants/{world.a.id}/plan", headers=pa, json={"plan_slug": "pro"})
    await client.patch(f"{API}/admin/settings", headers=ah, json={"registration_mode": "open"})
    await client.patch(f"{API}/admin/settings", headers=bh, json={"registration_mode": "invite_only"})

    seen = (await client.get(f"{API}/admin/audit", headers=ah)).json()
    assert {e["action"] for e in seen} == {"tenant.plan_changed", "settings.updated"}
    assert all(e["tenant_id"] == str(world.a.id) for e in seen), "school-b's events must not appear"

    plan = next(e for e in seen if e["action"] == "tenant.plan_changed")
    assert plan["actor"] == "SOJIP platform team"
    assert "pa@hq.edu" not in json.dumps(seen), "an institution isn't told which employee acted"
    own = next(e for e in seen if e["action"] == "settings.updated")
    assert own["actor"] == "admin@a.edu"

    for who in [("school-a", "teacher@a.edu"), ("school-a", "student@a.edu")]:
        assert (await client.get(f"{API}/admin/audit", headers=await _login(client, *who))).status_code == 403


# ─── integrity ───────────────────────────────────────────

def test_the_audit_log_exposes_no_way_to_change_or_delete_a_record():
    from app.main import app
    for path, methods in app.openapi()["paths"].items():
        if path.endswith("/audit"):
            assert set(methods) == {"get"}, f"{path} allows {set(methods)}"


async def test_history_outlives_the_institution_and_the_person_who_acted(world):
    ghost = await _user(world.db, world.b, "ghost@b.edu", "admin")
    await record_audit(world.db, actor=ghost, scope="institution", action="user.updated",
                       target_type="user", target_label="someone@b.edu", tenant_id=world.b.id)

    await world.db.execute(delete(Tenant).where(Tenant.id == world.b.id))   # cascades to users
    await world.db.flush()

    kept = (await world.db.execute(
        select(AuditEvent).where(AuditEvent.target_label == "someone@b.edu"))).scalar_one()
    assert kept.tenant_id is None and kept.actor_id is None
    assert kept.actor_email == "ghost@b.edu", "the snapshot still says who it was"
