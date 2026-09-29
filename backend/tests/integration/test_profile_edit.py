"""
Integration tests — correcting your own details.

The name is straightforward. The EMAIL is the sensitive one: it is both the
sign-in and where reset links go, so changing it must not be a shortcut to
taking over an account. These tests are mostly attempts to abuse it.
"""
import json
import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models.audit_event import AuditEvent
from app.models.email_change_token import EmailChangeToken
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.services.password_reset import issue_reset_link
from tests.integration._helpers import API, PASSWORD, _login, _user
from tests.integration._helpers import use_smtp as use

pytestmark = pytest.mark.integration

CHANGE = f"{API}/users/me/email-change"
CONFIRM = f"{API}/auth/confirm-email-change"


async def _login_status(client, email, password=PASSWORD, slug="school-a"):
    return (await client.post(f"{API}/auth/login", json={
        "tenant_slug": slug, "email": email, "password": password})).status_code


def _token_from(mail) -> str:
    return re.search(r"token=([\w-]+)", mail.message.get_body(("plain",)).get_content()).group(1)


async def _ask(client, headers, new_email, password=PASSWORD):
    return await client.post(CHANGE, headers=headers,
                             json={"new_email": new_email, "password": password})


# ─── your name ───────────────────────────────────────────

async def test_a_person_can_correct_their_own_name_and_only_their_own(client, world):
    h = await _login(client, "school-a", "student@a.edu")
    r = await client.patch(f"{API}/users/me", headers=h, json={"full_name": "  Sam   Q.\n Student "})
    assert r.status_code == 200 and r.json()["full_name"] == "Sam Q. Student", "tidied to one line"
    assert (await client.get(f"{API}/auth/me", headers=h)).json()["full_name"] == "Sam Q. Student"
    other = (await world.db.execute(select(User).where(User.email == "teacher@a.edu"))).scalar_one()
    assert other.full_name == "Teacher Test", "nobody else's name moved"


@pytest.mark.parametrize("bad", ["", " ", "   ", "x", "y" * 256])
async def test_names_that_are_empty_or_absurd_are_refused(client, world, bad):
    h = await _login(client, "school-a", "student@a.edu")
    assert (await client.patch(f"{API}/users/me", headers=h, json={"full_name": bad})).status_code == 422
    assert world.a_student.full_name == "Student Test"


async def test_the_profile_endpoint_cannot_be_used_to_change_role_or_email(client, world):
    """Mass-assignment: extra fields in the body must be ignored, never applied."""
    h = await _login(client, "school-a", "student@a.edu")
    r = await client.patch(f"{API}/users/me", headers=h, json={
        "full_name": "Sam Student", "role": "admin", "email": "hijack@evil.edu",
        "is_platform_admin": True, "is_active": True, "tenant_id": str(world.b.id)})
    assert r.status_code == 200
    row = (await world.db.execute(select(User).where(User.id == world.a_student.id))).scalar_one()
    assert (row.role, row.email, row.is_platform_admin, row.tenant_id) == (
        "student", "student@a.edu", False, world.a.id)


async def test_a_name_change_is_recorded_without_recording_the_names(client, world):
    h = await _login(client, "school-a", "student@a.edu")
    await client.patch(f"{API}/users/me", headers=h, json={"full_name": "Brand New Name"})
    await client.patch(f"{API}/users/me", headers=h, json={"full_name": "Brand New Name"})   # no-op
    events = (await world.db.execute(
        select(AuditEvent).where(AuditEvent.action == "user.profile_updated",
                                 AuditEvent.target_id == world.a_student.id))).scalars().all()
    assert len(events) == 1, "a request that changes nothing isn't an event"
    assert events[0].detail == {"changed": ["full_name"]}
    assert "Brand New Name" not in json.dumps([events[0].detail, events[0].target_label])
    assert "Student Test" not in json.dumps(events[0].detail)


async def test_editing_the_profile_needs_a_login(client, world):
    assert (await client.patch(f"{API}/users/me", json={"full_name": "No One"})).status_code == 401


# ─── changing your email: the happy path, end to end ─────

async def test_changing_email_needs_a_link_sent_to_the_new_address_and_tells_the_old_one(
    client, world, smtp, monkeypatch
):
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")

    r = await _ask(client, h, "sam.new@a.edu")
    assert r.status_code == 200 and "stays the same until you follow the link" in r.json()["message"]
    assert [m.message["To"] for m in server.delivered] == ["sam.new@a.edu"], "only the NEW address is written to"
    asked = server.delivered[0]
    assert "/confirm-email?token=" in asked.message.get_body(("plain",)).get_content()

    # nothing has changed yet
    assert await _login_status(client, "student@a.edu") == 200
    assert await _login_status(client, "sam.new@a.edu") == 401

    done = await client.post(CONFIRM, json={"token": _token_from(asked)})
    assert done.status_code == 200 and "updated" in done.json()["message"]
    assert await _login_status(client, "sam.new@a.edu") == 200
    assert await _login_status(client, "student@a.edu") == 401

    notice = server.delivered[1].message
    assert notice["To"] == "student@a.edu", "the OLD address is told"
    body = notice.get_body(("plain",)).get_content()
    assert "s***@a.edu" in body, "and sees the new address only in masked form"
    assert "sam.new@a.edu" not in body
    assert "your institution's administrator" in body

    event = (await world.db.execute(
        select(AuditEvent).where(AuditEvent.action == "user.email_changed",
                                 AuditEvent.target_id == world.a_student.id))).scalar_one()
    assert event.scope == "self" and event.detail == {"changed": ["email"]}
    assert "student@a.edu" not in json.dumps(event.detail)


async def test_the_notice_names_a_support_address_when_one_is_configured(
    client, world, smtp, monkeypatch
):
    from app.config import settings
    server = await smtp()
    use(monkeypatch, server)
    monkeypatch.setattr(settings, "support_email", "help@sojip.com")
    h = await _login(client, "school-a", "student@a.edu")
    await _ask(client, h, "sam.new@a.edu")
    await client.post(CONFIRM, json={"token": _token_from(server.delivered[0])})
    assert "contact help@sojip.com" in server.delivered[1].message.get_body(("plain",)).get_content()


async def test_a_link_works_once_and_only_once(client, world, smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")
    await _ask(client, h, "sam.new@a.edu")
    token = _token_from(server.delivered[0])
    assert (await client.post(CONFIRM, json={"token": token})).status_code == 200
    again = await client.post(CONFIRM, json={"token": token})
    assert again.status_code == 400 and "invalid or has expired" in again.json()["detail"]


# ─── changing your email: the ways it must NOT work ──────

async def test_a_wrong_password_changes_nothing_and_sends_nothing(client, world, smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")
    r = await _ask(client, h, "sam.new@a.edu", password="not-my-password")
    assert r.status_code == 403
    assert server.delivered == []
    assert (await world.db.execute(select(EmailChangeToken).where(
        EmailChangeToken.user_id == world.a_student.id))).first() is None


async def test_guessing_the_password_through_this_form_is_limited(client, world, redis_up):
    h = await _login(client, "school-a", "student@a.edu")
    codes = [(await _ask(client, h, "x@a.edu", password="nope")).status_code for _ in range(8)]
    assert codes == [403] * 8
    assert (await _ask(client, h, "x@a.edu", password=PASSWORD)).status_code == 429, \
        "even the RIGHT password is refused once guessing has been noticed"


async def test_an_address_that_is_taken_gets_the_same_answer_and_no_email(
    client, world, smtp, monkeypatch
):
    """Otherwise this form would tell you who has an account."""
    await _user(world.db, world.a, "taken@a.edu", "student")
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")

    free = await _ask(client, h, "free@a.edu")
    for taken in ("taken@a.edu", "TAKEN@A.EDU", "student@a.edu"):     # exists / other case / your own
        r = await _ask(client, h, taken)
        assert r.status_code == 200 and r.json() == free.json(), f"{taken} was distinguishable"
    assert [m.message["To"] for m in server.delivered] == ["free@a.edu"]
    assert len((await world.db.execute(select(EmailChangeToken).where(
        EmailChangeToken.user_id == world.a_student.id))).scalars().all()) == 1


async def test_the_same_address_may_exist_in_another_institution(client, world, smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")
    await _ask(client, h, "student@b.edu")                            # belongs to someone at school-b
    assert [m.message["To"] for m in server.delivered] == ["student@b.edu"]


async def test_an_invalid_or_expired_link_is_refused(client, world, smtp, monkeypatch):
    assert (await client.post(CONFIRM, json={"token": "definitely-not-a-real-token"})).status_code == 400
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")
    await _ask(client, h, "sam.new@a.edu")
    row = (await world.db.execute(select(EmailChangeToken).where(
        EmailChangeToken.user_id == world.a_student.id))).scalar_one()
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    await world.db.flush()
    assert (await client.post(CONFIRM, json={"token": _token_from(server.delivered[0])})).status_code == 400
    assert await _login_status(client, "student@a.edu") == 200, "still the old address"


async def test_someone_taking_the_address_in_the_meantime_blocks_the_change(
    client, world, smtp, monkeypatch
):
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")
    await _ask(client, h, "wanted@a.edu")
    await _user(world.db, world.a, "wanted@a.edu", "student")       # ...taken before the link is used
    r = await client.post(CONFIRM, json={"token": _token_from(server.delivered[0])})
    assert r.status_code == 409
    assert await _login_status(client, "student@a.edu") == 200


async def test_only_the_latest_request_is_live(client, world, smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")
    await _ask(client, h, "first@a.edu")
    await _ask(client, h, "second@a.edu")
    first, second = _token_from(server.delivered[0]), _token_from(server.delivered[1])
    assert (await client.post(CONFIRM, json={"token": first})).status_code == 400
    assert (await client.post(CONFIRM, json={"token": second})).status_code == 200
    assert await _login_status(client, "second@a.edu") == 200


async def test_changing_email_kills_every_older_reset_link(client, world, smtp, monkeypatch):
    """A reset link already sitting in the OLD mailbox must not work afterwards."""
    server = await smtp()
    use(monkeypatch, server)
    old_link = await issue_reset_link(world.db, world.a_student)
    old_token = old_link.split("token=")[1]
    h = await _login(client, "school-a", "student@a.edu")
    await _ask(client, h, "sam.new@a.edu")
    await client.post(CONFIRM, json={"token": _token_from(server.delivered[0])})
    r = await client.post(f"{API}/auth/reset-password", json={"token": old_token, "new_password": "hijacked-1"})
    assert r.status_code == 400
    assert (await world.db.execute(select(PasswordResetToken).where(
        PasswordResetToken.user_id == world.a_student.id,
        PasswordResetToken.used_at.is_(None)))).first() is None


async def test_a_deactivated_account_cannot_complete_a_change(client, world, smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")
    await _ask(client, h, "sam.new@a.edu")
    world.a_student.is_active = False
    await world.db.flush()
    assert (await client.post(CONFIRM, json={"token": _token_from(server.delivered[0])})).status_code == 400


async def test_the_confirmation_endpoint_cannot_be_hammered(client, world, redis_up):
    codes = [(await client.post(CONFIRM, json={"token": f"guess-{i:04d}-xxxxxxxx"})).status_code
             for i in range(21)]
    assert codes[:20] == [400] * 20 and codes[20] == 429


async def test_a_mail_outage_does_not_break_the_confirmation(client, world, smtp, monkeypatch):
    server = await smtp()
    use(monkeypatch, server)
    h = await _login(client, "school-a", "student@a.edu")
    await _ask(client, h, "sam.new@a.edu")
    token = _token_from(server.delivered[0])
    await server.stop()                                    # the notice to the old address will fail
    assert (await client.post(CONFIRM, json={"token": token})).status_code == 200
    assert await _login_status(client, "sam.new@a.edu") == 200


# ─── an institution's admin correcting someone ───────────

async def test_an_admin_can_fix_a_persons_name_and_email(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    r = await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=h,
                           json={"full_name": "  Samuel   Student ", "email": "samuel@a.edu"})
    assert r.status_code == 200
    assert (r.json()["full_name"], r.json()["email"]) == ("Samuel Student", "samuel@a.edu")
    assert await _login_status(client, "samuel@a.edu") == 200
    event = (await world.db.execute(
        select(AuditEvent).where(AuditEvent.action == "user.profile_edited",
                                 AuditEvent.target_id == world.a_student.id))).scalar_one()
    assert event.scope == "institution" and event.detail == {"fields": ["full_name", "email"]}
    assert "Samuel" not in json.dumps(event.detail) and "samuel@a.edu" not in json.dumps(event.detail)


async def test_the_admin_route_refuses_a_taken_email_in_any_case_and_bad_names(client, world):
    await _user(world.db, world.a, "taken@a.edu", "student")
    h = await _login(client, "school-a", "admin@a.edu")
    url = f"{API}/admin/users/{world.a_student.id}"
    for email in ("taken@a.edu", "TAKEN@a.edu"):
        assert (await client.patch(url, headers=h, json={"email": email})).status_code == 409
    assert (await client.patch(url, headers=h, json={"full_name": "  "})).status_code == 422
    assert world.a_student.email == "student@a.edu" and world.a_student.full_name == "Student Test"


async def test_correcting_someones_details_is_an_admin_only_own_institution_power(client, world):
    for who in [("school-a", "teacher@a.edu"), ("school-a", "student@a.edu")]:
        h = await _login(client, *who)
        assert (await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=h,
                                   json={"full_name": "Hacked Name"})).status_code == 403
    other = await _login(client, "school-b", "admin@b.edu")
    assert (await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=other,
                               json={"email": "x@evil.edu"})).status_code == 404
    assert world.a_student.full_name == "Student Test"


async def test_an_ordinary_admin_cannot_edit_a_platform_admin(client, world):
    h = await _login(client, "hq", "admin2@hq.edu")
    r = await client.patch(f"{API}/admin/users/{world.pa.id}", headers=h,
                           json={"email": "takeover@evil.edu", "full_name": "Not The Boss"})
    assert r.status_code == 403
    assert (world.pa.email, world.pa.full_name) == ("pa@hq.edu", "Pa Test")


async def test_an_admin_changing_an_email_kills_reset_links_sent_to_the_old_one(client, world):
    old_link = await issue_reset_link(world.db, world.a_student)
    h = await _login(client, "school-a", "admin@a.edu")
    await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=h, json={"email": "new@a.edu"})
    r = await client.post(f"{API}/auth/reset-password",
                          json={"token": old_link.split("token=")[1], "new_password": "hijacked-1"})
    assert r.status_code == 400


async def test_a_request_that_changes_nothing_is_not_recorded(client, world):
    h = await _login(client, "school-a", "admin@a.edu")
    r = await client.patch(f"{API}/admin/users/{world.a_student.id}", headers=h,
                           json={"full_name": "Student Test", "email": "student@a.edu"})
    assert r.status_code == 200
    assert (await world.db.execute(select(AuditEvent).where(
        AuditEvent.action == "user.profile_edited",
        AuditEvent.target_id == world.a_student.id))).first() is None
