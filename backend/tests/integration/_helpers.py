"""Shared setup for the integration tests: three institutions and a way to
sign in as any of their people. See the `world` fixture in conftest.py."""
import bcrypt
from sqlalchemy import select

from app.config import settings
from app.models.plan import Plan, Subscription
from app.models.tenant import Tenant
from app.models.user import User

PASSWORD = "password123"
API = "/api/v1"

# Fixture users are pre-hashed at the minimum bcrypt cost: verification cost
# follows the stored hash, so logins in these tests are fast. Production
# hashing (app.core.security.hash_password) is untouched.
_FAST_HASH = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()


# ─── helpers ─────────────────────────────────────────────

async def _tenant(db, slug, mode="open", plan_slug="free"):
    t = Tenant(name=slug.upper(), slug=slug, registration_mode=mode)
    db.add(t)
    await db.flush()
    plan = (await db.execute(select(Plan).where(Plan.slug == plan_slug))).scalar_one()
    db.add(Subscription(tenant_id=t.id, plan_id=plan.id, status="active"))
    await db.flush()
    return t


async def _user(db, tenant, email, role, platform=False, active=True):
    u = User(
        tenant_id=tenant.id, email=email, full_name=email.split("@")[0].title() + " Test",
        hashed_password=_FAST_HASH, role=role, skill_tier="beginner",
        is_platform_admin=platform, is_active=active,
    )
    db.add(u)
    await db.flush()
    return u


async def _login(client, slug, email, password=PASSWORD):
    r = await client.post(
        f"{API}/auth/login", json={"tenant_slug": slug, "email": email, "password": password}
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def use_smtp(monkeypatch, server, *, security="none", username="", password="", timeout=5):
    """Point the app's outgoing mail at a FakeSMTP server for one test."""
    monkeypatch.setattr(settings, "smtp_host", "localhost")
    monkeypatch.setattr(settings, "smtp_port", server.port)
    monkeypatch.setattr(settings, "smtp_security", security)
    monkeypatch.setattr(settings, "smtp_username", username)
    monkeypatch.setattr(settings, "smtp_password", password)
    monkeypatch.setattr(settings, "smtp_from", "SOJIP <no-reply@sojip.com>")
    monkeypatch.setattr(settings, "smtp_timeout_seconds", timeout)
