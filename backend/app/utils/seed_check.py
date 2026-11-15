"""
Sanity-check a freshly seeded database. Run at the end of `make seed-all`:

    python -m app.utils.seed_check

Exits non-zero (and says why) if the seed left the app in a state that looks
fine in the database but is broken for people using it. Each check here exists
because that exact thing once happened.
"""
import asyncio
import sys

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.models.resource import Resource
from app.models.teacher_note import TeacherNote


async def main() -> int:
    problems: list[str] = []
    async with AsyncSessionLocal() as db:
        # Publishing a note does not make it visible; it must also be SENT. A
        # seed that publishes without sending leaves notes nobody can see.
        unsent = (await db.execute(
            select(func.count()).select_from(TeacherNote).where(
                TeacherNote.is_published.is_(True), TeacherNote.sent_at.is_(None)
            )
        )).scalar_one()
        if unsent:
            problems.append(
                f"{unsent} published Teacher Note(s) were never sent, so no student or "
                "teacher can see them (seed with sent_at set)."
            )

        # A published Resource Library card with no link is a dead card.
        unlinked = (await db.execute(
            select(func.count()).select_from(Resource).where(
                Resource.is_published.is_(True), Resource.external_url.is_(None)
            )
        )).scalar_one()
        if unlinked:
            problems.append(f"{unlinked} published Resource card(s) have no link.")

    if problems:
        print("Seed check FAILED:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("Seed check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
