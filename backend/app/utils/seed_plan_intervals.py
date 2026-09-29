"""
Upgrades an existing SOJIP install's plans from the old single-row-per-
tier scheme (slug="pro", slug="institution", each billed monthly only)
to graded weekly/monthly/annual pricing.

Only needed on an install that seeded its plans BEFORE this change. A
brand new install gets the graded plans directly from app.utils.seed
and doesn't need this script at all.

Run AFTER the plan_group migration:
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.seed_plan_intervals

What it does, per tier (pro, institution):
  - If the old single-interval row (slug="pro") exists and the new
    "pro-monthly" doesn't, renames it in place — same row, same id, so
    every existing Subscription pointing at it stays valid. Nothing
    about a tenant's current billing is disrupted.
  - Creates whichever of the weekly/monthly/annual rows are still
    missing, using the same limits the tier already had.
  - Idempotent: safe to run multiple times, safe to run on an install
    that's already graded (does nothing in that case).
"""
import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.plan import Plan

# (plan_group, weekly_cents, monthly_cents, annual_cents)
GRADING = [
    ("pro", 600, 1900, 18000),
    ("institution", 3000, 9900, 95000),
]


async def seed_plan_intervals() -> None:
    async with AsyncSessionLocal() as db:
        changed = False

        for group, weekly_cents, monthly_cents, annual_cents in GRADING:
            old_single = (
                await db.execute(select(Plan).where(Plan.slug == group))
            ).scalar_one_or_none()

            monthly_slug = f"{group}-monthly"
            existing_monthly = (
                await db.execute(select(Plan).where(Plan.slug == monthly_slug))
            ).scalar_one_or_none()

            if old_single is not None and existing_monthly is None:
                # Rename in place — existing Subscriptions keep pointing
                # at a valid row, just now correctly labeled.
                old_single.slug = monthly_slug
                old_single.plan_group = group
                old_single.billing_interval = "month"
                old_single.price_cents = monthly_cents
                old_single.sort_order = old_single.sort_order or 21
                print(f"Renamed existing '{group}' plan to '{monthly_slug}' "
                      f"(id unchanged, existing subscriptions unaffected)")
                changed = True
                name = old_single.name
                description = old_single.description
                limits = old_single.limits
            elif existing_monthly is not None:
                name = existing_monthly.name
                description = existing_monthly.description
                limits = existing_monthly.limits
            else:
                # Neither the old single row nor a graded monthly row
                # exists — nothing to base weekly/annual on, skip this
                # tier entirely (a fresh install seeds all three itself).
                print(f"No existing '{group}' plan found — skipping "
                      f"(app.utils.seed handles fresh installs directly)")
                continue

            for interval, slug_suffix, cents in [
                ("week", "weekly", weekly_cents),
                ("year", "annual", annual_cents),
            ]:
                slug = f"{group}-{slug_suffix}"
                exists = (
                    await db.execute(select(Plan).where(Plan.slug == slug))
                ).scalar_one_or_none()
                if exists is not None:
                    continue
                db.add(Plan(
                    slug=slug,
                    plan_group=group,
                    name=name,
                    description=description,
                    price_cents=cents,
                    billing_interval=interval,
                    limits=limits,
                    sort_order=20 if slug_suffix == "weekly" else 22,
                ))
                print(f"Created '{slug}'")
                changed = True

        if changed:
            await db.commit()
            print("Done — plans upgraded to graded weekly/monthly/annual pricing.")
        else:
            print("Nothing to do — plans are already graded.")


if __name__ == "__main__":
    asyncio.run(seed_plan_intervals())
