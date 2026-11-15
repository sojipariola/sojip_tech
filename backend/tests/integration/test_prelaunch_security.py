"""
Integration tests — the pre-launch security fixes.

  1. GitHub connect: the OAuth `state` must be one we signed for that person.
  2. Deployment health checks never fetch an address inside our own network.
  3. Plans and subscriptions: an institution admin cannot give their own
     institution a paid plan, edit the shared plans, or read another
     institution's subscription.

Uses the three-institution `world` fixture (see conftest.py).
"""
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import select

from app.api.v1.endpoints import github_oauth
from app.config import settings
from app.core import url_safety
from app.core.security import create_access_token
from app.models.plan import Plan, Subscription
from app.models.user import User
from tests.integration._helpers import API, _login

pytestmark = pytest.mark.integration


# ─── 1. GitHub OAuth state ───────────────────────────────

@pytest.fixture
def github_configured(monkeypatch):
    """Pretend GitHub OAuth is set up, and fail loudly if GitHub is ever called."""
    monkeypatch.setattr(settings, "github_client_id", "test-client-id")
    monkeypatch.setattr(settings, "github_client_secret", "test-client-secret")

    class NoNetwork:
        def __init__(self, *a, **k):
            raise AssertionError("the callback contacted GitHub before validating `state`")

    monkeypatch.setattr(github_oauth.httpx, "AsyncClient", NoNetwork)


async def _github_fields(db, user_id):
    row = (await db.execute(
        select(User.github_username, User.github_token_encrypted).where(User.id == user_id)
    )).one()
    return tuple(row)


async def test_start_issues_a_signed_state_not_the_user_id(client, world, github_configured):
    headers = await _login(client, "school-a", "student@a.edu")
    r = await client.get(f"{API}/auth/github/start", headers=headers)
    assert r.status_code == 200, r.text
    url = r.json()["authorize_url"]
    assert str(world.a_student.id) not in url, "the user id must not be usable as the state"

    from urllib.parse import parse_qs, urlsplit
    state = parse_qs(urlsplit(url).query)["state"][0]
    assert github_oauth.read_oauth_state(state) == world.a_student.id


@pytest.mark.parametrize("forge", ["user_id", "garbage", "login_token", "wrong_key", "expired"])
async def test_callback_refuses_a_state_we_did_not_issue(client, world, github_configured, forge):
    victim = world.a_student
    now = datetime.now(UTC)
    state = {
        # What the old code accepted: anyone who knew an id could link THEIR GitHub to it.
        "user_id": str(victim.id),
        "garbage": "not-a-token",
        # A real login token for the victim is still not a state token.
        "login_token": create_access_token(victim.id, victim.tenant_id, "student", "beginner")[0],
        "wrong_key": jwt.encode(
            {"sub": str(victim.id), "purpose": "github_oauth", "exp": now + timedelta(minutes=5)},
            "some-other-secret", algorithm="HS256"),
        "expired": jwt.encode(
            {"sub": str(victim.id), "purpose": "github_oauth", "exp": now - timedelta(minutes=1)},
            settings.secret_key, algorithm=settings.jwt_algorithm),
    }[forge]

    r = await client.get(
        f"{API}/auth/github/callback", params={"code": "attackers-code", "state": state}
    )
    assert r.status_code == 400, r.text
    assert await _github_fields(world.db, victim.id) == (None, None)


async def test_a_state_token_cannot_be_used_to_sign_in(client, world):
    state = github_oauth.create_oauth_state(world.a_student.id)
    r = await client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {state}"})
    assert r.status_code == 401, r.text


# ─── 2. Deployment health check ──────────────────────────

async def _project_id(client, headers):
    r = await client.post(
        f"{API}/projects", headers=headers,
        json={"name": "Health check project", "description": "A project to deploy."},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


@pytest.mark.parametrize("url", [
    "http://localhost:8000/api/v1/health",
    "http://127.0.0.1:6379/",
    "http://169.254.169.254/latest/meta-data/",
    "http://10.0.0.5/",
    "file:///etc/passwd",
])
async def test_health_check_will_not_fetch_internal_addresses(client, world, monkeypatch, url):
    class NoNetwork:
        def __init__(self, *a, **k):
            raise AssertionError(f"the server tried to fetch {url}")

    monkeypatch.setattr(url_safety.httpx, "AsyncClient", NoNetwork)

    headers = await _login(client, "school-a", "student@a.edu")
    project_id = await _project_id(client, headers)
    r = await client.post(
        f"{API}/projects/{project_id}/deployments", headers=headers, json={"url": url}
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "unreachable"
    assert body["health_check_status"] is None
    assert "public" in body["health_check_error"]

    # …and the explicit "check now" button gives the same answer.
    r = await client.post(
        f"{API}/projects/{project_id}/deployments/{body['id']}/health-check", headers=headers
    )
    assert r.status_code == 200, r.text
    assert r.json()["is_healthy"] is False
    assert "public" in r.json()["error"]


# ─── 3. Plans and subscriptions ──────────────────────────

async def _plan_slug_of(db, tenant):
    return (await db.execute(
        select(Plan.slug)
        .join(Subscription, Subscription.plan_id == Plan.id)
        .where(Subscription.tenant_id == tenant.id, Subscription.status == "active")
    )).scalar_one()


@pytest.mark.parametrize("slug", ["pro", "institution"])
async def test_institution_admin_cannot_give_themselves_a_paid_plan(client, world, slug):
    headers = await _login(client, "school-a", "admin@a.edu")
    r = await client.patch(f"{API}/subscriptions/me", headers=headers, json={"plan_slug": slug})
    assert r.status_code == 403, r.text
    assert "SOJIP team" in r.json()["detail"]
    assert await _plan_slug_of(world.db, world.a) == "free"


async def test_institution_admin_cannot_set_a_subscription_status(client, world):
    headers = await _login(client, "school-a", "admin@a.edu")
    r = await client.patch(
        f"{API}/subscriptions/me", headers=headers,
        json={"plan_slug": "free", "status": "trialing"},
    )
    assert r.status_code == 403, r.text


async def test_institution_admin_can_still_move_down_to_free(client, world):
    # The platform team puts school-a on Pro…
    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.put(
        f"{API}/platform/tenants/{world.a.id}/plan", headers=pa, json={"plan_slug": "pro"}
    )
    assert r.status_code == 200, r.text
    assert await _plan_slug_of(world.db, world.a) == "pro"

    # …and its own admin can step back down without asking anyone.
    headers = await _login(client, "school-a", "admin@a.edu")
    r = await client.patch(f"{API}/subscriptions/me", headers=headers, json={"plan_slug": "free"})
    assert r.status_code == 200, r.text
    assert r.json()["plan"]["slug"] == "free"
    assert await _plan_slug_of(world.db, world.a) == "free"


async def test_platform_admin_can_still_change_their_own_plan(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.patch(f"{API}/subscriptions/me", headers=pa, json={"plan_slug": "pro"})
    assert r.status_code == 200, r.text
    assert r.json()["plan"]["slug"] == "pro"


@pytest.mark.parametrize("who", [("school-a", "admin@a.edu"), ("hq", "admin2@hq.edu")])
async def test_only_platform_admins_can_edit_the_shared_plans(client, world, who):
    """Plans are shared by every institution. `admin2@hq.edu` is an admin in
    the platform's own tenant but NOT a platform admin — still refused."""
    headers = await _login(client, *who)
    r = await client.patch(f"{API}/plans/pro", headers=headers, json={"price_cents": 0})
    assert r.status_code == 403, r.text
    price = (await world.db.execute(select(Plan.price_cents).where(Plan.slug == "pro"))).scalar_one()
    assert price == 1900


async def test_platform_admin_can_edit_a_plan(client, world):
    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.patch(f"{API}/plans/pro", headers=pa, json={"description": "Updated copy"})
    assert r.status_code == 200, r.text
    assert r.json()["description"] == "Updated copy"


async def test_institution_admin_cannot_read_another_institutions_subscription(client, world):
    headers = await _login(client, "school-a", "admin@a.edu")
    r = await client.get(f"{API}/subscriptions/tenant/{world.b.id}", headers=headers)
    assert r.status_code == 404, r.text

    # Their own is fine, and the platform admin can read anyone's.
    r = await client.get(f"{API}/subscriptions/tenant/{world.a.id}", headers=headers)
    assert r.status_code == 200, r.text
    pa = await _login(client, "hq", "pa@hq.edu")
    r = await client.get(f"{API}/subscriptions/tenant/{world.b.id}", headers=pa)
    assert r.status_code == 200, r.text
