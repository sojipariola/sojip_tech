"""
Adds the 42 concept-explanation topics (see app/data/concepts.json) as
Resource Library entries, one per topic, including a new "Data Science"
category (12 topics) alongside the existing Frontend / Backend & Tooling
/ Testing / Mobile / Infrastructure groups.

Unlike the curriculum PDFs in seed_resources.py, these link to a real
in-app explanation page (external_url is a relative path like
"/concepts/py-numpy", not an external PDF) — the Resource Library card
takes you to genuine structured content, not just a download.

Idempotent and per-tenant, same convention as seed_bootcamp_notes.py:
    python -m app.utils.seed_concept_resources --tenant alpha
"""
import argparse
import asyncio
import json
from pathlib import Path

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.resource import Resource
from app.models.tenant import Tenant
from app.models.user import User

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "concepts.json"


async def seed_concept_resources(tenant_slug: str) -> None:
    concepts = json.loads(DATA_PATH.read_text())

    async with AsyncSessionLocal() as db:
        tenant = (
            await db.execute(select(Tenant).where(Tenant.slug == tenant_slug))
        ).scalar_one_or_none()
        if tenant is None:
            print(f"Tenant '{tenant_slug}' not found — check the slug and try again.")
            return

        teacher = (await db.execute(
            select(User).where(User.tenant_id == tenant.id, User.role == "teacher")
        )).scalars().first()

        slugs = [c["slug"] for c in concepts]
        existing_result = await db.execute(
            select(Resource.slug).where(
                Resource.tenant_id == tenant.id, Resource.slug.in_(slugs)
            )
        )
        existing_slugs = {row[0] for row in existing_result.all()}

        created = 0
        skipped = 0
        for i, c in enumerate(concepts):
            if c["slug"] in existing_slugs:
                skipped += 1
                continue
            db.add(Resource(
                tenant_id=tenant.id,
                created_by=teacher.id if teacher else None,
                title=c["title"],
                slug=c["slug"],
                description=c["tagline"],
                category=c["category"],
                resource_type="concept_guide",
                levels=["basics", "intermediate"],
                topics=[c["language"]],
                external_url=f"/concepts/{c['slug']}",
                # Unlike Teacher Notes, the Resource Library has no
                # draft/publish editor UI today — every resource is just
                # visible in the catalog, filterable by category. These
                # follow that same always-visible convention rather than
                # importing Teacher Notes' opt-in-per-topic reasoning,
                # which would make them permanently invisible with no way
                # for a teacher to turn them on.
                is_published=True,
                sort_order=100 + i,
            ))
            created += 1
        await db.flush()
        await db.commit()
        print(
            f"Done: {created} concept resource(s) created, "
            f"{skipped} already existed for '{tenant_slug}'."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tenant", required=True, help="Tenant slug to seed into (e.g. 'alpha')"
    )
    args = parser.parse_args()
    asyncio.run(seed_concept_resources(args.tenant))
