"""
Seed script: the Resource Library for tenant 'alpha', populated with the
curriculum PDFs built alongside this project — each tagged with the levels
and technologies it covers so students can filter by what they need.

Run AFTER app.utils.seed (needs the 'alpha' tenant and its users):
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.seed_resources

Idempotent: skips if any of these slugs already exist.

The 10 PDFs live in backend/static/resources/, one per slug
(<slug>.pdf), served by the app's own /static mount — no external CDN
or S3 needed for these. external_url is set directly from that.
"""
import asyncio

from sqlalchemy import select

from app.config import settings
from app.core.database import AsyncSessionLocal
from app.models.resource import Resource
from app.models.tenant import Tenant
from app.models.user import User

RESOURCES = [
    {
        "title": "How to Use SOJIP",
        "slug": "how-to-use-sojip",
        "category": "Platform Guide",
        "description": (
            "A complete guide to SOJIP: the seven phases and their real gate "
            "criteria, the Workspace UI, the AI Mentor, peer validation, "
            "Teacher Notes, Phase Rush, scaffolding, deployment, and "
            "maintenance — plus a section written specifically for teachers "
            "running a cohort."
        ),
        "levels": ["basics"],
        "topics": ["SOJIP"],
        "sort_order": 0,
    },
    {
        "title": "Python & Packaging",
        "slug": "python-and-packaging",
        "category": "Backend & Tooling",
        "description": (
            "Python, Poetry, pyproject.toml, ruff, and pytest, taught "
            "together the way they're actually used — from a first script "
            "to a CI-tested, publishable package."
        ),
        "levels": ["basics", "intermediate", "advanced"],
        "topics": ["Python", "Poetry", "pyproject.toml", "ruff", "pytest"],
        "sort_order": 1,
    },
    {
        "title": "Web Fundamentals",
        "slug": "web-fundamentals",
        "category": "Frontend",
        "description": (
            "HTML, CSS, and JavaScript from a static page to a debounced, "
            "accessible, fetch-driven UI."
        ),
        "levels": ["basics", "intermediate", "advanced"],
        "topics": ["HTML", "CSS", "JavaScript"],
        "sort_order": 2,
    },
    {
        "title": "APIs & Databases",
        "slug": "apis-and-databases",
        "category": "Backend & Tooling",
        "description": (
            "FastAPI, Flask, SQL, SQLite, PostgreSQL, and Prisma — from one "
            "endpoint and one table to migrations, async, and tenant-safe "
            "data isolation."
        ),
        "levels": ["basics", "intermediate", "advanced"],
        "topics": ["FastAPI", "Flask", "SQL", "SQLite", "PostgreSQL", "Prisma"],
        "sort_order": 3,
    },
    {
        "title": "React & Next.js",
        "slug": "react-and-nextjs",
        "category": "Frontend",
        "description": (
            "Components, state, and routing — from a button that counts to "
            "a Server/Client Component split with real performance tuning."
        ),
        "levels": ["basics", "intermediate", "advanced"],
        "topics": ["React", "Next.js"],
        "sort_order": 4,
    },
    {
        "title": "Docker & Orchestration",
        "slug": "docker-and-orchestration",
        "category": "Infrastructure",
        "description": (
            "Docker, Kubernetes, and systemd — from a single Dockerfile to "
            "a rolling Kubernetes deployment with liveness probes."
        ),
        "levels": ["basics", "intermediate", "advanced"],
        "topics": ["Docker", "Kubernetes", "Systemd"],
        "sort_order": 5,
    },
    {
        "title": "Node.js & CLI Tooling",
        "slug": "nodejs-and-cli-tooling",
        "category": "Backend & Tooling",
        "description": (
            "Node.js, Commander, Click, and package manifests — from a "
            "script to a distributable, pipeline-friendly command-line tool."
        ),
        "levels": ["basics", "intermediate", "advanced"],
        "topics": ["Node.js", "Commander", "Click", "Manifest"],
        "sort_order": 6,
    },
    {
        "title": "Desktop Apps with Electron",
        "slug": "desktop-apps-electron",
        "category": "Frontend",
        "description": (
            "Ship a web app as a real desktop program — windows, secure "
            "IPC, native menus, and a signed, auto-updating installer."
        ),
        "levels": ["basics", "intermediate", "advanced"],
        "topics": ["Electron"],
        "sort_order": 7,
    },
    {
        "title": "R & Data Visualization",
        "slug": "r-and-data-viz",
        "category": "Data",
        "description": (
            "R, ggplot2, Shiny, and renv — from a data frame to a deployed, "
            "reproducible interactive dashboard."
        ),
        "levels": ["basics", "intermediate", "advanced"],
        "topics": ["R", "ggplot2", "Shiny", "renv"],
        "sort_order": 8,
    },
    {
        "title": "Raspberry Pi & Real Deployment",
        "slug": "raspberry-pi-and-deployment",
        "category": "Infrastructure",
        "description": (
            "From flashing an SD card to a systemd service with a hardware "
            "watchdog and remote, git-based deploys — resilience for a "
            "device with no screen."
        ),
        "levels": ["basics", "intermediate", "advanced"],
        "topics": ["Raspberry Pi OS", "Systemd"],
        "sort_order": 9,
    },
]


async def seed_resources(
    tenant_slug: str = "alpha", author_email: str = "teacher@alpha.edu"
) -> None:
    """The curriculum PDFs for `tenant_slug`, credited to `author_email` if that
    account exists there. Defaults are Alpha Academy's demo teacher."""
    async with AsyncSessionLocal() as db:
        tenant = (
            await db.execute(select(Tenant).where(Tenant.slug == tenant_slug))
        ).scalar_one_or_none()
        if tenant is None:
            print(f"Tenant '{tenant_slug}' not found — run `python -m app.utils.seed` first.")
            return

        teacher = (await db.execute(
            select(User).where(User.tenant_id == tenant.id, User.email == author_email)
        )).scalar_one_or_none()

        slugs = [r["slug"] for r in RESOURCES]
        existing_result = await db.execute(select(Resource.slug).where(
            Resource.tenant_id == tenant.id, Resource.slug.in_(slugs)
        ))
        existing_slugs = {row[0] for row in existing_result.all()}

        created = 0
        skipped = 0
        for spec in RESOURCES:
            if spec["slug"] in existing_slugs:
                skipped += 1
                continue
            db.add(Resource(
                tenant_id=tenant.id,
                created_by=teacher.id if teacher else None,
                title=spec["title"], slug=spec["slug"], description=spec["description"],
                category=spec["category"], resource_type="curriculum_pdf",
                levels=spec["levels"], topics=spec["topics"],
                external_url=f"{settings.api_base_url}/static/resources/{spec['slug']}.pdf",
                is_published=True, sort_order=spec["sort_order"],
            ))
            created += 1
        await db.flush()
        await db.commit()
        print(f"Done: {created} resource(s) created, {skipped} already existed.")


if __name__ == "__main__":
    asyncio.run(seed_resources())
