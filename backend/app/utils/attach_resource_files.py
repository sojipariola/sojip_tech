"""
Attaches real download URLs to the 10 curriculum resources for an
install that already ran app.utils.seed_resources BEFORE the PDFs were
actually hosted — every one of them was seeded with external_url=None,
so students saw the Resource Library listed with no working download
link on any of them.

A fresh install doesn't need this — app.utils.seed_resources now sets
the URL directly.

Run once, any time — idempotent, only touches rows that don't already
have the correct URL:
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.attach_resource_files
"""
import asyncio

from sqlalchemy import select

from app.config import settings
from app.core.database import AsyncSessionLocal
from app.models.resource import Resource

RESOURCE_SLUGS = [
    "how-to-use-sojip",
    "python-and-packaging",
    "web-fundamentals",
    "apis-and-databases",
    "react-and-nextjs",
    "docker-and-orchestration",
    "nodejs-and-cli-tooling",
    "desktop-apps-electron",
    "r-and-data-viz",
    "raspberry-pi-and-deployment",
]


async def attach_resource_files() -> None:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Resource).where(Resource.slug.in_(RESOURCE_SLUGS))
        )
        resources = list(result.scalars().all())

        fixed = 0
        already_correct = 0
        for resource in resources:
            correct_url = f"{settings.api_base_url}/static/resources/{resource.slug}.pdf"
            if resource.external_url == correct_url:
                already_correct += 1
                continue
            resource.external_url = correct_url
            print(f"Linked '{resource.slug}' -> {correct_url}")
            fixed += 1

        if fixed:
            await db.commit()
        print(f"Done: {fixed} resource(s) linked, {already_correct} already correct, "
              f"{len(RESOURCE_SLUGS) - len(resources)} not found (not yet seeded).")


if __name__ == "__main__":
    asyncio.run(attach_resource_files())
