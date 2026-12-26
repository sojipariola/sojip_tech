"""
Seed: the SOJIP home tenant, the Gamma institution, and the admin /
staff accounts for the platform and for each institution.

Run AFTER app.utils.seed (needs the plans, and alpha/beta if you want
their admins):
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.seed_platform

Who this creates
  SOJIP tenant  ("sojip", open registration — SOJIP's own workspace and
                 where individual learners sign up directly)
    admin@sojip.com      admin, PLATFORM ADMIN (the only one)
    teacher@sojip.com    teacher of the SOJIP tenant's own learners
    innovator@sojip.com  innovator — the expert/tester account
  Gamma tenant  ("gamma" = Group of Professional Forex Traders, invite-only)
    admin@gamma.co.uk
  Existing institutions
    admin@alpha.edu, admin@beta.io   (created if missing)

Idempotent per item, safe on an existing database. In particular,
admin@sojip.com used to be created inside alpha as a stand-in (there was
no platform admin then); if it's still there and owns no projects, this
MOVES it into the SOJIP tenant instead of creating a second one.

What "platform admin" means: `users.is_platform_admin`. It unlocks the
/platform API (institutions, plans, registration dates, provisioning,
suspension). It is set ONLY here or by direct database change — no API
endpoint can grant it.

Production (ENVIRONMENT=production) creates only the SOJIP tenant and its platform
admin, unless SEED_DEMO_ACCOUNTS=1: the other accounts use addresses at domains we
don't own, so their password-reset emails would go to strangers. Set
PLATFORM_ADMIN_EMAIL to an inbox you read; admin@sojip.com is the development default.

Passwords: set PLATFORM_SEED_PASSWORD to choose one. The built-in default
exists purely for local development and this script REFUSES to use it
when ENVIRONMENT=production. Existing accounts keep their password.
"""
import asyncio
import os

from sqlalchemy import func, select

from app.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.project import Project
from app.models.tenant import REGISTRATION_INVITE_ONLY, REGISTRATION_OPEN, Tenant
from app.models.user import User
from app.services.tenant_admin_service import set_tenant_plan

DEV_DEFAULT_PASSWORD = "Admin123!"

# slug, name, registration_mode, plan slug, note
TENANTS = [
    ("sojip", "SOJIP", REGISTRATION_OPEN, "institution-monthly",
     "SOJIP's own workspace — internal, not billed"),
    ("gamma", "Group of Professional Forex Traders", REGISTRATION_INVITE_ONLY, "free",
     "Provisioned by seed_platform"),
]

# tenant slug, email, full name, role, skill tier, platform admin?
USERS = [
    ("sojip", "admin@sojip.com", "SOJIP Admin", "admin", "expert", True),
    ("sojip", "teacher@sojip.com", "SOJIP Teacher", "teacher", "professional", False),
    ("sojip", "innovator@sojip.com", "SOJIP Innovator", "innovator", "expert", False),
    ("gamma", "admin@gamma.co.uk", "Gamma Admin", "admin", "professional", False),
    ("alpha", "admin@alpha.edu", "Alpha Admin", "admin", "expert", False),
    ("beta", "admin@beta.io", "Beta Admin", "admin", "expert", False),
]


def _admin_email() -> str:
    return (os.environ.get("PLATFORM_ADMIN_EMAIL") or "admin@sojip.com").strip().lower()


def _plan() -> tuple[list, list]:
    """The tenants and users to create: everything in development, the essentials in production."""
    users = [(t, _admin_email() if platform else email, name, role, tier, platform)
             for t, email, name, role, tier, platform in USERS]
    if settings.environment == "production" and os.environ.get("SEED_DEMO_ACCOUNTS") != "1":
        return [t for t in TENANTS if t[0] == "sojip"], [u for u in users if u[5]]
    return TENANTS, users


def _password() -> str:
    pw = os.environ.get("PLATFORM_SEED_PASSWORD") or DEV_DEFAULT_PASSWORD
    if settings.environment == "production" and pw == DEV_DEFAULT_PASSWORD:
        raise SystemExit(
            "Refusing to seed platform accounts with the built-in development password "
            "in production. Set PLATFORM_SEED_PASSWORD to a real one."
        )
    return pw


async def seed_platform() -> None:
    password = _password()
    tenant_plan, user_plan = _plan()

    async with AsyncSessionLocal() as db:
        tenants: dict[str, Tenant] = {
            t.slug: t for t in (await db.execute(select(Tenant))).scalars().all()
        }

        for slug, name, mode, plan_slug, note in tenant_plan:
            if slug in tenants:
                print(f"Tenant '{slug}' already exists — skipping.")
                continue
            tenant = Tenant(name=name, slug=slug, registration_mode=mode)
            db.add(tenant)
            await db.flush()
            try:
                await set_tenant_plan(db, tenant.id, plan_slug, note=note)
            except Exception as e:  # plan missing -> tell them what to run first
                print(f"Created tenant '{slug}' but couldn't assign plan '{plan_slug}' "
                      f"({getattr(e, 'detail', e)}) — run `python -m app.utils.seed` first.")
            tenants[slug] = tenant
            print(f"Created tenant '{slug}' ({mode}, plan {plan_slug})")

        for tenant_slug, email, full_name, role, tier, is_platform in user_plan:
            tenant = tenants.get(tenant_slug)
            if tenant is None:
                print(f"Tenant '{tenant_slug}' not found — skipping {email}.")
                continue

            in_target = (await db.execute(
                select(User).where(User.tenant_id == tenant.id, User.email == email)
            )).scalar_one_or_none()
            if in_target is not None:
                if is_platform and not in_target.is_platform_admin:
                    in_target.is_platform_admin = True
                    print(f"{email} already in '{tenant_slug}' — granted platform admin.")
                else:
                    print(f"{email} already exists in '{tenant_slug}' — skipping.")
                continue

            # Stray copy in another tenant? (the old admin@sojip.com-in-alpha)
            stray = None
            if is_platform:
                stray = (await db.execute(
                    select(User).where(User.email == email, User.tenant_id != tenant.id)
                )).scalars().first()
            if stray is not None:
                owned = (await db.execute(
                    select(func.count()).select_from(Project).where(Project.owner_id == stray.id)
                )).scalar_one()
                if owned:
                    print(f"{email} exists in another institution and owns {owned} project(s) — "
                          "not moving it. Resolve by hand.")
                    continue
                stray.tenant_id = tenant.id
                stray.role = role
                stray.is_platform_admin = True
                print(f"Moved {email} into '{tenant_slug}' as platform admin (password unchanged).")
                continue

            db.add(User(
                tenant_id=tenant.id, email=email, full_name=full_name,
                hashed_password=hash_password(password), role=role, skill_tier=tier,
                is_platform_admin=is_platform,
            ))
            print(f"Created {email} ({role} in '{tenant_slug}'"
                  f"{', PLATFORM ADMIN' if is_platform else ''})")

        await db.commit()

    if password == DEV_DEFAULT_PASSWORD:
        print("\nNOTE: new accounts use the built-in DEVELOPMENT password. "
              "Set PLATFORM_SEED_PASSWORD (and change it) before going live.")


if __name__ == "__main__":
    asyncio.run(seed_platform())
