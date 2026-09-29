"""
Seed script: real student accounts for the Alpha Robotics Club (tenant
'alpha'), each starting their own fresh Idea-phase project.

Run AFTER app.utils.seed (needs the 'alpha' tenant to exist):
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.seed_alpha_robotics_students

Idempotent PER STUDENT, not per batch: every run checks each of the 4
emails individually and creates only the ones missing. Running this
five times in a row, or running it after someone registered one of
these students manually through the UI, is always safe — it never
skips the whole batch just because one email already exists, and it
never creates a duplicate for one that does.

IMPORTANT — credentials: this file contains real plaintext passwords
because it's the mechanism for setting them, exactly like app.utils.seed
already does for the demo teacher/peer accounts. Passwords are hashed
before they ever reach the database. Do not paste this file's contents,
or a printout of these passwords, into anything you publish (a roadmap
doc, a GitHub issue, a slide) — send each student their own password
privately instead (in person, a text, a sealed note), never as a shared
list next to their name and email.

NOTE ON SCOPE: the source suggestion asked for five skill-tier "Groups"
(beginner/intermediate/advanced/professional/expert) that students move
through. SOJIP doesn't have a Cohort/Group model yet — that's tracked as
a real gap, not something this script can fake. What this script *does*
do, using what actually exists today: sets each student's `skill_tier`
on their user record (a real column, already used elsewhere), and gives
each of them one real starter project at the Idea phase — deliberately
left with an EMPTY canvas, not a pre-filled one, since writing their own
Lean Canvas is the actual first assignment, not something to hand them.
"""
import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.project import Project
from app.models.tenant import Tenant
from app.models.user import User

STUDENTS = [
    {
        "first": "Oyeyemi", "last": "Grace",
        "email": "oyemipariola@gmail.com", "password": "Student123",
    },
    {
        "first": "John", "last": "Pipeloluwa",
        "email": "johno04379@gmail.com", "password": "Student123",
    },
    {
        "first": "Joy", "last": "Pamimo",
        "email": "joyomopariola12@gmail.com", "password": "Student123",
    },
    {
        "first": "Jane", "last": "Peseayo",
        "email": "janeomopariola@gmail.com", "password": "Student123",
    },
]


def _slugify(text: str) -> str:
    return "-".join(text.lower().split())


async def seed_alpha_robotics_students() -> None:
    async with AsyncSessionLocal() as db:
        tenant = (
            await db.execute(select(Tenant).where(Tenant.slug == "alpha"))
        ).scalar_one_or_none()
        if tenant is None:
            print("Tenant 'alpha' not found — run `python -m app.utils.seed` first.")
            return

        emails = [s["email"] for s in STUDENTS]
        existing_result = await db.execute(select(User.email).where(User.email.in_(emails)))
        existing_emails = {row[0] for row in existing_result.all()}

        created = 0
        skipped = 0
        for spec in STUDENTS:
            if spec["email"] in existing_emails:
                print(f"{spec['email']} already exists — skipping.")
                skipped += 1
                continue

            full_name = f"{spec['first']} {spec['last']}"
            user = User(
                tenant_id=tenant.id,
                email=spec["email"],
                full_name=full_name,
                hashed_password=hash_password(spec["password"]),
                role="student",
                skill_tier="beginner",
            )
            db.add(user)
            await db.flush()

            project = Project(
                tenant_id=tenant.id,
                owner_id=user.id,
                name=f"{spec['first']}'s First Build",
                slug=f"{_slugify(spec['first'])}-first-build",
                description=(
                    f"{full_name}'s starter project for the Alpha Robotics Club — "
                    "an empty canvas, ready for their own idea."
                ),
                current_phase="idea",
            )
            db.add(project)
            await db.flush()
            print(f"Created {full_name} <{spec['email']}> + project '{project.slug}'")
            created += 1

        await db.commit()
        print(f"Done: {created} student(s) created, {skipped} already existed.")


if __name__ == "__main__":
    asyncio.run(seed_alpha_robotics_students())
