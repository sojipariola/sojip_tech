"""
Fixes `tier` on projects that were created before the Project.tier field
existed — app.utils.seed's two tenant-founding projects (Alpha Robotics
Club, Beta Climate Dashboard) and app.utils.seed_demo_projects' 10 alpha
demo projects. Every one of them silently defaulted to "beginner"
instead of reflecting their actual complexity or their owner's actual
skill_tier, since none of those Project(...) calls set tier explicitly
at the time they were written.

A fresh install doesn't need this — both seed scripts now set the right
tier directly.

Run once, any time — idempotent, only touches rows that don't already
have the correct tier:
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.fix_project_tiers
"""
import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.project import Project

# slug -> correct tier, matching the same complexity mapping now baked
# into app.utils.seed_demo_projects and app.utils.seed
CORRECT_TIERS = {
    # from app.utils.seed — the two tenant-founding projects
    "alpha-robotics": "professional",  # matches owner alice's skill_tier
    "beta-climate": "expert",          # matches owner bob's skill_tier
    # from app.utils.seed_demo_projects — the 10 alpha demo projects
    "bike-share-tracker": "beginner",
    "homework-deadline-cli": "beginner",
    "climate-data-explorer": "intermediate",
    "offline-recipe-box": "intermediate",
    "study-group-matcher": "advanced",
    "campus-events-aggregator": "advanced",
    "personal-finance-dashboard": "advanced",
    "ticket-queue-platform": "professional",
    "dorm-sensor-network": "professional",
    "oss-contribution-tracker": "expert",
}


async def fix_project_tiers() -> None:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Project).where(Project.slug.in_(CORRECT_TIERS.keys()))
        )
        projects = list(result.scalars().all())

        fixed = 0
        already_correct = 0
        for project in projects:
            correct = CORRECT_TIERS[project.slug]
            if project.tier == correct:
                already_correct += 1
                continue
            old_tier = project.tier
            project.tier = correct
            print(f"Fixed '{project.slug}': {old_tier} -> {correct}")
            fixed += 1

        if fixed:
            await db.commit()
        print(f"Done: {fixed} project(s) fixed, {already_correct} already correct, "
              f"{len(CORRECT_TIERS) - len(projects)} not found (not yet seeded).")


if __name__ == "__main__":
    asyncio.run(fix_project_tiers())
