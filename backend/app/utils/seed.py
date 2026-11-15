"""
Seed script: creates two tenants, users, projects, and peer validations.

Run: docker compose -f docker-compose.dev.yml exec backend python -m app.utils.seed

Demo credentials (all use password "password123"):
  Alpha tenant: teacher@alpha.edu (teacher, professional)
  Alpha tenant: peer1@alpha.edu   (student, intermediate)
  Alpha tenant: peer2@alpha.edu   (student, intermediate)
  Alpha tenant: peer3@alpha.edu   (student, intermediate)
  Beta tenant:  innovator@beta.io (innovator, expert)
"""

import asyncio
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.artifact import Artifact
from app.models.plan import (
    PLAN_FREE,
    Plan,
    Subscription,
)
from app.models.project import Project
from app.models.teacher_note import TeacherNote
from app.models.tenant import Tenant
from app.models.user import User
from app.models.validation import PeerValidation
from app.utils.seed_plans import PLAN_DEFINITIONS

SEED_PASSWORD = "password123"


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(Tenant).limit(1))
        if existing.scalar_one_or_none() is not None:
            print("Database already seeded. Skipping.")
            return

        # ─── Tenant A: Alpha Academy ─────────────────────
        tenant_a = Tenant(name="Alpha Academy", slug="alpha", tier="institution")
        db.add(tenant_a)
        await db.flush()

        alice = User(
            tenant_id=tenant_a.id,
            email="teacher@alpha.edu",
            full_name="Alice Teacher",
            hashed_password=hash_password(SEED_PASSWORD),
            role="teacher",
            skill_tier="professional",
        )
        db.add(alice)
        await db.flush()

        peers = []
        for i, name in enumerate(["Peer One", "Peer Two", "Peer Three"], start=1):
            peer = User(
                tenant_id=tenant_a.id,
                email=f"peer{i}@alpha.edu",
                full_name=name,
                hashed_password=hash_password(SEED_PASSWORD),
                role="student",
                skill_tier="intermediate",
            )
            db.add(peer)
            peers.append(peer)
        await db.flush()

        project_a = Project(
            tenant_id=tenant_a.id,
            owner_id=alice.id,
            name="Alpha Robotics Club",
            slug="alpha-robotics",
            description="Autonomous drone project for state competition",
            current_phase="idea",
            tier="professional",  # matches alice's own skill_tier
        )
        db.add(project_a)
        await db.flush()

        # The Lean Canvas lives in an Artifact, not on the Project row.
        db.add(Artifact(
            tenant_id=tenant_a.id,
            project_id=project_a.id,
            phase="idea",
            kind="lean_canvas",
            data={
                "problem": (
                    "High school students in rural districts have no access "
                    "to hands-on robotics experience because their schools "
                    "can't afford lab equipment."
                ),
                "solution": (
                    "An after-school drone building program using open-source "
                    "hardware kits costing under $150 per student."
                ),
                "unique_value": (
                    "Curriculum is designed by students who built drones "
                    "themselves, not textbook authors."
                ),
                "unfair_advantage": (
                    "Partnership with the state community college gives us "
                    "free access to their fabrication lab on weekends."
                ),
            },
            version=1,
            is_current=True,
        ))
        await db.flush()

        # Two peer validations (one short of the 3-required gate)
        db.add(PeerValidation(
            tenant_id=tenant_a.id,
            project_id=project_a.id,
            validator_id=peers[0].id,
            comment="The rural access angle is specific. Worth pursuing.",
            phase="idea",
        ))
        db.add(PeerValidation(
            tenant_id=tenant_a.id,
            project_id=project_a.id,
            validator_id=peers[1].id,
            comment="Love the student-designed curriculum angle.",
            phase="idea",
        ))

        # ─── Tenant B: Beta Institute ────────────────────
        tenant_b = Tenant(name="Beta Institute", slug="beta", tier="free")
        db.add(tenant_b)
        await db.flush()

        bob = User(
            tenant_id=tenant_b.id,
            email="innovator@beta.io",
            full_name="Bob Innovator",
            hashed_password=hash_password(SEED_PASSWORD),
            role="innovator",
            skill_tier="expert",
        )
        db.add(bob)
        await db.flush()

        project_b = Project(
            tenant_id=tenant_b.id,
            owner_id=bob.id,
            name="Beta Climate Dashboard",
            slug="beta-climate",
            description="Real-time climate data visualization for schools",
            current_phase="blueprint",
            tier="expert",  # matches bob's own skill_tier
        )
        db.add(project_b)
        await db.flush()

        # A starter system diagram so the Blueprint phase has something to show.
        db.add(Artifact(
            tenant_id=tenant_b.id,
            project_id=project_b.id,
            phase="blueprint",
            kind="system_diagram",
            data={
                "nodes": [
                    {
                        "id": "n-frontend",
                        "label": "Dashboard",
                        "kind": "frontend",
                        "description": "Climate dashboard for schools.",
                        "tech_stack": ["Next.js"],
                        "position": {"x": 100, "y": 100},
                    },
                    {
                        "id": "n-backend",
                        "label": "API",
                        "kind": "backend",
                        "description": "Serves climate data.",
                        "tech_stack": ["FastAPI"],
                        "position": {"x": 100, "y": 260},
                    },
                    {
                        "id": "n-db",
                        "label": "Climate DB",
                        "kind": "database",
                        "description": "Historical climate readings.",
                        "tech_stack": ["PostgreSQL"],
                        "position": {"x": 100, "y": 420},
                    },
                ],
                "edges": [
                    {
                        "id": "e-1",
                        "source": "n-frontend",
                        "target": "n-backend",
                        "label": None,
                        "kind": "api_call",
                        "method": "GET",
                        "path": "/api/climate",
                        "authenticated": True,
                        "rate_limited": False,
                    },
                    {
                        "id": "e-2",
                        "source": "n-backend",
                        "target": "n-db",
                        "label": None,
                        "kind": "data_flow",
                        "method": None,
                        "path": None,
                        "authenticated": True,
                        "rate_limited": False,
                    },
                ],
            },
            version=1,
            is_current=True,
        ))


        # ─── Teacher Notes (one per phase) ─────────────────
        #
        # Alpha Academy ships with a full set of teacher notes so
        # students see the feature immediately. Each note is a
        # complete piece of guidance: intro, do/don't list, links.
        teacher_note_specs = [
            {
                "phase": "idea",
                "title": "Write a Problem that names one person",
                "body": (
                    "The single biggest mistake students make in the Idea phase is "
                    "writing a problem for an abstract audience. \"Students need better "
                    "tools\" is not a problem — it is a category.\n\n"
                    "A strong problem names:\n"
                    "  • WHO specifically has it (not \"students\" — which students?)\n"
                    "  • WHERE they have it (which school, which neighbourhood, which app?)\n"
                    "  • WHY it costs them something (time, money, dignity)\n\n"
                    "Try this test before you move on. Read your Problem statement aloud. "
                    "If you can imagine five different startups claiming the same sentence, "
                    "it's not narrow enough.\n\n"
                    "Example that fails: \"People waste time cooking.\"\n"
                    "Example that passes: \"Graduate students cooking for the first time "
                    "burn dinner twice a week because they only know two recipes.\"\n\n"
                    "Same category. Different problem. The second one can be built for.\n\n"
                    "Checklist before you request a gate check:\n"
                    "  ☐ All four Lean Canvas fields — Problem, Solution, Unique Value, "
                    "Unfair Advantage — have a real answer of at least a couple of "
                    "sentences. A field under ~10 characters is treated as empty and "
                    "blocks the gate outright.\n"
                    "  ☐ At least 3 peers have validated this canvas. Ask classmates who "
                    "haven't seen your idea yet — a validation from someone who already "
                    "knows what you're building isn't a real test of it.\n"
                    "  ☐ If the AI Mentor left a follow-up question on your last check, "
                    "you've actually answered it in the canvas — not just resubmitted "
                    "the same text hoping it passes this time.\n"
                    "  ☐ If this project runs under a strict gate policy, the canvas is "
                    "locked before you request review.\n\n"
                    "Common mistake to watch for as a teacher: a student who passes all "
                    "four fields but describes a solution, not a problem, in the Problem "
                    "field. Read that field back to them and ask \"what does the user "
                    "experience *before* they've heard of your solution?\""
                ),
                "links": [
                    {
                        "label": "The Mom Test — Rob Fitzpatrick",
                        "url": "https://www.momtestbook.com/",
                        "kind": "docs",
                    },
                    {
                        "label": "How to talk to users — Y Combinator",
                        "url": "https://www.ycombinator.com/library/6g-how-to-talk-to-users",
                        "kind": "video",
                    },
                    {
                        "label": "Lean Canvas — Ash Maurya",
                        "url": "https://leanstack.com/lean-canvas",
                        "kind": "tool",
                    },
                    {
                        "label": "Running Lean (sample chapters)",
                        "url": "https://leanstack.com/running-lean",
                        "kind": "docs",
                    },
                ],
            },
            {
                "phase": "plan",
                "title": "Your first timeline is always wrong — that's fine",
                "body": (
                    "Nobody gets their first Plan right. The point of the Plan phase is "
                    "to surface the assumptions you didn't know you were making.\n\n"
                    "Three habits that separate plans that survive contact with reality "
                    "from plans that don't:\n\n"
                    "  1. Add a task for every deliverable that isn't code. Docs, tests, "
                    "deployment, user research — these are work. If they aren't on the "
                    "plan, they'll eat time you didn't schedule.\n\n"
                    "  2. Estimate in days, not weeks. A 2-week task is really 10 hidden "
                    "subtasks. Break it down until no task is longer than 5 days.\n\n"
                    "  3. Assume your first estimate is half. Beginner teams "
                    "systematically underestimate by ~50%. If your plan says 8 weeks, "
                    "put 12 in the budget. If you finish early, you get a bonus — if you "
                    "finish late, you've failed publicly.\n\n"
                    "The critical path is the shortest honest answer to \"when can we ship?\" "
                    "Everything else is slack.\n\n"
                    "Checklist before you request a gate check:\n"
                    "  ☐ Every task has an estimate. An un-estimated task can't be placed "
                    "on the critical path — the calculator has nothing to add.\n"
                    "  ☐ Dependencies only point at tasks that actually exist in the "
                    "graph. A dependency on a deleted or renamed task is a broken graph, "
                    "not a warning.\n"
                    "  ☐ No cycles. If task A depends on B and B depends on A "
                    "(even indirectly, through C), the critical-path calculation cannot "
                    "run at all — it isn't a soft failure, it's a hard error.\n"
                    "  ☐ You can point at the single longest chain of dependent tasks and "
                    "say, out loud, why it's the thing that decides your ship date.\n\n"
                    "Common mistake to watch for as a teacher: students who add every "
                    "dependency they can think of \"to be safe.\" Over-linked graphs "
                    "produce a critical path that's technically correct but useless for "
                    "decision-making — ask them to justify each dependency arrow, not just "
                    "each task."
                ),
                "links": [
                    {
                        "label": "Shape Up — Basecamp (free online)",
                        "url": "https://basecamp.com/shapeup",
                        "kind": "docs",
                    },
                    {
                        "label": "Estimation is a skill — YouTube",
                        "url": "https://www.youtube.com/results?search_query=software+estimation+skills",
                        "kind": "video",
                    },
                    {
                        "label": "Critical Path Method — explainer",
                        "url": "https://www.youtube.com/results?search_query=critical+path+method+explained",
                        "kind": "video",
                    },
                ],
            },
            {
                "phase": "blueprint",
                "title": "Draw the boring diagram first",
                "body": (
                    "Every system diagram should answer three questions before it "
                    "answers any others:\n\n"
                    "  1. What talks to what?\n"
                    "  2. Where does data live?\n"
                    "  3. Where does a user's request enter and leave the system?\n\n"
                    "Start with the smallest possible diagram: frontend, backend, "
                    "database. Three boxes, two arrows. If you can't describe your "
                    "project in that shape, you don't understand it yet.\n\n"
                    "Only add a fourth box when you can say, in one sentence, what "
                    "breaks without it. Cache? Only if you can name what's slow. Queue? "
                    "Only if you can name what should happen asynchronously. Auth? Only "
                    "if you can name what data needs protecting.\n\n"
                    "Three boxes is not a limitation. It is a discipline.\n\n"
                    "Checklist before you request a gate check (these are exactly what "
                    "the automated security linter looks for, before the AI critique "
                    "even runs):\n"
                    "  ☐ Every node except a plain \"note\" has a concrete tech stack — "
                    "\"a database\" is a warning, \"PostgreSQL\" is not.\n"
                    "  ☐ Every mutating edge (POST/PUT/PATCH/DELETE) is marked "
                    "authenticated, or explicitly terminates at an auth node.\n"
                    "  ☐ Any mutating edge that's genuinely public (not authenticated) is "
                    "marked rate-limited — an unauthenticated, unlimited mutation is a "
                    "textbook abuse vector.\n"
                    "  ☐ There's at least a frontend and a backend node. An empty diagram "
                    "fails the linter before anything else is even checked.\n\n"
                    "Common mistake to watch for as a teacher: a student marks an edge "
                    "\"authenticated\" without having actually decided *how* — ask them "
                    "which node checks the token, and what happens to a request that "
                    "fails that check. If they can't answer, the box is decorative."
                ),
                "links": [
                    {
                        "label": "C4 model — diagrams for software",
                        "url": "https://c4model.com/",
                        "kind": "docs",
                    },
                    {
                        "label": "System Design Primer (GitHub)",
                        "url": "https://github.com/donnemartin/system-design-primer",
                        "kind": "example",
                    },
                    {
                        "label": "OWASP API Security Top 10",
                        "url": "https://owasp.org/www-project-api-security/",
                        "kind": "docs",
                    },
                ],
            },
            {
                "phase": "scaffold",
                "title": "Scaffolding is a contract, not a starting point",
                "body": (
                    "When you scaffold a repository, you're not just getting starter "
                    "files — you're making a promise to your future self.\n\n"
                    "The template you pick determines:\n"
                    "  • What language you'll write in (a Python template means Python)\n"
                    "  • What CI runs on every push (lint, tests, build)\n"
                    "  • What your Docker image looks like (dev vs prod)\n"
                    "  • What your team has to learn before they can contribute\n\n"
                    "Pick the template you can defend in one sentence. Not the one "
                    "with the most stars, not the one your friend uses — the one "
                    "you actually understand.\n\n"
                    "Before you click Generate: open the Blueprint and check the tech "
                    "stack. If your Blueprint says FastAPI and your template says Node, "
                    "you've already drifted from your own plan.\n\n"
                    "Checklist before you request a gate check:\n"
                    "  ☐ The template's language and framework match what your Blueprint "
                    "actually says — not what you originally planned three weeks ago.\n"
                    "  ☐ You can name what CI will run on the very first push (lint? "
                    "tests? nothing yet?) before you generate, not after something fails.\n"
                    "  ☐ You've opened the generated repo and read the README it ships "
                    "with — not just trusted that it exists.\n"
                    "  ☐ Local dev actually boots from the generated scaffold before you "
                    "write a single line of feature code. A scaffold that doesn't boot is "
                    "a debugging session, not a starting point.\n\n"
                    "Common mistake to watch for as a teacher: students who scaffold "
                    "before finishing the Blueprint \"to get moving faster,\" then retrofit "
                    "the diagram to match whatever the template happened to generate. "
                    "Ask which came first — if the answer is the scaffold, the Blueprint "
                    "gate should not have passed."
                ),
                "links": [
                    {
                        "label": "The Twelve-Factor App",
                        "url": "https://12factor.net/",
                        "kind": "docs",
                    },
                    {
                        "label": "Choosing a tech stack — Stack Overflow blog",
                        "url": "https://stackoverflow.blog/",
                        "kind": "article",
                    },
                    {
                        "label": "Cookiecutter — project templates",
                        "url": "https://cookiecutter.readthedocs.io/",
                        "kind": "tool",
                    },
                ],
            },
            {
                "phase": "development",
                "title": "Commit small. Commit often. Review your own diff.",
                "body": (
                    "Code review starts with you. Before you push any commit, open "
                    "the diff and read it as if you were a stranger. Ask:\n\n"
                    "  • Does the commit message explain WHY this change matters?\n"
                    "  • Is there anything here I'd be embarrassed to explain?\n"
                    "  • Are there debug prints, commented-out blocks, or TODOs I "
                    "forgot to remove?\n"
                    "  • Did I change anything unrelated to the commit message?\n\n"
                    "Rules of thumb:\n"
                    "  • One commit, one idea. If your diff has \"and\" in the message, "
                    "split it.\n"
                    "  • Never commit code that doesn't run. If a feature is half-done, "
                    "use a feature branch.\n"
                    "  • Migrations go in their own commit. Schema changes are reviewed "
                    "differently from logic changes.\n\n"
                    "The AI Mentor will review your commits against your Blueprint. "
                    "The more your commits look like they came from someone who cares, "
                    "the more useful its feedback will be.\n\n"
                    "Checklist before you request a gate check:\n"
                    "  ☐ Every commit message says why, not just what — \"fix bug\" tells "
                    "a reviewer nothing a diff didn't already show them.\n"
                    "  ☐ Nothing in the diff is unrelated to the stated change. A one-line "
                    "fix with 40 unrelated formatting changes hides the actual fix.\n"
                    "  ☐ The branch actually runs. \"I'll fix the tests after review\" is "
                    "not a real state to submit from.\n"
                    "  ☐ Schema/migration changes are isolated in their own commit, "
                    "separate from the logic that uses them.\n\n"
                    "Common mistake to watch for as a teacher: a student squashes weeks "
                    "of work into one giant commit right before a gate check \"to clean "
                    "it up.\" That's the opposite of clean — ask them to show you the "
                    "history they're squashing away, then ask why none of it was worth "
                    "keeping."
                ),
                "links": [
                    {
                        "label": "How to write a git commit message",
                        "url": "https://cbea.ms/git-commit/",
                        "kind": "article",
                    },
                    {
                        "label": "Conventional Commits",
                        "url": "https://www.conventionalcommits.org/",
                        "kind": "docs",
                    },
                    {
                        "label": "Google's code review guide",
                        "url": "https://google.github.io/eng-practices/review/",
                        "kind": "docs",
                    },
                ],
            },
            {
                "phase": "deployment",
                "title": "If it isn't healthy, it isn't deployed",
                "body": (
                    "A deployment isn't \"done\" when the CI is green — it's done "
                    "when a URL returns 200 from a machine you didn't set up.\n\n"
                    "Three things that catch every beginner deployment:\n\n"
                    "  1. Environment variables. Your laptop has them. The server "
                    "doesn't. Copy .env.example, fill in real values, and paste them "
                    "into your platform's secret manager — never into a file that "
                    "lands in git.\n\n"
                    "  2. The database isn't there. Your local Postgres lives on "
                    "localhost. A deployed Postgres lives somewhere else and needs "
                    "a connection string with sslmode=require.\n\n"
                    "  3. Health checks lie. A 200 from your favicon is not the same "
                    "as a 200 from your API. Pick a real endpoint — /api/v1/health "
                    "in this template — and hit it.\n\n"
                    "If your URL returns 200, you're done with this phase. If it "
                    "returns anything else, the error message is your next task.\n\n"
                    "Checklist before you request a gate check:\n"
                    "  ☐ Every secret your app needs is set in the platform's secret "
                    "manager — none of them live in a committed .env file.\n"
                    "  ☐ The deployed database connection string is the deployed "
                    "database's, not a copy-pasted localhost URL.\n"
                    "  ☐ You're hitting the real health endpoint (/api/v1/health), and "
                    "you've actually read its response body, not just the status code.\n"
                    "  ☐ You've deployed from a commit you can name, not \"whatever was on "
                    "the branch when I clicked deploy.\"\n\n"
                    "Common mistake to watch for as a teacher: a student reports success "
                    "because the frontend loads. The frontend loading proves static "
                    "assets are served — it proves nothing about the backend, the "
                    "database, or auth. Make them hit the API directly before you sign "
                    "off."
                ),
                "links": [
                    {
                        "label": "Railway — deploy from GitHub",
                        "url": "https://railway.app/",
                        "kind": "tool",
                    },
                    {
                        "label": "Fly.io — global deploys",
                        "url": "https://fly.io/",
                        "kind": "tool",
                    },
                    {
                        "label": "The Twelve-Factor App — Config",
                        "url": "https://12factor.net/config",
                        "kind": "docs",
                    },
                    {
                        "label": "Health check patterns",
                        "url": "https://microservices.io/patterns/observability/health-check-api.html",
                        "kind": "docs",
                    },
                ],
            },
            {
                "phase": "maintenance",
                "title": "A retrospective you'd want to read in a year",
                "body": (
                    "The retrospective is the most valuable document you will write "
                    "for this project. Not because a teacher grades it — because "
                    "you will re-read it in twelve months and wish you'd written "
                    "it more honestly.\n\n"
                    "Three things separate a retrospective you'll learn from later "
                    "from one you'll cringe at:\n\n"
                    "  1. Name a specific moment. \"The day the deploy failed because "
                    "I'd hardcoded the port\" beats \"I learned about deployment.\"\n\n"
                    "  2. Distinguish expectation from reality. What did you think "
                    "would happen? What actually happened? The gap is the lesson.\n\n"
                    "  3. Extract a transferable principle. Not \"I learned to test "
                    "more\" — but \"I will write a failing test before any bug fix, "
                    "because the second bug I shipped was the same bug I thought "
                    "I'd fixed.\"\n\n"
                    "Write the retrospective you'd want to send to a colleague "
                    "starting the same project next term. That's the bar.\n\n"
                    "Checklist before you request a gate check:\n"
                    "  ☐ At least one specific moment is named — a real bug, a real "
                    "outage, a real decision that turned out to matter.\n"
                    "  ☐ Expectation and reality are both stated, separately, before you "
                    "draw the lesson between them.\n"
                    "  ☐ Every changelog entry has a severity, and the severity matches "
                    "what actually broke or shipped — not what feels more impressive.\n"
                    "  ☐ The transferable principle is something you'd actually apply on "
                    "the next project, not a restatement of the incident.\n\n"
                    "Common mistake to watch for as a teacher: a retrospective that reads "
                    "as a highlight reel — every decision worked out, every choice was "
                    "right in hindsight. Ask directly: \"what would you do differently?\" "
                    "If they can't answer, the retrospective isn't finished yet."
                ),
                "links": [
                    {
                        "label": "Agile Retrospectives — Esther Derby",
                        "url": "https://pragprog.com/titles/dlret/agile-retrospectives/",
                        "kind": "docs",
                    },
                    {
                        "label": "How to write a changelog",
                        "url": "https://keepachangelog.com/en/1.1.0/",
                        "kind": "docs",
                    },
                    {
                        "label": "Semantic Versioning",
                        "url": "https://semver.org/",
                        "kind": "docs",
                    },
                ],
            },
        ]

        for spec in teacher_note_specs:
            db.add(TeacherNote(
                tenant_id=tenant_a.id,
                phase=spec["phase"],
                author_id=alice.id,
                title=spec["title"],
                body=spec["body"],
                links=spec["links"],
                is_published=True,
                # Published alone doesn't make a note visible: it must also be
                # SENT (recipient_user_ids stays None = the whole class). Without
                # this a freshly seeded database has seven phase notes that no
                # student or teacher can see.
                sent_at=datetime.now(UTC),
            ))
        await db.flush()

        # ─── Plans ───────────────────────────────────────
        # Free has no interval variants — it's free forever, there's
        # nothing to bill weekly/monthly/annually. Pro and Institution
        # each get three interval-priced rows sharing a plan_group, so
        # the pricing page can show one card per tier with a toggle,
        # not nine separate cards.
        plans = [Plan(**d) for d in PLAN_DEFINITIONS]
        db.add_all(plans)
        await db.flush()

        plans_by_slug = {p.slug: p for p in plans}

        # ─── Subscriptions ───────────────────────────────
        # Alpha Academy gets the best plan, free — this is the
        # "first 20 schools" perk. Beta Institute stays on Free.
        db.add(Subscription(
            tenant_id=tenant_a.id,
            plan_id=plans_by_slug["institution-monthly"].id,
            status="active",
            note="Founding institution — Institution plan free forever.",
        ))
        db.add(Subscription(
            tenant_id=tenant_b.id,
            plan_id=plans_by_slug[PLAN_FREE].id,
            status="active",
        ))

        await db.commit()
        print("✓ Seeded 2 tenants, 4 users, 2 projects, 2 peer validations, 7 plans, 2 subscriptions")
        print(f"  Alpha teacher: teacher@alpha.edu / {SEED_PASSWORD}")
        print(f"  Alpha peers:   peer1@alpha.edu, peer2@alpha.edu, peer3@alpha.edu / {SEED_PASSWORD}")
        print(f"  Beta creator:  innovator@beta.io / {SEED_PASSWORD}")


if __name__ == "__main__":
    asyncio.run(seed())
