"""
The subscription plans — and the ONLY seed a real deployment needs.

    python -m app.utils.seed_plans

Creates any plan that doesn't exist yet (matched by slug). It never edits or
deletes an existing plan, so it is safe to run on every deploy and can't
clobber prices you've adjusted.

This is deliberately separate from `app.utils.seed`, which also creates demo
institutions, students and projects that must NOT exist in production. That
seed uses PLAN_DEFINITIONS from here, so the two can't drift apart.

Free has no interval variants — it's free forever, so there's nothing to bill
weekly/monthly/annually. Pro and Institution each get three interval-priced
rows sharing a plan_group, so the pricing page can show one card per tier with
a toggle rather than nine separate cards.
"""
import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.plan import PLAN_FREE, PLAN_INSTITUTION, PLAN_PRO, Plan

FREE_LIMITS = {
    "projects": 1,
    "ai_calls_per_day": 20,
    "deployments": 1,
    "games": True,
    "teacher_notes": False,
    "peer_validations": 3,
}
PRO_LIMITS = {
    "projects": 10,
    "ai_calls_per_day": 200,
    "deployments": 5,
    "games": True,
    "teacher_notes": True,
    "peer_validations": 3,
}
INSTITUTION_LIMITS = {
    "projects": None,       # unlimited
    "ai_calls_per_day": 2000,
    "deployments": None,    # unlimited
    "games": True,
    "teacher_notes": True,
    "peer_validations": 3,
}

_PRO_DESC = "For serious makers who ship every week."
_INSTITUTION_DESC = "For schools and companies running cohorts."

PLAN_DEFINITIONS: list[dict] = [
    dict(slug=PLAN_FREE, plan_group=PLAN_FREE, name="Free",
         description="For individual students exploring SOJIP.",
         price_cents=0, billing_interval="month", limits=FREE_LIMITS, sort_order=10),
    # Pro — for individuals.
    dict(slug="pro-weekly", plan_group=PLAN_PRO, name="Pro", description=_PRO_DESC,
         price_cents=600, billing_interval="week", limits=PRO_LIMITS, sort_order=20),
    dict(slug="pro-monthly", plan_group=PLAN_PRO, name="Pro", description=_PRO_DESC,
         price_cents=1900, billing_interval="month", limits=PRO_LIMITS, sort_order=21),
    dict(slug="pro-annual", plan_group=PLAN_PRO, name="Pro", description=_PRO_DESC,
         price_cents=18000,  # ~$15/mo equivalent — 2+ months free vs. monthly
         billing_interval="year", limits=PRO_LIMITS, sort_order=22),
    # Institution — for schools and companies running cohorts.
    dict(slug="institution-weekly", plan_group=PLAN_INSTITUTION, name="Institution",
         description=_INSTITUTION_DESC, price_cents=3000, billing_interval="week",
         limits=INSTITUTION_LIMITS, sort_order=30),
    dict(slug="institution-monthly", plan_group=PLAN_INSTITUTION, name="Institution",
         description=_INSTITUTION_DESC, price_cents=9900, billing_interval="month",
         limits=INSTITUTION_LIMITS, sort_order=31),
    dict(slug="institution-annual", plan_group=PLAN_INSTITUTION, name="Institution",
         description=_INSTITUTION_DESC,
         price_cents=95000,  # ~$79/mo equivalent — 2+ months free vs. monthly
         billing_interval="year", limits=INSTITUTION_LIMITS, sort_order=32),
]


async def seed_plans() -> None:
    async with AsyncSessionLocal() as db:
        existing = set((await db.execute(select(Plan.slug))).scalars().all())
        created = 0
        for definition in PLAN_DEFINITIONS:
            if definition["slug"] in existing:
                print(f"Plan '{definition['slug']}' already exists — leaving it as is.")
                continue
            db.add(Plan(**definition))
            created += 1
            print(f"Created plan '{definition['slug']}'")
        await db.commit()
    print(f"Done: {created} plan(s) created, {len(PLAN_DEFINITIONS) - created} already existed.")


if __name__ == "__main__":
    asyncio.run(seed_plans())
