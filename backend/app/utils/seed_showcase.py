"""
Load every example project and all the teaching content into ONE live
institution, owned by its admin — the showcase for a production install.

    python -m app.utils.seed_showcase --tenant sojip --owner-email admin@example.com

What it adds (each part skips what's already there, so it's safe to re-run):
  * the 2 founding projects, the 10 demonstration projects and the 5 extra
    example projects, all owned by --owner-email
  * the 7 phase teacher notes (published), the curriculum PDFs, the 42
    concept explainers and the 42 bootcamp notes (drafts for teachers to send)

Peer validations must come from people other than the owner, so it also adds
three "Example Reviewer" accounts at --reviewer-domain. They are DEACTIVATED
with a random password nobody knows: they exist only as the authors of the
example reviews and can never sign in.

Unlike app.utils.seed it creates no demo institutions and no usable accounts,
and it removes the made-up GitHub repos and deployment addresses from the
examples (they pointed at accounts and domains we don't own): repos are
cleared and deployments get https://<project>.example.com.
"""
import argparse
import asyncio
import secrets

from sqlalchemy import func, select, update

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.deployment import Deployment
from app.models.project import Project
from app.models.scaffold_job import ScaffoldJob
from app.models.teacher_note import TeacherNote
from app.models.tenant import Tenant
from app.models.user import User
from app.utils.seed import (
    TEACHER_NOTE_SPECS,
    add_phase_teacher_notes,
    build_alpha_robotics,
    build_beta_climate,
)
from app.utils.seed_bootcamp_notes import seed_bootcamp_notes
from app.utils.seed_concept_resources import seed_concept_resources
from app.utils.seed_demo_projects import DEMO_SLUGS, build_demo_projects
from app.utils.seed_more_projects import PROJECT_SLUGS, build_more_projects
from app.utils.seed_resources import seed_resources

FOUNDING_SLUGS = ["alpha-robotics", "beta-climate"]
SHOWCASE_SLUGS = FOUNDING_SLUGS + list(DEMO_SLUGS) + list(PROJECT_SLUGS)

REVIEWERS = [
    ("example-reviewer-1", "Example Reviewer One"),
    ("example-reviewer-2", "Example Reviewer Two"),
    ("example-reviewer-3", "Example Reviewer Three"),
]


async def _ensure_reviewers(db, tenant: Tenant, domain: str) -> list[User]:
    reviewers = []
    for local, name in REVIEWERS:
        email = f"{local}@{domain}"
        user = (await db.execute(
            select(User).where(User.tenant_id == tenant.id, func.lower(User.email) == email)
        )).scalar_one_or_none()
        if user is None:
            user = User(
                tenant_id=tenant.id, email=email, full_name=name,
                hashed_password=hash_password(secrets.token_urlsafe(32)),
                role="student", skill_tier="intermediate", is_active=False,
            )
            db.add(user)
            await db.flush()
        reviewers.append(user)
    return reviewers


async def seed_showcase(tenant_slug: str, owner_email: str, reviewer_domain: str) -> None:
    async with AsyncSessionLocal() as db:
        tenant = (await db.execute(
            select(Tenant).where(Tenant.slug == tenant_slug)
        )).scalar_one_or_none()
        if tenant is None:
            raise SystemExit(f"Tenant '{tenant_slug}' not found.")
        owner = (await db.execute(
            select(User).where(User.tenant_id == tenant.id,
                               func.lower(User.email) == owner_email.lower())
        )).scalar_one_or_none()
        if owner is None:
            raise SystemExit(f"No account {owner_email} in '{tenant_slug}'.")

        reviewers = await _ensure_reviewers(db, tenant, reviewer_domain)

        def validators_for(project_owner):
            return [r for r in reviewers if r.id != project_owner.id]

        existing = set((await db.execute(
            select(Project.slug).where(Project.tenant_id == tenant.id,
                                       Project.slug.in_(SHOWCASE_SLUGS))
        )).scalars().all())

        tid = tenant.id
        if "alpha-robotics" not in existing:
            await build_alpha_robotics(db, tid, owner.id, [reviewers[0].id, reviewers[1].id])
        if "beta-climate" not in existing:
            await build_beta_climate(db, tid, owner.id)
        # The builders cycle through four owners; here every project is the admin's.
        await build_demo_projects(db, tid, [owner] * 4, validators_for, existing)
        await build_more_projects(db, tid, owner.id, tid, owner.id, existing)

        note_titles = set((await db.execute(
            select(TeacherNote.title).where(TeacherNote.tenant_id == tid)
        )).scalars().all())
        if not any(spec["title"] in note_titles for spec in TEACHER_NOTE_SPECS):
            await add_phase_teacher_notes(db, tid, owner.id)
        await db.flush()

        # No links to GitHub accounts or domains we don't own.
        project_ids = select(Project.id).where(Project.tenant_id == tid,
                                               Project.slug.in_(SHOWCASE_SLUGS))
        await db.execute(update(Project).where(Project.id.in_(project_ids))
                         .values(github_repo=None))
        await db.execute(update(ScaffoldJob).where(ScaffoldJob.project_id.in_(project_ids))
                         .values(repo_url=None, repo_full_name=None, preview_url=None))
        deployments = (await db.execute(
            select(Deployment, Project.slug).join(Project, Project.id == Deployment.project_id)
            .where(Project.id.in_(project_ids))
        )).all()
        for dep, slug in deployments:
            if dep.url is not None:
                dep.url = f"https://{slug}.example.com"

        await db.commit()
        count = len((await db.execute(project_ids)).scalars().all())
        print(f"Showcase projects in '{tenant_slug}': {count} of {len(SHOWCASE_SLUGS)} "
              f"({len(SHOWCASE_SLUGS) - len(existing)} added now), owned by {owner_email}.")

    await seed_resources(tenant_slug, owner_email)
    await seed_concept_resources(tenant_slug)
    await seed_bootcamp_notes(tenant_slug)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tenant", required=True, help="institution slug, e.g. sojip")
    parser.add_argument("--owner-email", required=True, help="the admin who owns the examples")
    parser.add_argument("--reviewer-domain", default="sojip.tech",
                        help="domain for the deactivated example reviewer accounts")
    args = parser.parse_args()
    asyncio.run(seed_showcase(args.tenant, args.owner_email, args.reviewer_domain))
