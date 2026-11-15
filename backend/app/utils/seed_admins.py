"""
Seed script: the institution admins for alpha and beta.

Run AFTER app.utils.seed (needs the 'alpha' and 'beta' tenants to exist):
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.seed_admins

Idempotent per account: each of the 3 is checked and created
independently, same pattern as seed_alpha_robotics_students.py — never
skips the whole batch just because one already exists.

NOTE: admin@sojip.com is no longer created here. It used to be housed in
alpha as a stand-in because there was no platform admin; it now lives in
the SOJIP tenant as the platform admin — see app.utils.seed_platform,
which also moves an existing stand-in copy across.

Passwords: same pattern as every other seed script this session — real
plaintext here because it's the mechanism for setting them, hashed
before they ever reach the database. Don't publish this file's output;
share each password with its actual owner privately.
"""
import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.tenant import Tenant
from app.models.user import User

SEED_PASSWORD = "Admin123!"


class DemoSeedInProduction(RuntimeError):
    """This script creates accounts with a password that is published in the repo."""


def _refuse_in_production() -> None:
    # Same rule as seed_platform: a known password must never reach a live
    # database. On the real server, create institution admins from the
    # platform console (or seed_platform with PLATFORM_SEED_PASSWORD).
    from app.config import settings

    if settings.environment == "production":
        raise DemoSeedInProduction(
            "seed_admins creates demo accounts with a built-in password and "
            "must not run with ENVIRONMENT=production."
        )

ADMINS = [
    {
        "email": "admin@alpha.edu", "full_name": "Alpha Admin",
        "tenant_slug": "alpha",
    },
    {
        "email": "admin@beta.io", "full_name": "Beta Admin",
        "tenant_slug": "beta",
    },
]


async def seed_admins() -> None:
    _refuse_in_production()
    async with AsyncSessionLocal() as db:
        tenants_result = await db.execute(
            select(Tenant).where(Tenant.slug.in_({a["tenant_slug"] for a in ADMINS}))
        )
        tenants_by_slug = {t.slug: t for t in tenants_result.scalars().all()}

        emails = [a["email"] for a in ADMINS]
        existing_result = await db.execute(select(User.email).where(User.email.in_(emails)))
        existing_emails = {row[0] for row in existing_result.all()}

        created = 0
        skipped = 0
        for spec in ADMINS:
            if spec["email"] in existing_emails:
                print(f"{spec['email']} already exists — skipping.")
                skipped += 1
                continue

            tenant = tenants_by_slug.get(spec["tenant_slug"])
            if tenant is None:
                print(f"Tenant '{spec['tenant_slug']}' not found for {spec['email']} — "
                      "run `python -m app.utils.seed` first. Skipping.")
                continue

            db.add(User(
                tenant_id=tenant.id,
                email=spec["email"],
                full_name=spec["full_name"],
                hashed_password=hash_password(SEED_PASSWORD),
                role="admin",
                skill_tier="expert",
            ))
            print(f"Created {spec['full_name']} <{spec['email']}> "
                  f"(tenant: {spec['tenant_slug']})")
            created += 1

        if created:
            await db.commit()
        print(f"Done: {created} admin(s) created, {skipped} already existed.")


if __name__ == "__main__":
    asyncio.run(seed_admins())
