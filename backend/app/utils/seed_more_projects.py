"""
Seed script: a handful more projects for tenants 'alpha' and 'beta' —
smaller in scope than app.utils.seed_demo_projects (Lean Canvas plus at
most one more phase artifact, not the full cascading gate/scaffold/
deployment history), but real, structurally-valid, and aimed squarely
at the actual gap: beta had exactly one project, and it was the only
one at any tier other than beginner anywhere in the seed data.

Run AFTER app.utils.seed (needs the 'alpha' and 'beta' tenants and
their users to exist):
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.seed_more_projects

Idempotent per project, same pattern as every other seed script this
session — only creates whichever of these slugs don't already exist.

Result: alpha gets a second expert-tier project; beta goes from "one
project, one tier" to real coverage across all five (beginner through
expert).
"""
import asyncio
from uuid import uuid4

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.artifact import Artifact
from app.models.project import Project
from app.models.tenant import Tenant
from app.models.user import User

PROJECT_SLUGS = [
    "multi-campus-energy-dashboard",
    "freelance-rate-calculator",
    "podcast-show-notes-generator",
    "async-standup-bot",
    "multi-tenant-newsletter-platform",
]


def lean_canvas(problem, solution, unique_value, unfair_advantage):
    return {
        "problem": problem,
        "solution": solution,
        "unique_value": unique_value,
        "unfair_advantage": unfair_advantage,
    }


async def add_artifact(db, tenant_id, project_id, phase, kind, data):
    db.add(Artifact(
        tenant_id=tenant_id, project_id=project_id, phase=phase, kind=kind,
        data=data, version=1, is_current=True,
    ))


async def seed_more_projects() -> None:
    async with AsyncSessionLocal() as db:
        existing_result = await db.execute(
            select(Project.slug).where(Project.slug.in_(PROJECT_SLUGS))
        )
        existing_slugs = {row[0] for row in existing_result.all()}

        alpha = (
            await db.execute(select(Tenant).where(Tenant.slug == "alpha"))
        ).scalar_one_or_none()
        beta = (await db.execute(select(Tenant).where(Tenant.slug == "beta"))).scalar_one_or_none()
        if alpha is None or beta is None:
            print("Tenant 'alpha' and/or 'beta' not found — run `python -m app.utils.seed` first.")
            return

        alpha_users = (await db.execute(
            select(User).where(User.tenant_id == alpha.id)
        )).scalars().all()
        alpha_by_email = {u.email: u for u in alpha_users}
        peer3 = alpha_by_email.get("peer3@alpha.edu")

        beta_users = (await db.execute(
            select(User).where(User.tenant_id == beta.id)
        )).scalars().all()
        beta_by_email = {u.email: u for u in beta_users}
        innovator = beta_by_email.get("innovator@beta.io")

        if peer3 is None or innovator is None:
            print("Expected alpha/beta users not found — run `python -m app.utils.seed` first.")
            return

        created = 0

        # ═══════════════════════════════════════════════════════════
        # ALPHA — a second expert-tier project, owned by a student
        # (not the teacher) to show the ceiling is reachable by anyone.
        # ═══════════════════════════════════════════════════════════
        if "multi-campus-energy-dashboard" not in existing_slugs:
            p = Project(
                tenant_id=alpha.id, owner_id=peer3.id,
                name="Multi-Campus Energy Dashboard",
                slug="multi-campus-energy-dashboard",
                description="Real-time energy usage across every building on all 3 campuses.",
                current_phase="idea", tier="expert",
            )
            db.add(p)
            await db.flush()
            await add_artifact(db, alpha.id, p.id, "idea", "lean_canvas", lean_canvas(
                problem=(
                    "Facilities teams across the district's 3 campuses each track energy "
                    "usage in a different spreadsheet, so nobody can see which building "
                    "is actually wasting the most — until the bill arrives."
                ),
                solution=(
                    "A single real-time dashboard pulling from each campus's existing "
                    "smart meters, normalized into one comparable view with per-building "
                    "anomaly alerts."
                ),
                unique_value=(
                    "Cross-campus comparison in one place — no facilities team has ever "
                    "been able to see \"building 4 on campus 2 uses 3x building 4 on "
                    "campus 1\" before."
                ),
                unfair_advantage=(
                    "The district's facilities director is a family friend and has "
                    "already agreed to a pilot on real meter data, not synthetic."
                ),
            ))
            print("Created 'multi-campus-energy-dashboard' (alpha, expert)")
            created += 1

        # ═══════════════════════════════════════════════════════════
        # BETA — beginner
        # ═══════════════════════════════════════════════════════════
        if "freelance-rate-calculator" not in existing_slugs:
            p = Project(
                tenant_id=beta.id, owner_id=innovator.id,
                name="Freelance Rate Calculator",
                slug="freelance-rate-calculator",
                description=(
                    "A simple tool turning a freelancer's expenses into an honest hourly rate."
                ),
                current_phase="idea", tier="beginner",
            )
            db.add(p)
            await db.flush()
            await add_artifact(db, beta.id, p.id, "idea", "lean_canvas", lean_canvas(
                problem=(
                    "New freelancers routinely quote hourly rates that don't even cover "
                    "their own expenses, because nobody ever showed them the actual math."
                ),
                solution=(
                    "A one-page calculator: enter monthly expenses, target income, and "
                    "billable hours, get back the real minimum rate you need to charge."
                ),
                unique_value=(
                    "Shows the breakdown, not just a number — so a freelancer understands "
                    "*why* the rate is what it is, not just what to type into an invoice."
                ),
                unfair_advantage=(
                    "The builder is a freelance designer themselves and already has 200+ "
                    "people in a freelancer Discord who've asked for exactly this."
                ),
            ))
            print("Created 'freelance-rate-calculator' (beta, beginner)")
            created += 1

        # ═══════════════════════════════════════════════════════════
        # BETA — intermediate
        # ═══════════════════════════════════════════════════════════
        if "podcast-show-notes-generator" not in existing_slugs:
            p = Project(
                tenant_id=beta.id, owner_id=innovator.id,
                name="Podcast Show-Notes Generator",
                slug="podcast-show-notes-generator",
                description="Turns a raw episode transcript into publish-ready show notes.",
                current_phase="plan", tier="intermediate",
            )
            db.add(p)
            await db.flush()
            await add_artifact(db, beta.id, p.id, "idea", "lean_canvas", lean_canvas(
                problem=(
                    "Independent podcasters spend 1-2 hours per episode writing show "
                    "notes by hand — timestamps, topic summaries, guest links — often "
                    "skipping it entirely because there's no time."
                ),
                solution=(
                    "Upload a transcript, get back a structured show-notes draft: "
                    "timestamped topic breaks, a summary, and pulled-out quotes."
                ),
                unique_value=(
                    "Optimized specifically for show notes' actual structure, not a "
                    "generic summarizer — timestamps and topic breaks are the whole point."
                ),
                unfair_advantage=(
                    "The builder co-hosts a 40k-download podcast and has a year of real "
                    "transcripts to test against before anyone else sees this."
                ),
            ))
            task_ids = [str(uuid4()) for _ in range(4)]
            await add_artifact(db, beta.id, p.id, "plan", "task_graph", {
                "tasks": [
                    {"id": task_ids[0], "name": "Parse transcript into timestamped segments",
                     "description": None, "estimate_days": 2, "dependencies": [],
                     "owner_id": None, "status": "done", "must_have": True},
                    {"id": task_ids[1], "name": "Build topic-break detection",
                     "description": None, "estimate_days": 3, "dependencies": [task_ids[0]],
                     "owner_id": None, "status": "in_progress", "must_have": True},
                    {"id": task_ids[2], "name": "Generate summary + pulled quotes",
                     "description": None, "estimate_days": 2, "dependencies": [task_ids[1]],
                     "owner_id": None, "status": "not_started", "must_have": True},
                    {"id": task_ids[3], "name": "Export to Markdown + plain text",
                     "description": None, "estimate_days": 1, "dependencies": [task_ids[2]],
                     "owner_id": None, "status": "not_started", "must_have": False},
                ],
                "deadline": None, "budget_days": 8,
            })
            print("Created 'podcast-show-notes-generator' (beta, intermediate)")
            created += 1

        # ═══════════════════════════════════════════════════════════
        # BETA — advanced
        # ═══════════════════════════════════════════════════════════
        if "async-standup-bot" not in existing_slugs:
            p = Project(
                tenant_id=beta.id, owner_id=innovator.id,
                name="Async Standup Bot",
                slug="async-standup-bot",
                description=(
                    "Collects daily standups from a distributed team without a live meeting."
                ),
                current_phase="blueprint", tier="advanced",
                github_repo="beta-cohort/async-standup-bot",
            )
            db.add(p)
            await db.flush()
            await add_artifact(db, beta.id, p.id, "idea", "lean_canvas", lean_canvas(
                problem=(
                    "Fully-remote teams spread across time zones can't hold a live daily "
                    "standup without someone joining at 6am or 11pm — so most just skip it."
                ),
                solution=(
                    "A bot that DMs each team member once, at their own local morning, "
                    "collects a 3-question async update, and posts a combined digest."
                ),
                unique_value=(
                    "Every team member's prompt fires at *their* local time, not one "
                    "shared UTC slot — the actual reason live standups fail across zones."
                ),
                unfair_advantage=(
                    "The builder's own 8-person team, spread across 5 time zones, is the "
                    "first real user and has committed to daily usage feedback."
                ),
            ))
            await add_artifact(db, beta.id, p.id, "blueprint", "system_diagram", {
                "nodes": [
                    {"id": "n-bot", "label": "Standup Bot", "kind": "backend",
                     "description": "Scheduled per-user prompts + digest posting.",
                     "tech_stack": ["Node.js"], "position": {"x": 0, "y": 0}},
                    {"id": "n-db", "label": "Responses DB", "kind": "database",
                     "description": None, "tech_stack": ["PostgreSQL"],
                     "position": {"x": 200, "y": 0}},
                    {"id": "n-slack", "label": "Slack", "kind": "external",
                     "description": None, "tech_stack": ["Slack API"],
                     "position": {"x": 0, "y": 150}},
                ],
                "edges": [
                    {"id": "e1", "source": "n-bot", "target": "n-db", "label": None,
                     "kind": "data_flow", "method": None, "path": None,
                     "authenticated": True, "rate_limited": False},
                    {"id": "e2", "source": "n-bot", "target": "n-slack", "label": None,
                     "kind": "api_call", "method": "POST", "path": "/chat.postMessage",
                     "authenticated": True, "rate_limited": True},
                ],
            })
            print("Created 'async-standup-bot' (beta, advanced)")
            created += 1

        # ═══════════════════════════════════════════════════════════
        # BETA — professional
        # ═══════════════════════════════════════════════════════════
        if "multi-tenant-newsletter-platform" not in existing_slugs:
            p = Project(
                tenant_id=beta.id, owner_id=innovator.id,
                name="Multi-Tenant Newsletter Platform",
                slug="multi-tenant-newsletter-platform",
                description=(
                    "Lets independent writers run their own branded newsletter, self-serve."
                ),
                current_phase="development", tier="professional",
                github_repo="beta-cohort/newsletter-platform",
            )
            db.add(p)
            await db.flush()
            await add_artifact(db, beta.id, p.id, "idea", "lean_canvas", lean_canvas(
                problem=(
                    "Independent writers who outgrow a personal email list face a hard "
                    "choice: an expensive all-in-one platform, or stitching together 4 "
                    "separate tools for sending, subscriber management, and billing."
                ),
                solution=(
                    "A self-serve platform where a writer signs up, gets their own "
                    "branded newsletter with subscriber management and paid-tier billing "
                    "built in, without touching infrastructure."
                ),
                unique_value=(
                    "True multi-tenancy from day one — each writer's subscriber list and "
                    "branding is fully isolated, not a shared workspace with permissions."
                ),
                unfair_advantage=(
                    "The builder already runs a 12,000-subscriber newsletter personally "
                    "and will be the platform's own first paying tenant."
                ),
            ))
            task_ids = [str(uuid4()) for _ in range(5)]
            await add_artifact(db, beta.id, p.id, "plan", "task_graph", {
                "tasks": [
                    {"id": task_ids[0], "name": "Design tenant-scoped Postgres schema",
                     "description": None, "estimate_days": 2, "dependencies": [],
                     "owner_id": None, "status": "done", "must_have": True},
                    {"id": task_ids[1], "name": "Build FastAPI subscriber + send endpoints",
                     "description": None, "estimate_days": 4, "dependencies": [task_ids[0]],
                     "owner_id": None, "status": "done", "must_have": True},
                    {"id": task_ids[2], "name": "Build Next.js writer dashboard",
                     "description": None, "estimate_days": 5, "dependencies": [task_ids[1]],
                     "owner_id": None, "status": "in_progress", "must_have": True},
                    {"id": task_ids[3], "name": "Integrate billing for paid tiers",
                     "description": None, "estimate_days": 3, "dependencies": [task_ids[1]],
                     "owner_id": None, "status": "not_started", "must_have": True},
                    {"id": task_ids[4], "name": "Containerize + write deploy docs",
                     "description": None, "estimate_days": 1, "dependencies": [task_ids[2]],
                     "owner_id": None, "status": "not_started", "must_have": False},
                ],
                "deadline": None, "budget_days": 15,
            })
            await add_artifact(db, beta.id, p.id, "blueprint", "system_diagram", {
                "nodes": [
                    {"id": "n-front", "label": "Writer Dashboard", "kind": "frontend",
                     "description": None, "tech_stack": ["Next.js"],
                     "position": {"x": 0, "y": 0}},
                    {"id": "n-api", "label": "Newsletter API", "kind": "backend",
                     "description": None, "tech_stack": ["FastAPI"],
                     "position": {"x": 200, "y": 0}},
                    {"id": "n-db", "label": "Tenant-Scoped DB", "kind": "database",
                     "description": None, "tech_stack": ["PostgreSQL"],
                     "position": {"x": 400, "y": 0}},
                ],
                "edges": [
                    {"id": "e1", "source": "n-front", "target": "n-api", "label": None,
                     "kind": "api_call", "method": "POST", "path": "/subscribers",
                     "authenticated": True, "rate_limited": True},
                    {"id": "e2", "source": "n-api", "target": "n-db", "label": None,
                     "kind": "data_flow", "method": None, "path": None,
                     "authenticated": True, "rate_limited": False},
                ],
            })
            print("Created 'multi-tenant-newsletter-platform' (beta, professional)")
            created += 1

        if created:
            await db.commit()
        print(f"Done: {created} project(s) created, {len(existing_slugs)} already existed.")


if __name__ == "__main__":
    asyncio.run(seed_more_projects())
