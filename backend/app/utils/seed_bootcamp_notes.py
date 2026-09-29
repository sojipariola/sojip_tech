"""
Seed script: imports the 42-topic JS/Python bootcamp curriculum
(one Teacher Note per tech topic — "JavaScript + React", "Python +
Django", etc.) for a given tenant.

Each note lands on the Development phase (`phase="development"`),
tagged with a `topic` slug ("js-react", "py-django", ...) so a
teacher can filter to just the topics their class is using. Notes
import as UNPUBLISHED DRAFTS: a teacher must explicitly push (publish)
the ones relevant to their students — the whole point is that
students are never shown all 42 at once, only the ones a teacher
actually assigned.

Run AFTER app.utils.seed (needs the target tenant and its users):
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.seed_bootcamp_notes --tenant alpha

Idempotent: skips any (tenant, topic) pair that's already been
imported, so it's safe to re-run (e.g. after adding new topics).
"""
import argparse
import asyncio
import json
from pathlib import Path

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.teacher_note import TeacherNote
from app.models.tenant import Tenant
from app.models.user import User

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "bootcamp_teacher_notes.json"


async def seed_bootcamp_notes(tenant_slug: str) -> None:
    notes = json.loads(DATA_PATH.read_text())

    async with AsyncSessionLocal() as db:
        tenant = (
            await db.execute(select(Tenant).where(Tenant.slug == tenant_slug))
        ).scalar_one_or_none()
        if tenant is None:
            print(f"Tenant '{tenant_slug}' not found — check the slug and try again.")
            return

        # Attribute imported notes to a teacher account if this tenant has
        # one; otherwise they're authored by nobody in particular (fine —
        # author_id is nullable) but still fully editable by any teacher.
        teacher = (await db.execute(
            select(User).where(User.tenant_id == tenant.id, User.role == "teacher")
        )).scalars().first()

        existing_result = await db.execute(
            select(TeacherNote.topic).where(
                TeacherNote.tenant_id == tenant.id,
                TeacherNote.topic.in_([n["topic"] for n in notes]),
            )
        )
        existing_topics = {row[0] for row in existing_result.all()}

        created = 0
        skipped = 0
        for spec in notes:
            if spec["topic"] in existing_topics:
                skipped += 1
                continue
            db.add(TeacherNote(
                tenant_id=tenant.id,
                phase=spec["phase"],
                topic=spec["topic"],
                author_id=teacher.id if teacher else None,
                title=spec["title"],
                body=spec["body"],
                links=spec["links"],
                is_published=False,  # draft until a teacher pushes it
                pdf_downloadable=True,
            ))
            created += 1
        await db.flush()
        await db.commit()
        print(
            f"Done: {created} note(s) imported as drafts, "
            f"{skipped} already existed for '{tenant_slug}'."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tenant", required=True, help="Tenant slug to import notes into (e.g. 'alpha')"
    )
    args = parser.parse_args()
    asyncio.run(seed_bootcamp_notes(args.tenant))
