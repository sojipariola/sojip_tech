"""
Integration tests — "Continue with Sojip Skillpath" (single sign-on).

Skillpath is never contacted: its token endpoint is replaced by a fake that
returns whatever each test needs. Redis and Postgres are the real test ones.
"""
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from sqlalchemy import func, select

from app.api.v1.endpoints import skillpath_sso
from app.config import settings
from app.core.security import hash_password
from app.models.tenant import REGISTRATION_INVITE_ONLY, REGISTRATION_OPEN, Tenant
from app.models.user import User
from tests.integration._helpers import API

pytestmark = pytest.mark.integration

COOKIE = "sojip_skillpath_sso"


class _FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data

    def json(self):
        return self._data


@pytest.fixture
def skillpath(monkeypatch):
    """Switch the feature on and stand in for Skillpath's token endpoint."""
    monkeypatch.setattr(settings, "skillpath_sso_url", "https://skillpath.example.test")
    monkeypatch.setattr(settings, "skillpath_client_secret", "test-secret")
    monkeypatch.setattr(settings, "skillpath_sso_tenant", "sso-home")
    fake = {"status": 200, "data": {"sub": "7", "email": "Kim@Example.com",
                                    "email_verified": True, "name": "Kim Lee"}, "calls": []}

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, url, json=None, **k):
            fake["calls"].append((url, json))
            return _FakeResponse(fake["status"], fake["data"])

    monkeypatch.setattr(skillpath_sso.httpx, "AsyncClient", FakeClient)
    return fake


@pytest.fixture
async def home(db_session):
    tenant = Tenant(name="SSO Home", slug="sso-home", tier="institution",
                    registration_mode=REGISTRATION_OPEN)
    db_session.add(tenant)
    await db_session.flush()
    return tenant


async def _start(client, terms=False):
    r = await client.get(f"{API}/auth/skillpath/start", params={"terms": int(terms)},
                         follow_redirects=False)
    assert r.status_code == 302, r.text
    url = urlsplit(r.headers["location"])
    assert url.netloc == "skillpath.example.test" and url.path == "/sso/authorize"
    q = parse_qs(url.query)
    assert q["client_id"] == ["studio"]
    assert q["redirect_uri"] == [f"{settings.api_base_url}/api/v1/auth/skillpath/callback"]
    assert COOKIE in r.cookies
    return q["state"][0], r.cookies[COOKIE]


async def _callback(client, state, nonce, **params):
    client.cookies.set(COOKIE, nonce, path="/api/v1/auth/skillpath")
    r = await client.get(f"{API}/auth/skillpath/callback",
                         params={"code": "from-skillpath", "state": state, **params},
                         follow_redirects=False)
    client.cookies.clear()
    assert r.status_code == 302, r.text
    url = urlsplit(r.headers["location"])
    return url.path, parse_qs(url.query)


async def test_status_reflects_configuration(client, skillpath):
    assert (await client.get(f"{API}/auth/skillpath/status")).json() == {"enabled": True}


async def test_off_without_configuration(client):
    assert (await client.get(f"{API}/auth/skillpath/status")).json() == {"enabled": False}
    r = await client.get(f"{API}/auth/skillpath/start", follow_redirects=False)
    assert r.status_code == 404


async def test_new_person_with_terms_gets_a_student_account_and_a_session(
        client, db_session, skillpath, home):
    state, nonce = await _start(client, terms=True)
    path, q = await _callback(client, state, nonce)
    assert path == "/auth/skillpath" and "code" in q
    # The token endpoint got our secret, the code and the exact redirect URI.
    url, body = skillpath["calls"][0]
    assert url == "https://skillpath.example.test/api/sso/token"
    assert body["client_secret"] == "test-secret" and body["code"] == "from-skillpath"

    r = await client.post(f"{API}/auth/skillpath/exchange", json={"code": q["code"][0]})
    assert r.status_code == 200, r.text
    me = await client.get(f"{API}/auth/me",
                          headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "kim@example.com" and me.json()["role"] == "student"
    user = (await db_session.execute(select(User).where(User.email == "kim@example.com"))).scalar_one()
    assert user.tenant_id == home.id and user.terms_accepted_at is not None
    # The login code works once.
    again = await client.post(f"{API}/auth/skillpath/exchange", json={"code": q["code"][0]})
    assert again.status_code == 400


async def test_new_person_without_terms_is_sent_to_register(client, db_session, skillpath, home):
    state, nonce = await _start(client, terms=False)
    path, q = await _callback(client, state, nonce)
    assert path == "/register" and q["skillpath"] == ["terms"]
    count = (await db_session.execute(
        select(func.count()).select_from(User).where(User.email == "kim@example.com"))).scalar_one()
    assert count == 0


async def test_existing_account_with_that_email_is_linked(client, db_session, skillpath, home):
    db_session.add(User(tenant_id=home.id, email="kim@example.com", full_name="Kim Here",
                        hashed_password=hash_password("whatever-1"), role="innovator",
                        skill_tier="advanced"))
    await db_session.flush()
    state, nonce = await _start(client)  # no terms needed: the account exists
    path, q = await _callback(client, state, nonce)
    assert path == "/auth/skillpath"
    token = (await client.post(f"{API}/auth/skillpath/exchange",
                               json={"code": q["code"][0]})).json()["access_token"]
    me = (await client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})).json()
    assert me["full_name"] == "Kim Here" and me["role"] == "innovator"


@pytest.mark.parametrize("attack", ["no_cookie", "wrong_cookie", "forged_state", "expired_state",
                                    "login_token_as_state"])
async def test_callback_refuses_states_not_started_in_this_browser(
        client, db_session, skillpath, home, attack):
    state, nonce = await _start(client, terms=True)
    now = datetime.now(UTC)
    if attack == "no_cookie":
        nonce = ""
    elif attack == "wrong_cookie":
        nonce = "someone-elses-nonce"
    elif attack == "forged_state":
        state = jwt.encode({"purpose": "skillpath_sso", "nonce": nonce, "terms": True,
                            "exp": now + timedelta(minutes=5)}, "other-key", algorithm="HS256")
    elif attack == "expired_state":
        state = jwt.encode({"purpose": "skillpath_sso", "nonce": nonce, "terms": True,
                            "exp": now - timedelta(minutes=1)},
                           settings.secret_key, algorithm=settings.jwt_algorithm)
    elif attack == "login_token_as_state":
        state = jwt.encode({"sub": "x", "tid": "y", "nonce": nonce,
                            "exp": now + timedelta(minutes=5)},
                           settings.secret_key, algorithm=settings.jwt_algorithm)
    path, q = await _callback(client, state, nonce)
    assert path == "/login" and q["skillpath"] == ["expired"]
    assert skillpath["calls"] == [], "Skillpath must not be contacted for a bad state"


async def test_unconfirmed_email_or_refused_code_never_signs_in(client, db_session, skillpath, home):
    skillpath["data"] = {**skillpath["data"], "email_verified": False}
    state, nonce = await _start(client, terms=True)
    assert (await _callback(client, state, nonce)) == ("/login", {"skillpath": ["failed"]})
    skillpath["status"], skillpath["data"] = 400, {"detail": "invalid_grant"}
    state, nonce = await _start(client, terms=True)
    assert (await _callback(client, state, nonce)) == ("/login", {"skillpath": ["failed"]})
    count = (await db_session.execute(select(func.count()).select_from(User).where(
        func.lower(User.email) == "kim@example.com"))).scalar_one()
    assert count == 0


async def test_cancel_on_skillpath_returns_to_login(client, skillpath, home):
    state, nonce = await _start(client, terms=True)
    client.cookies.set(COOKIE, nonce, path="/api/v1/auth/skillpath")
    r = await client.get(f"{API}/auth/skillpath/callback",
                         params={"error": "access_denied", "state": state}, follow_redirects=False)
    assert urlsplit(r.headers["location"]).path == "/login"
    assert parse_qs(urlsplit(r.headers["location"]).query)["skillpath"] == ["cancelled"]
    assert skillpath["calls"] == []


async def test_invite_only_home_creates_no_accounts(client, db_session, skillpath, home):
    home.registration_mode = REGISTRATION_INVITE_ONLY
    await db_session.flush()
    state, nonce = await _start(client, terms=True)
    assert (await _callback(client, state, nonce)) == ("/login", {"skillpath": ["failed"]})


async def test_deactivated_account_is_blocked(client, db_session, skillpath, home):
    db_session.add(User(tenant_id=home.id, email="kim@example.com", full_name="Kim",
                        hashed_password=hash_password("whatever-1"), role="student",
                        skill_tier="beginner", is_active=False))
    await db_session.flush()
    state, nonce = await _start(client)
    assert (await _callback(client, state, nonce)) == ("/login", {"skillpath": ["blocked"]})
