"""
Seed script: 10 demonstration projects for tenant 'alpha', showing real,
structurally-correct work at every phase of the SOJIP journey — including
a few deliberately imperfect moments (a dependency cycle, a missing
rate-limit mark, a failed health check) because that's what actually
teaches a gate's purpose, not just what a clean pass looks like.

Run AFTER app.utils.seed (this script assumes the 'alpha' tenant and its
4 users already exist):
    docker compose -f docker-compose.dev.yml exec backend \\
        python -m app.utils.seed_demo_projects

Idempotent: skips entirely if any of these 10 project slugs already exist.

Projects, by the phase they're currently working through:
  idea         Campus Bike-Share Tracker      (HTML/CSS/JS + Flask + SQLite)
  plan         Homework Deadline CLI          (Python + Click + Poetry + pytest)
  blueprint    Climate Data Explorer          (R + Shiny + ggplot2 + renv)
  scaffold     Offline Recipe Box             (Electron + SQLite + Node.js)
  development  Study Group Matcher API        (FastAPI + PostgreSQL + Docker)
  development  Campus Events Aggregator       (Next.js + FastAPI + PostgreSQL)
  deployment   Personal Finance Dashboard     (React + Prisma + Node.js)
  deployment   Multi-Tenant Ticket Queue      (Next.js + FastAPI + Docker + K8s)
  maintenance  Dorm Sensor Network            (Raspberry Pi OS + systemd + FastAPI)
  maintenance  Open-Source Contribution Tracker (React + FastAPI + Prisma + CI)
"""
import asyncio
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.artifact import Artifact
from app.models.deployment import Deployment
from app.models.gate_evaluation import GateEvaluation
from app.models.project import Project
from app.models.release import Release
from app.models.remark import KIND_CRITIQUE, ROLE_AI, Remark
from app.models.scaffold_job import ScaffoldJob
from app.models.tenant import Tenant
from app.models.user import User
from app.models.validation import PeerValidation

PHASE_ORDER = ["idea", "plan", "blueprint", "scaffold", "development", "deployment", "maintenance"]
TODAY = date.today()
NOW = datetime.now(UTC)


# ───────────────────────── content builders ─────────────────────────

def lean_canvas(problem, solution, unique_value, unfair_advantage):
    return {
        "problem": problem,
        "solution": solution,
        "unique_value": unique_value,
        "unfair_advantage": unfair_advantage,
    }


def task_graph(tasks_spec, deadline_days_out, budget_days):
    """tasks_spec: list of (name, description, estimate_days, dep_indices, must_have, status)"""
    ids = [uuid4() for _ in tasks_spec]
    tasks = []
    for i, (name, desc, est, deps, must, status) in enumerate(tasks_spec):
        tasks.append({
            "id": str(ids[i]),
            "name": name,
            "description": desc,
            "estimate_days": est,
            "dependencies": [str(ids[j]) for j in deps],
            "owner_id": None,
            "status": status,
            "must_have": must,
        })
    return {
        "tasks": tasks,
        "deadline": (TODAY + timedelta(days=deadline_days_out)).isoformat(),
        "budget_days": budget_days,
    }


def diagram_node(node_id, label, kind, tech_stack, description=None, x=0, y=0):
    return {
        "id": node_id, "label": label, "kind": kind,
        "description": description, "tech_stack": tech_stack,
        "position": {"x": x, "y": y},
    }


def diagram_edge(edge_id, source, target, kind="data_flow", label=None,
                  method=None, path=None, authenticated=True, rate_limited=False):
    return {
        "id": edge_id, "source": source, "target": target, "label": label,
        "kind": kind, "method": method, "path": path,
        "authenticated": authenticated, "rate_limited": rate_limited,
    }


def system_diagram(nodes, edges):
    return {"nodes": nodes, "edges": edges}


def retrospective(surprise, differently, lesson, ai_passed=True, ai_critique=None):
    return {
        "schema_version": 1,
        "content": {"surprise": surprise, "differently": differently, "lesson": lesson},
        "submitted_at": NOW.isoformat(),
        "ai_critique": ai_critique,
        "ai_passed": ai_passed,
    }


async def add_artifact(db, tenant_id, project_id, phase, kind, data, locked=True, locked_by=None):
    artifact = Artifact(
        tenant_id=tenant_id, project_id=project_id, phase=phase, kind=kind,
        data=data, version=1, is_current=True,
        locked_at=NOW if locked else None, locked_by=locked_by if locked else None,
    )
    db.add(artifact)
    await db.flush()
    return artifact


async def add_gate(db, tenant_id, project_id, gate, passed, missing=None,
                    ai_feedback=None, peer_count=0, days_ago=1):
    ge = GateEvaluation(
        tenant_id=tenant_id, project_id=project_id, evaluated_by=None,
        gate=gate, passed=passed, missing=missing or [],
        ai_feedback=ai_feedback, peer_validation_count=peer_count,
    )
    db.add(ge)
    await db.flush()
    ge.created_at = NOW - timedelta(days=days_ago)
    return ge


async def add_peer_validations(db, tenant_id, project_id, validators, comments, phase="idea"):
    for validator, comment in zip(validators, comments):
        db.add(PeerValidation(
            tenant_id=tenant_id, project_id=project_id,
            validator_id=validator.id, comment=comment, phase=phase,
        ))
    await db.flush()


async def add_scaffold(db, tenant_id, project_id, created_by, template_id, status,
                        progress, current_stage, repo_url=None, repo_full_name=None,
                        preview_url=None, error_message=None, log=None, completed=True):
    job = ScaffoldJob(
        tenant_id=tenant_id, project_id=project_id, created_by=created_by.id,
        template_id=template_id, status=status, progress=progress,
        current_stage=current_stage, repo_url=repo_url, repo_full_name=repo_full_name,
        preview_url=preview_url, error_message=error_message, log=log or [],
        completed_at=NOW if completed else None,
    )
    db.add(job)
    await db.flush()
    return job


async def add_deployment(db, tenant_id, project_id, created_by, target, environment,
                          url, commit_sha, version_tag, status,
                          health_check_status=None, health_check_error=None,
                          deployed=True):
    dep = Deployment(
        tenant_id=tenant_id, project_id=project_id, created_by=created_by.id,
        target=target, environment=environment, url=url, commit_sha=commit_sha,
        version_tag=version_tag, status=status,
        health_check_at=NOW if health_check_status is not None else None,
        health_check_status=health_check_status, health_check_error=health_check_error,
        env_vars_encrypted={}, deploy_script=None,
        deployed_at=NOW if deployed else None,
    )
    db.add(dep)
    await db.flush()
    return dep


async def add_release(db, tenant_id, project_id, created_by, version_tag, severity,
                       changelog, commit_sha=None, days_ago=0):
    rel = Release(
        tenant_id=tenant_id, project_id=project_id, created_by=created_by.id,
        version_tag=version_tag, severity=severity, changelog=changelog,
        commit_sha=commit_sha, deployed_at=NOW - timedelta(days=days_ago),
    )
    db.add(rel)
    await db.flush()
    rel.created_at = NOW - timedelta(days=days_ago)
    return rel


async def add_commit_remark(db, tenant_id, project_id, blueprint_artifact_id, sha, body):
    remark = Remark(
        tenant_id=tenant_id, project_id=project_id, artifact_id=blueprint_artifact_id,
        author_id=None, field_path="commit:" + sha[:7], body=body,
        author_role=ROLE_AI, kind=KIND_CRITIQUE,
    )
    db.add(remark)
    await db.flush()
    return remark


# ───────────────────────────── main ──────────────────────────────

DEMO_SLUGS = [
    "bike-share-tracker", "homework-deadline-cli", "climate-data-explorer",
    "offline-recipe-box", "study-group-matcher", "campus-events-aggregator",
    "personal-finance-dashboard", "ticket-queue-platform",
    "dorm-sensor-network", "oss-contribution-tracker",
]


async def _seed_bike_share_tracker(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 1. Campus Bike-Share Tracker — currently in IDEA
    # ═══════════════════════════════════════════════════════════
    owner = owners[0]
    proj1 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Campus Bike-Share Tracker", slug="bike-share-tracker",
        description="Real-time availability board for the campus's 4 shared bike racks.",
        current_phase="idea", tier="beginner",
    )
    db.add(proj1)
    await db.flush()

    await add_artifact(db, tid, proj1.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "Students at this commuter campus miss classes because the three "
            "shared bikes are always checked out by the time they reach a rack, "
            "with no way to check availability before walking across campus."
        ),
        solution=(
            "A single-page web app showing live availability at each of the "
            "campus's 4 bike racks, updated when a student scans the QR code on "
            "a bike as they take or return it — no login, no app install."
        ),
        unique_value=(
            "Scanning the QR code opens a plain web page backed by a shared "
            "SQLite status board that updates instantly — nothing to download, "
            "nothing to configure."
        ),
        unfair_advantage=(
            "The campus sustainability office already owns the bikes and has "
            "agreed to fund replacement QR stickers, so physical distribution "
            "is solved before a single line of code exists."
        ),
    ), locked=False)

    # Two peer validations — one short of the 3 the gate requires.
    await add_peer_validations(
        db, tid, proj1.id, [validators_for(owner)[0], validators_for(owner)[1]],
        [
            "The 'no app install' framing is the right call for something this small.",
            "Curious how you handle a student who forgets to scan on return — worth "
            "asking about in your next canvas revision.",
        ],
    )
    await add_gate(db, tid, proj1.id, "idea", passed=False,
                    missing=["Needs at least 3 peer validations (currently 2)."],
                    ai_feedback="Problem and Solution are both specific and well-scoped. "
                                "Once a third peer weighs in, this should clear the gate.",
                    peer_count=2, days_ago=1)


async def _seed_homework_deadline_cli(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 2. Homework Deadline CLI — currently in PLAN (with a real
    #    dependency cycle, left in on purpose as a teaching moment)
    # ═══════════════════════════════════════════════════════════
    owner = owners[1]
    proj2 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Homework Deadline CLI", slug="homework-deadline-cli",
        description="A terminal tool that unifies deadlines from every course's .ics export.",
        current_phase="plan", tier="beginner",
    )
    db.add(proj2)
    await db.flush()

    await add_artifact(db, tid, proj2.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "CS students juggling 5+ courses across different LMS platforms miss "
            "assignments because nothing aggregates deadlines in the one place "
            "they actually check every day: a terminal."
        ),
        solution=(
            "A CLI, `deadlines`, that imports the .ics calendar export each course "
            "already provides and shows a unified, color-coded countdown — no "
            "institutional data-sharing agreement needed, since it only reads "
            "files the student already has."
        ),
        unique_value=(
            "Works entirely offline from files you already exported — most "
            "competing tools require OAuth into your school's LMS directly."
        ),
        unfair_advantage=(
            "The builder already maintains a dotfiles repo with 200+ GitHub "
            "stars, giving this tool instant distribution to a receptive, "
            "terminal-native audience on day one."
        ),
    ))
    await add_peer_validations(
        db, tid, proj2.id, validators_for(owner),
        [
            "Offline-only is a genuinely differentiated angle. Ship it.",
            "The dotfiles-repo distribution plan is concrete, not hand-wavy — good.",
            "Would love a Homebrew formula once this stabilizes.",
        ],
    )
    await add_gate(db, tid, proj2.id, "idea", passed=True, peer_count=3, days_ago=6,
                    ai_feedback="Problem is specific to a real daily habit (checking a "
                                "terminal), not a generic complaint about deadlines. Passes.")

    plan_data = task_graph([
        ("Parse .ics files into task objects",
         "Read one or more .ics exports and normalize them into a shared Task shape.",
         2, [], True, "done"),
        ("Build priority-sort algorithm",
         "Sort by due date, weighting must-have assignments above optional ones.",
         1, [0], True, "done"),
        ("Design terminal color output",
         "Red within 24h, yellow within 3 days, green otherwise — using rich or plain ANSI.",
         1, [], False, "done"),
        ("Add `deadlines add` manual-entry subcommand",
         "For the rare course with no .ics export at all.",
         1, [0], False, "in_progress"),
        ("Write pytest suite for date edge cases",
         "Timezones, all-day events, and events that span midnight.",
         2, [0, 1, 5], True, "not_started"),
        ("Package with Poetry + publish to PyPI",
         "pyproject.toml with a [project.scripts] entry point.",
         1, [2, 3, 4], True, "not_started"),
    ], deadline_days_out=21, budget_days=8)
    await add_artifact(db, tid, proj2.id, "plan", "task_graph", plan_data, locked=False)

    await add_gate(db, tid, proj2.id, "plan", passed=False,
                    missing=["Dependency cycle detected between 'Write pytest suite for "
                             "date edge cases' and 'Package with Poetry + publish to PyPI' — "
                             "each depends on the other. Break the cycle before this can "
                             "be scheduled."],
                    ai_feedback="Every task has an estimate, which is good — but the graph "
                                "can't be reduced to a critical path while these two tasks "
                                "depend on each other. Packaging almost certainly shouldn't "
                                "depend on the test suite finishing; the test suite "
                                "shouldn't depend on packaging at all.",
                    peer_count=0, days_ago=0)


async def _seed_climate_data_explorer(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 3. Climate Data Explorer — currently in BLUEPRINT (a public,
    #    unauthenticated, unrated-limited feedback endpoint left in
    #    on purpose — exactly what the security linter exists for)
    # ═══════════════════════════════════════════════════════════
    owner = owners[2]
    proj3 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Climate Data Explorer", slug="climate-data-explorer",
        description=(
            "Interactive Shiny dashboard of 40 years of the county's own weather-station data."
        ),
        current_phase="blueprint", tier="intermediate",
    )
    db.add(proj3)
    await db.flush()

    await add_artifact(db, tid, proj3.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "The weather-and-climate club wants to show decades of the county's "
            "own weather-station trends in class, but NOAA's public portal is "
            "too slow and complex for a live classroom demo."
        ),
        solution=(
            "An interactive Shiny dashboard where picking a decade range and a "
            "variable (temperature or precipitation) renders a trend chart in "
            "under 2 seconds."
        ),
        unique_value=(
            "The county's data is pre-aggregated at build time, so the deployed "
            "app never makes a live NOAA query — it's fast because it doesn't "
            "have to be clever."
        ),
        unfair_advantage=(
            "The club's faculty advisor already holds a research-grant NOAA "
            "data export the team can reuse directly, skipping weeks of raw "
            "data wrangling."
        ),
    ))
    await add_peer_validations(
        db, tid, proj3.id, validators_for(owner),
        [
            "Pre-aggregating at build time instead of live-querying NOAA is the right call.",
            "Having the advisor's existing export removes the biggest risk here.",
            "Would be great to see county-vs-state comparison as a stretch goal.",
        ],
    )
    await add_gate(db, tid, proj3.id, "idea", passed=True, peer_count=3, days_ago=10)

    plan_data = task_graph([
        ("Clean and aggregate 40 years of station data",
         "From the advisor's raw NOAA export into decade/variable summary tables.",
         3, [], True, "done"),
        ("Build ggplot2 trend chart function",
         "One function, parameterized by decade range and variable.",
         2, [0], True, "done"),
        ("Build Shiny UI with decade/variable selectors",
         "sliderInput + selectInput driving a single reactive plot.",
         2, [1], True, "done"),
        ("renv::snapshot() and document setup",
         "Lock package versions; write a README a future member can follow.",
         1, [2], False, "done"),
        ("Deploy to shinyapps.io",
         "Public URL for the classroom demo.",
         1, [3], True, "done"),
    ], deadline_days_out=28, budget_days=9)
    await add_artifact(db, tid, proj3.id, "plan", "task_graph", plan_data)
    await add_gate(db, tid, proj3.id, "plan", passed=True, peer_count=0, days_ago=7)

    nodes = [
        diagram_node("n-ui", "Dashboard", "frontend", ["R", "Shiny"], x=0, y=0),
        diagram_node("n-server", "Shiny Server", "backend", ["R"], x=200, y=0),
        diagram_node("n-data", "Pre-aggregated Station Data", "database",
                     ["RDS files", "renv"], x=200, y=150),
        diagram_node("n-feedback", "Feedback Collector", "backend", ["FastAPI", "SQLite"],
                     description="A tiny separate service collecting 'was this useful?' feedback.",
                     x=0, y=150),
    ]
    edges = [
        diagram_edge("e1", "n-ui", "n-server", authenticated=True),
        diagram_edge("e2", "n-server", "n-data", authenticated=True),
        # Public dashboard, no login — this POST is unauthenticated AND
        # unrated-limited, which is exactly what the linter should catch.
        diagram_edge("e3", "n-ui", "n-feedback", kind="api_call", method="POST",
                     path="/feedback", authenticated=False, rate_limited=False),
    ]
    await add_artifact(db, tid, proj3.id, "blueprint", "system_diagram",
                        system_diagram(nodes, edges), locked=False)
    await add_gate(db, tid, proj3.id, "blueprint", passed=False,
                    missing=["Edge 'n-ui -> n-feedback' (POST /feedback) is an "
                             "unauthenticated, unrated-limited mutating endpoint — mark it "
                             "rate_limited, or require auth."],
                    ai_feedback="The dashboard's own data flow is clean. The feedback "
                                "endpoint is the one gap: anyone can POST to it as fast as "
                                "they want with no auth and no rate limit. Since this is "
                                "meant to be public with no login, add rate-limiting "
                                "rather than authentication.",
                    peer_count=0, days_ago=1)


async def _seed_offline_recipe_box(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 4. Offline Recipe Box — currently in SCAFFOLD (job in progress)
    # ═══════════════════════════════════════════════════════════
    owner = owners[3]
    proj4 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Offline Recipe Box", slug="offline-recipe-box",
        description="A desktop recipe app that works with zero network connection.",
        current_phase="scaffold", tier="intermediate",
    )
    db.add(proj4)
    await db.flush()

    await add_artifact(db, tid, proj4.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "Home cooks with unreliable rural internet lose access to their "
            "saved recipes whenever a cloud recipe app's connection drops "
            "mid-cook — exactly when they can't stop to troubleshoot Wi-Fi."
        ),
        solution=(
            "A cross-platform desktop app storing every recipe in a local "
            "SQLite file, syncing to the cloud only opportunistically when a "
            "connection happens to be available."
        ),
        unique_value=(
            "Fully usable from first launch with zero network connection — no "
            "'please connect to continue' screen ever blocks a recipe."
        ),
        unfair_advantage=(
            "The builder's family runs a small farm-to-table catering business "
            "and will be the first real users, giving weekly qualitative "
            "feedback from actual kitchen use, not a survey."
        ),
    ))
    await add_peer_validations(
        db, tid, proj4.id, validators_for(owner),
        [
            "Built-in real users from week one is a huge advantage for a solo project.",
            "The offline-first framing is specific and testable, not just a buzzword.",
            "Curious how conflicting edits sync once connectivity comes back.",
        ],
    )
    await add_gate(db, tid, proj4.id, "idea", passed=True, peer_count=3, days_ago=18)

    plan_data = task_graph([
        ("Design SQLite schema for recipes/ingredients", None, 1, [], True, "done"),
        ("Build Electron main+preload IPC bridge", None, 2, [0], True, "done"),
        ("Build recipe list/detail renderer UI", None, 3, [1], True, "done"),
        ("Add optional cloud-sync via background job", None, 2, [2], False, "done"),
        ("electron-builder packaging for Win/Mac", None, 1, [3], True, "done"),
    ], deadline_days_out=35, budget_days=9)
    await add_artifact(db, tid, proj4.id, "plan", "task_graph", plan_data)
    await add_gate(db, tid, proj4.id, "plan", passed=True, peer_count=0, days_ago=15)

    nodes = [
        diagram_node("n-renderer", "Recipe UI", "frontend", ["Electron", "HTML/CSS/JS"]),
        diagram_node("n-main", "Main Process", "backend", ["Electron", "Node.js"]),
        diagram_node("n-db", "Local Recipe Store", "database", ["SQLite"]),
        diagram_node("n-sync", "Cloud Sync", "external", ["REST API"]),
    ]
    edges = [
        diagram_edge("e1", "n-renderer", "n-main", label="IPC", authenticated=True),
        diagram_edge("e2", "n-main", "n-db", authenticated=True),
        diagram_edge("e3", "n-main", "n-sync", kind="api_call", method="POST",
                     path="/sync", authenticated=True, rate_limited=True),
    ]
    await add_artifact(db, tid, proj4.id, "blueprint", "system_diagram",
                        system_diagram(nodes, edges))
    await add_gate(db, tid, proj4.id, "blueprint", passed=True, peer_count=0, days_ago=12,
                    ai_feedback="Concrete tech stack on every node, and the one real network "
                                "boundary (cloud sync) is both authenticated and rate-limited. "
                                "The IPC bridge between renderer and main is correctly treated "
                                "as a trust boundary, not a network one. Passes cleanly.")

    await add_scaffold(
        db, tid, proj4.id, owner, template_id="electron-sqlite-starter",
        status="running", progress=65, current_stage="pushing_commit",
        repo_url=None, repo_full_name=None,
        log=[
            {"stage": "generating_files", "progress": 20,
             "message": "Templated Electron + preload bridge"},
            {"stage": "creating_repo", "progress": 40,
             "message": "Created alpha-cohort/offline-recipe-box"},
            {"stage": "pushing_commit", "progress": 65,
             "message": "Pushing initial scaffold commit…"},
        ],
        completed=False,
    )


async def _seed_study_group_matcher(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 5. Study Group Matcher API — currently in DEVELOPMENT
    # ═══════════════════════════════════════════════════════════
    owner = owners[0]
    proj5 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Study Group Matcher API", slug="study-group-matcher",
        description="Matches classmates into study groups by overlapping free time.",
        current_phase="development", tier="advanced",
        github_repo="alpha-cohort/study-group-matcher",
    )
    db.add(proj5)
    await db.flush()

    await add_artifact(db, tid, proj5.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "Students in 300+ person intro courses want a study group but have "
            "no way to find classmates with compatible free time without "
            "posting into a chaotic, unsearchable course Discord."
        ),
        solution=(
            "An API that takes a student's weekly free-time blocks and course "
            "list, and returns the best-matching group of 3-5 classmates by "
            "actual availability overlap."
        ),
        unique_value=(
            "Matching runs on interval-overlap math, not a vague 'interests' "
            "quiz — results are objectively testable and reproducible."
        ),
        unfair_advantage=(
            "Direct access to the CS department's anonymized roster export "
            "enables a controlled single-class pilot before opening campus-wide."
        ),
    ))
    await add_peer_validations(
        db, tid, proj5.id, validators_for(owner),
        [
            "Overlap math instead of a vibes-based quiz is the right foundation.",
            "The single-class pilot plan de-risks this a lot before a big launch.",
            "Will this handle students who are free at 2am only? Edge case worth a test.",
        ],
    )
    await add_gate(db, tid, proj5.id, "idea", passed=True, peer_count=3, days_ago=30)

    plan_data = task_graph([
        ("Design matching algorithm (interval overlap)", None, 2, [], True, "done"),
        ("Build FastAPI project/student endpoints", None, 2, [0], True, "done"),
        ("Postgres schema + Alembic migration", None, 1, [1], True, "done"),
        ("Dockerize for local dev", None, 1, [2], False, "done"),
        ("Write pytest suite for matching edge cases", None, 2, [0, 1, 2, 3], True, "done"),
    ], deadline_days_out=25, budget_days=8)
    await add_artifact(db, tid, proj5.id, "plan", "task_graph", plan_data)
    await add_gate(db, tid, proj5.id, "plan", passed=True, peer_count=0, days_ago=27)

    nodes = [
        diagram_node("n-front", "Matcher Form", "frontend", ["HTML/CSS/JS"]),
        diagram_node("n-api", "Matcher API", "backend", ["FastAPI"]),
        diagram_node("n-db", "Roster & Match DB", "database", ["PostgreSQL"]),
    ]
    edges = [
        diagram_edge("e1", "n-front", "n-api", kind="api_call", method="POST",
                     path="/matches", authenticated=True, rate_limited=True),
        diagram_edge("e2", "n-api", "n-db", authenticated=True),
    ]
    bp5 = await add_artifact(db, tid, proj5.id, "blueprint", "system_diagram",
                              system_diagram(nodes, edges))
    await add_gate(db, tid, proj5.id, "blueprint", passed=True, peer_count=0, days_ago=24)

    await add_scaffold(
        db, tid, proj5.id, owner, template_id="fastapi-postgres-docker",
        status="completed", progress=100, current_stage="configuring_ci",
        repo_url="https://github.com/alpha-cohort/study-group-matcher",
        repo_full_name="alpha-cohort/study-group-matcher",
        log=[
            {"stage": "generating_files", "progress": 20, "message": "Templated FastAPI + Alembic"},
            {"stage": "creating_repo", "progress": 45, "message": "Created repo"},
            {"stage": "pushing_commit", "progress": 75, "message": "Pushed initial scaffold"},
            {"stage": "configuring_ci", "progress": 100,
             "message": "Added lint+test GitHub Action"},
        ],
    )
    await add_gate(db, tid, proj5.id, "scaffold", passed=True, peer_count=0, days_ago=20)

    await add_commit_remark(
        db, tid, proj5.id, bp5.id, sha="a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
        body="Matches the Blueprint's overlap-matching endpoint shape. Commit message "
             "explains *why* the interval merge was rewritten (O(n log n) instead of "
             "O(n^2)), not just that it changed. Clean.",
    )
    await add_commit_remark(
        db, tid, proj5.id, bp5.id, sha="b2c3d4e5f60718293a4b5c6d7e8f90123456789a",
        body="This commit adds a new /students/bulk-import endpoint that isn't in the "
             "Blueprint diagram and has no auth check — flagging for review before merge, "
             "not blocking, since Development doesn't gate on this the way Blueprint does.",
    )


async def _seed_campus_events_aggregator(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 6. Campus Events Aggregator — currently in DEVELOPMENT
    # ═══════════════════════════════════════════════════════════
    owner = owners[1]
    proj6 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Campus Events Aggregator", slug="campus-events-aggregator",
        description="One feed for every club's events, scraped from 40+ scattered pages.",
        current_phase="development", tier="advanced",
        github_repo="alpha-cohort/campus-events-aggregator",
    )
    db.add(proj6)
    await db.flush()

    await add_artifact(db, tid, proj6.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "Campus has 40+ student clubs, each posting events on its own "
            "Instagram, its own club-hub page, or a printed flyer — a student "
            "would have to check 40 places to know what's happening this week."
        ),
        solution=(
            "A single feed that scrapes each club's public events page on a "
            "schedule and normalizes them into one searchable, filterable "
            "calendar."
        ),
        unique_value=(
            "Purely a read aggregator — no club has to change how they already "
            "post, which removes the biggest adoption barrier competing tools hit."
        ),
        unfair_advantage=(
            "The builder is the outgoing president of the largest club coalition "
            "on campus and can get all 40+ clubs to confirm their page's HTML "
            "structure in one coordinated onboarding email."
        ),
    ))
    await add_peer_validations(
        db, tid, proj6.id, validators_for(owner),
        [
            "Not requiring clubs to change behavior is the key insight here.",
            "The coalition-president angle solves the cold-start problem almost entirely.",
            "Scraping is fragile long-term — worth a plan for when a club redesigns its site.",
        ],
    )
    await add_gate(db, tid, proj6.id, "idea", passed=True, peer_count=3, days_ago=33)

    plan_data = task_graph([
        ("Write scrapers for the 5 most common club-page platforms", None, 4, [], True, "done"),
        ("Design normalized Event schema", None, 1, [], True, "done"),
        ("Build FastAPI ingestion + query endpoints", None, 2, [1], True, "done"),
        ("Build Next.js calendar/list frontend", None, 3, [2], True, "done"),
        ("Add scheduled re-scrape job (nightly)", None, 1, [0, 2], False, "done"),
    ], deadline_days_out=30, budget_days=11)
    await add_artifact(db, tid, proj6.id, "plan", "task_graph", plan_data)
    await add_gate(db, tid, proj6.id, "plan", passed=True, peer_count=0, days_ago=30)

    nodes = [
        diagram_node("n-front", "Events Calendar", "frontend", ["Next.js"]),
        diagram_node("n-api", "Aggregator API", "backend", ["FastAPI"]),
        diagram_node("n-db", "Events DB", "database", ["PostgreSQL"]),
        diagram_node("n-scraper", "Nightly Scraper Job", "backend", ["Python", "systemd timer"]),
    ]
    edges = [
        diagram_edge("e1", "n-front", "n-api", kind="api_call", method="GET",
                     path="/events", authenticated=False, rate_limited=True),
        diagram_edge("e2", "n-api", "n-db", authenticated=True),
        diagram_edge("e3", "n-scraper", "n-db", label="nightly write", authenticated=True),
    ]
    bp6 = await add_artifact(db, tid, proj6.id, "blueprint", "system_diagram",
                              system_diagram(nodes, edges))
    await add_gate(db, tid, proj6.id, "blueprint", passed=True, peer_count=0, days_ago=27,
                    ai_feedback="The public GET /events is correctly left unauthenticated "
                                "(it's a read-only public calendar) but is rate-limited, "
                                "which is the right call for a public endpoint even without "
                                "auth. The nightly scraper writing directly to the DB is "
                                "clearly marked as a separate, authenticated path. Passes.")

    await add_scaffold(
        db, tid, proj6.id, owner, template_id="nextjs-fastapi-postgres",
        status="completed", progress=100, current_stage="configuring_ci",
        repo_url="https://github.com/alpha-cohort/campus-events-aggregator",
        repo_full_name="alpha-cohort/campus-events-aggregator",
        log=[
            {"stage": "generating_files", "progress": 25,
             "message": "Templated Next.js + FastAPI monorepo"},
            {"stage": "creating_repo", "progress": 50, "message": "Created repo"},
            {"stage": "pushing_commit", "progress": 80, "message": "Pushed initial scaffold"},
            {"stage": "configuring_ci", "progress": 100, "message": "Added lint+test+build CI"},
        ],
    )
    await add_gate(db, tid, proj6.id, "scaffold", passed=True, peer_count=0, days_ago=24)

    await add_commit_remark(
        db, tid, proj6.id, bp6.id, sha="c3d4e5f60718293a4b5c6d7e8f90123456789ab0",
        body="New scraper for the club-hub platform handles a missing 'location' field "
             "gracefully instead of crashing the whole nightly job — good defensive commit, "
             "and the message explains which platform's HTML changed and why.",
    )


async def _seed_personal_finance_dashboard(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 7. Personal Finance Dashboard — currently in DEPLOYMENT
    #    (first attempt failed its health check; second succeeded —
    #    the exact "fix and redeploy" story from this PDF series)
    # ═══════════════════════════════════════════════════════════
    owner = owners[2]
    proj7 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Personal Finance Dashboard", slug="personal-finance-dashboard",
        description="A privacy-first budget tracker with no third-party bank data sharing.",
        current_phase="deployment", tier="advanced",
        github_repo="alpha-cohort/personal-finance-dashboard",
    )
    db.add(proj7)
    await db.flush()

    await add_artifact(db, tid, proj7.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "Students who want to track spending are wary of the popular budget "
            "apps that require linking a bank account through a third-party "
            "data broker they've never heard of."
        ),
        solution=(
            "A dashboard where the student manually enters transactions (or "
            "imports a bank's own CSV export) — no bank credentials, no "
            "third-party data broker, ever."
        ),
        unique_value=(
            "All data stays in a database the student controls; the app never "
            "requests bank login credentials or OAuth access to a financial "
            "account."
        ),
        unfair_advantage=(
            "The builder's personal finance TikTok (privacy-focused budgeting "
            "tips) already has an engaged audience actively asking for exactly "
            "this tool."
        ),
    ))
    await add_peer_validations(
        db, tid, proj7.id, validators_for(owner),
        [
            "No bank-credential requirement is a real, differentiated privacy story.",
            "Having a built-in audience asking for this de-risks the launch a lot.",
            "CSV import format will vary wildly by bank — budget real time for that.",
        ],
    )
    await add_gate(db, tid, proj7.id, "idea", passed=True, peer_count=3, days_ago=40)

    plan_data = task_graph([
        ("Design Prisma schema for transactions/categories", None, 1, [], True, "done"),
        ("Build Node.js CSV-import parser", None, 2, [0], True, "done"),
        ("Build React dashboard with category breakdown chart", None, 3, [0], True, "done"),
        ("Add manual transaction entry form", None, 1, [0], False, "done"),
        ("Write tests for CSV edge cases (different bank formats)", None, 2, [1], True, "done"),
    ], deadline_days_out=32, budget_days=9)
    await add_artifact(db, tid, proj7.id, "plan", "task_graph", plan_data)
    await add_gate(db, tid, proj7.id, "plan", passed=True, peer_count=0, days_ago=37)

    nodes = [
        diagram_node("n-front", "Dashboard", "frontend", ["React"]),
        diagram_node("n-api", "Finance API", "backend", ["Node.js", "Express"]),
        diagram_node("n-db", "Transactions DB", "database", ["PostgreSQL", "Prisma"]),
    ]
    edges = [
        diagram_edge("e1", "n-front", "n-api", kind="api_call", method="POST",
                     path="/transactions", authenticated=True, rate_limited=True),
        diagram_edge("e2", "n-api", "n-db", authenticated=True),
    ]
    await add_artifact(db, tid, proj7.id, "blueprint", "system_diagram",
                        system_diagram(nodes, edges))
    await add_gate(db, tid, proj7.id, "blueprint", passed=True, peer_count=0, days_ago=34)

    await add_scaffold(
        db, tid, proj7.id, owner, template_id="react-node-prisma-postgres",
        status="completed", progress=100, current_stage="configuring_ci",
        repo_url="https://github.com/alpha-cohort/personal-finance-dashboard",
        repo_full_name="alpha-cohort/personal-finance-dashboard",
        log=[{"stage": "configuring_ci", "progress": 100, "message": "Scaffold complete"}],
    )
    await add_gate(db, tid, proj7.id, "scaffold", passed=True, peer_count=0, days_ago=30)

    # First deploy attempt: frontend built fine, but the health endpoint
    # never actually came up — the exact "loading page proves nothing
    # about the backend" lesson from the Deployment teacher note.
    await add_deployment(
        db, tid, proj7.id, owner, target="railway", environment="production",
        url="https://finance-dash-alpha.up.railway.app",
        commit_sha="d4e5f60718293a4b5c6d7e8f90123456789ab0c1",
        version_tag="v0.1.0", status="failed",
        health_check_status=502,
        health_check_error="DATABASE_URL pointed at localhost — never updated for the "
                            "deployed environment. Backend couldn't reach Postgres.",
    )
    # Second attempt, after fixing the env var: healthy.
    await add_deployment(
        db, tid, proj7.id, owner, target="railway", environment="production",
        url="https://finance-dash-alpha.up.railway.app",
        commit_sha="e5f60718293a4b5c6d7e8f90123456789ab0c1d2",
        version_tag="v0.1.1", status="deployed",
        health_check_status=200, health_check_error=None,
    )
    await add_gate(db, tid, proj7.id, "deployment", passed=True, peer_count=0, days_ago=2,
                    ai_feedback="/api/v1/health now returns 200 consistently across 3 "
                                "checks. The v0.1.0 -> v0.1.1 fix (deployed DATABASE_URL "
                                "instead of a copy-pasted localhost one) is exactly the "
                                "mistake most first deployments make.")


async def _seed_ticket_queue_platform(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 8. Multi-Tenant Ticket Queue — currently in DEPLOYMENT
    #    (large, production-shaped: Next.js + FastAPI + Docker + K8s)
    # ═══════════════════════════════════════════════════════════
    owner = owners[3]
    proj8 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Multi-Tenant Ticket Queue", slug="ticket-queue-platform",
        description="A support-ticket queue any campus department can run as its own tenant.",
        current_phase="deployment", tier="professional",
        github_repo="alpha-cohort/ticket-queue-platform",
    )
    db.add(proj8)
    await db.flush()

    await add_artifact(db, tid, proj8.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "Every campus department (IT help desk, financial aid, housing) "
            "runs its own ad-hoc ticket system — usually a shared email inbox "
            "with no queue, no assignment, and no SLA visibility."
        ),
        solution=(
            "A multi-tenant ticket queue any department can spin up as its own "
            "isolated tenant in minutes, with assignment, status tracking, and "
            "basic SLA reporting built in."
        ),
        unique_value=(
            "True tenant isolation from day one — no department can ever see "
            "another's tickets, which is the trust prerequisite that makes "
            "campus IT willing to approve it at all."
        ),
        unfair_advantage=(
            "The builder interned on the actual campus IT help desk last "
            "summer and has direct access to that team as the first pilot "
            "tenant, plus their real (anonymized) ticket volume for load testing."
        ),
    ))
    await add_peer_validations(
        db, tid, proj8.id, validators_for(owner),
        [
            "Tenant isolation as the trust prerequisite is exactly the right framing.",
            "Having a real pilot tenant with real ticket volume is a big advantage.",
            "SLA reporting could easily scope-creep — keep v1 narrow.",
        ],
    )
    await add_gate(db, tid, proj8.id, "idea", passed=True, peer_count=3, days_ago=55)

    plan_data = task_graph([
        ("Design tenant-scoped Postgres schema", None, 2, [], True, "done"),
        ("Build FastAPI ticket CRUD + assignment endpoints", None, 3, [0], True, "done"),
        ("Build Next.js queue + ticket-detail UI", None, 4, [1], True, "done"),
        ("Containerize backend + frontend", None, 1, [1, 2], True, "done"),
        ("Write Kubernetes Deployment/Service manifests", None, 2, [3], True, "done"),
        ("Load test against IT help desk's anonymized ticket volume", None, 2, [4], True, "done"),
    ], deadline_days_out=50, budget_days=14)
    await add_artifact(db, tid, proj8.id, "plan", "task_graph", plan_data)
    await add_gate(db, tid, proj8.id, "plan", passed=True, peer_count=0, days_ago=50)

    nodes = [
        diagram_node("n-front", "Queue Dashboard", "frontend", ["Next.js"]),
        diagram_node("n-api", "Ticket API", "backend", ["FastAPI"]),
        diagram_node("n-db", "Tenant-Scoped Ticket DB", "database", ["PostgreSQL"]),
        diagram_node("n-auth", "Auth Service", "auth", ["JWT"]),
    ]
    edges = [
        diagram_edge("e1", "n-front", "n-auth", kind="api_call", method="POST",
                     path="/login", authenticated=False, rate_limited=True),
        diagram_edge("e2", "n-front", "n-api", kind="api_call", method="POST",
                     path="/tickets", authenticated=True, rate_limited=True),
        diagram_edge("e3", "n-api", "n-db", authenticated=True),
    ]
    await add_artifact(db, tid, proj8.id, "blueprint", "system_diagram",
                        system_diagram(nodes, edges))
    await add_gate(db, tid, proj8.id, "blueprint", passed=True, peer_count=0, days_ago=46,
                    ai_feedback="Login is correctly unauthenticated (that's the point of a "
                                "login endpoint) but rate-limited against brute force. Every "
                                "ticket-mutating edge downstream requires the auth this "
                                "establishes. Clean tenant-isolation story reflected in the "
                                "schema design, not just claimed in the canvas.")

    await add_scaffold(
        db, tid, proj8.id, owner, template_id="nextjs-fastapi-k8s",
        status="completed", progress=100, current_stage="configuring_ci",
        repo_url="https://github.com/alpha-cohort/ticket-queue-platform",
        repo_full_name="alpha-cohort/ticket-queue-platform",
        log=[{"stage": "configuring_ci", "progress": 100,
              "message": "Scaffold + K8s manifests generated"}],
    )
    await add_gate(db, tid, proj8.id, "scaffold", passed=True, peer_count=0, days_ago=40)

    await add_deployment(
        db, tid, proj8.id, owner, target="custom", environment="production",
        url="https://tickets.alpha-cohort.internal",
        commit_sha="f60718293a4b5c6d7e8f90123456789ab0c1d2e3",
        version_tag="v1.0.0", status="deployed",
        health_check_status=200, health_check_error=None,
    )
    await add_gate(db, tid, proj8.id, "deployment", passed=True, peer_count=0, days_ago=3,
                    ai_feedback="Deployed via the Kubernetes manifests from Scaffold; "
                                "livenessProbe against /api/v1/health is reporting healthy "
                                "across all 3 replicas.")


async def _seed_dorm_sensor_network(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 9. Dorm Sensor Network — currently in MAINTENANCE (complete)
    #    (Raspberry Pi OS + systemd + FastAPI)
    # ═══════════════════════════════════════════════════════════
    owner = owners[0]
    proj9 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Dorm Sensor Network", slug="dorm-sensor-network",
        description="Raspberry Pi temperature/humidity sensors reporting to a shared dashboard.",
        current_phase="maintenance", tier="professional",
        github_repo="alpha-cohort/dorm-sensor-network",
    )
    db.add(proj9)
    await db.flush()

    await add_artifact(db, tid, proj9.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "Dorm residents have no visibility into which floor lounges are "
            "actually too hot or too cold before walking there, and facilities "
            "only finds out about broken HVAC from manual complaints."
        ),
        solution=(
            "Raspberry Pi boards with cheap temperature/humidity sensors in "
            "each lounge, reporting to a small dashboard residents and "
            "facilities can both check."
        ),
        unique_value=(
            "Facilities gets an early anomaly signal (a sensor reporting 95°F "
            "at 2am) instead of waiting for a resident complaint days later."
        ),
        unfair_advantage=(
            "Residence life has already approved a small hardware budget and "
            "wall-mount access for a pilot floor, removing the usual "
            "'can we even install this' blocker."
        ),
    ))
    await add_peer_validations(
        db, tid, proj9.id, validators_for(owner),
        [
            "Early anomaly detection for facilities is a genuinely useful second audience.",
            "Already having wall-mount approval is a real unblock most IoT projects lack.",
            "Sensor calibration drift over months will matter — good to track from day one.",
        ],
    )
    await add_gate(db, tid, proj9.id, "idea", passed=True, peer_count=3, days_ago=70)

    plan_data = task_graph([
        ("Flash Raspberry Pi OS Lite + configure headless SSH", None, 1, [], True, "done"),
        ("Wire and read DHT22 temperature/humidity sensor", None, 2, [0], True, "done"),
        ("Build FastAPI ingestion endpoint + Postgres schema", None, 2, [], True, "done"),
        ("Write systemd service for the sensor-reading loop", None, 1, [1], True, "done"),
        ("Build dashboard showing live readings per lounge", None, 3, [2], True, "done"),
        ("Add heartbeat + missing-device alerting", None, 2, [3, 2], True, "done"),
    ], deadline_days_out=60, budget_days=11)
    await add_artifact(db, tid, proj9.id, "plan", "task_graph", plan_data)
    await add_gate(db, tid, proj9.id, "plan", passed=True, peer_count=0, days_ago=68)

    nodes = [
        diagram_node("n-pi", "Pi Sensor Node", "other", ["Raspberry Pi OS", "systemd", "Python"]),
        diagram_node("n-api", "Ingestion API", "backend", ["FastAPI"]),
        diagram_node("n-db", "Readings DB", "database", ["PostgreSQL"]),
        diagram_node("n-dash", "Facilities Dashboard", "frontend", ["React"]),
    ]
    edges = [
        diagram_edge("e1", "n-pi", "n-api", kind="api_call", method="POST",
                     path="/readings", authenticated=True, rate_limited=True),
        diagram_edge("e2", "n-api", "n-db", authenticated=True),
        diagram_edge("e3", "n-dash", "n-api", kind="api_call", method="GET",
                     path="/readings", authenticated=True, rate_limited=True),
    ]
    bp9 = await add_artifact(db, tid, proj9.id, "blueprint", "system_diagram",
                              system_diagram(nodes, edges))
    await add_gate(db, tid, proj9.id, "blueprint", passed=True, peer_count=0, days_ago=64)

    await add_scaffold(
        db, tid, proj9.id, owner, template_id="fastapi-postgres-docker",
        status="completed", progress=100, current_stage="configuring_ci",
        repo_url="https://github.com/alpha-cohort/dorm-sensor-network",
        repo_full_name="alpha-cohort/dorm-sensor-network",
        log=[{"stage": "configuring_ci", "progress": 100, "message": "Scaffold complete"}],
    )
    await add_gate(db, tid, proj9.id, "scaffold", passed=True, peer_count=0, days_ago=58)

    await add_commit_remark(
        db, tid, proj9.id, bp9.id, sha="0718293a4b5c6d7e8f90123456789ab0c1d2e3f4",
        body="systemd unit correctly sets Restart=always and After=network-online.target — "
             "matches the resilience pattern from the Docker & Orchestration curriculum. "
             "Good commit.",
    )

    await add_deployment(
        db, tid, proj9.id, owner, target="local_network", environment="production",
        url="http://dorm-dashboard.local",
        commit_sha="18293a4b5c6d7e8f90123456789ab0c1d2e3f4a5",
        version_tag="v1.0.0", status="deployed",
        health_check_status=200, health_check_error=None,
    )
    await add_gate(db, tid, proj9.id, "deployment", passed=True, peer_count=0, days_ago=14)

    await add_release(db, tid, proj9.id, owner, version_tag="v1.0.0", severity="major",
                       changelog="Initial release: 4 sensor nodes live across the pilot "
                                 "floor, dashboard shows live readings, heartbeat alerting "
                                 "active.", days_ago=14)
    await add_release(db, tid, proj9.id, owner, version_tag="v1.1.0", severity="minor",
                       changelog="Added a rolling 7-day chart per lounge after facilities "
                                 "asked for trend history, not just the current reading.",
                       days_ago=7)
    await add_release(db, tid, proj9.id, owner, version_tag="v1.1.1", severity="patch",
                       changelog="Fixed a sensor node that silently stopped reporting after "
                                 "a power blip — the heartbeat alert caught it, but the "
                                 "service needed Restart=always added retroactively; it had "
                                 "been missing from that one node's unit file since v1.0.0.",
                       days_ago=2)

    await add_artifact(db, tid, proj9.id, "maintenance", "retrospective", retrospective(
        surprise=(
            "How much the heartbeat alerting mattered in practice. We built it as an "
            "afterthought in the Plan phase, but it's the single feature facilities "
            "staff mention most — it caught 2 real outages before any resident noticed."
        ),
        differently=(
            "I'd add Restart=always to every node's systemd unit from the very first "
            "deploy, not retroactively after v1.1.1. I assumed a Pi on a shelf would "
            "just keep running; a power blip in month two proved that wrong on one node."
        ),
        lesson=(
            "A monitoring signal you build 'just in case' often turns out to be the "
            "actual product, once real users start depending on the thing it monitors. "
            "Build the alerting path as carefully as the feature it's watching."
        ),
    ))
    await add_gate(db, tid, proj9.id, "maintenance", passed=True, peer_count=0, days_ago=1,
                    ai_feedback="Names a specific moment (the heartbeat catching 2 real "
                                "outages), states what was expected vs what happened, and "
                                "draws a transferable lesson a future project could actually "
                                "apply. Passes.")


async def _seed_oss_contribution_tracker(db, tid, owners, validators_for):
    # ═══════════════════════════════════════════════════════════
    # 10. Open-Source Contribution Tracker — currently in MAINTENANCE
    #     (large, polished: React + FastAPI + Prisma + PostgreSQL + Docker + CI)
    # ═══════════════════════════════════════════════════════════
    owner = owners[1]
    proj10 = Project(
        tenant_id=tid, owner_id=owner.id,
        name="Open-Source Contribution Tracker", slug="oss-contribution-tracker",
        description="Tracks a cohort's real open-source PRs across every repo they contribute to.",
        current_phase="maintenance", tier="expert",
        github_repo="alpha-cohort/oss-contribution-tracker",
    )
    db.add(proj10)
    await db.flush()

    await add_artifact(db, tid, proj10.id, "idea", "lean_canvas", lean_canvas(
        problem=(
            "A cohort encouraged to contribute to open source has no shared way "
            "to see everyone's actual merged PRs across dozens of different "
            "repos — progress is invisible until a manual end-of-term report."
        ),
        solution=(
            "A tracker that pulls each cohort member's merged PRs via the "
            "GitHub API and rolls them into a shared, filterable leaderboard "
            "and per-repo breakdown."
        ),
        unique_value=(
            "Counts only merged PRs, verified via the GitHub API directly — "
            "not self-reported, which is what makes the leaderboard trustworthy "
            "enough for a teacher to actually use for grading input."
        ),
        unfair_advantage=(
            "The builder already has 30+ merged PRs across 8 repos and can dogfood "
            "the tool on real historical data from day one, instead of starting "
            "from an empty leaderboard nobody trusts yet."
        ),
    ))
    await add_peer_validations(
        db, tid, proj10.id, validators_for(owner),
        [
            "Verifying via the GitHub API instead of self-report is what makes this credible.",
            "Dogfooding on real historical PRs from day one is smart — no cold-start problem.",
            "Rate limits on the GitHub API will matter at cohort scale — plan for caching.",
        ],
    )
    await add_gate(db, tid, proj10.id, "idea", passed=True, peer_count=3, days_ago=75)

    plan_data = task_graph([
        ("Design Prisma schema for contributors/PRs/repos", None, 1, [], True, "done"),
        ("Build GitHub API sync job with caching", None, 3, [0], True, "done"),
        ("Build FastAPI query/leaderboard endpoints", None, 2, [1], True, "done"),
        ("Build React leaderboard + per-repo breakdown UI", None, 3, [2], True, "done"),
        ("Dockerize + write CI (lint, test, build)", None, 2, [3], True, "done"),
        ("Backfill 30+ historical PRs for the dogfood dataset", None, 1, [1], False, "done"),
    ], deadline_days_out=45, budget_days=12)
    await add_artifact(db, tid, proj10.id, "plan", "task_graph", plan_data)
    await add_gate(db, tid, proj10.id, "plan", passed=True, peer_count=0, days_ago=73)

    nodes = [
        diagram_node("n-front", "Leaderboard UI", "frontend", ["React"]),
        diagram_node("n-api", "Tracker API", "backend", ["FastAPI"]),
        diagram_node("n-db", "Contributors DB", "database", ["PostgreSQL", "Prisma"]),
        diagram_node("n-gh", "GitHub API Sync", "external", ["GitHub REST API"]),
    ]
    edges = [
        diagram_edge("e1", "n-front", "n-api", kind="api_call", method="GET",
                     path="/leaderboard", authenticated=False, rate_limited=True),
        diagram_edge("e2", "n-api", "n-db", authenticated=True),
        diagram_edge("e3", "n-gh", "n-db", label="scheduled sync", authenticated=True),
    ]
    bp10 = await add_artifact(db, tid, proj10.id, "blueprint", "system_diagram",
                               system_diagram(nodes, edges))
    await add_gate(db, tid, proj10.id, "blueprint", passed=True, peer_count=0, days_ago=69)

    await add_scaffold(
        db, tid, proj10.id, owner, template_id="react-fastapi-prisma-docker",
        status="completed", progress=100, current_stage="configuring_ci",
        repo_url="https://github.com/alpha-cohort/oss-contribution-tracker",
        repo_full_name="alpha-cohort/oss-contribution-tracker",
        log=[{"stage": "configuring_ci", "progress": 100, "message": "Scaffold + CI complete"}],
    )
    await add_gate(db, tid, proj10.id, "scaffold", passed=True, peer_count=0, days_ago=63)

    await add_commit_remark(
        db, tid, proj10.id, bp10.id, sha="293a4b5c6d7e8f90123456789ab0c1d2e3f4a5b6",
        body="GitHub API sync job now handles rate-limit 403s with exponential backoff "
             "instead of crashing the whole nightly sync — directly addresses the caching "
             "concern a peer raised back at the Idea gate. Good commit.",
    )

    await add_deployment(
        db, tid, proj10.id, owner, target="fly", environment="production",
        url="https://oss-tracker-alpha.fly.dev",
        commit_sha="3a4b5c6d7e8f90123456789ab0c1d2e3f4a5b6c7",
        version_tag="v1.2.0", status="deployed",
        health_check_status=200, health_check_error=None,
    )
    await add_gate(db, tid, proj10.id, "deployment", passed=True, peer_count=0, days_ago=20)

    await add_release(db, tid, proj10.id, owner, version_tag="v1.0.0", severity="major",
                       changelog="Initial release: leaderboard live with the 30-PR backfilled "
                                 "dogfood dataset across 8 repos.", days_ago=25)
    await add_release(db, tid, proj10.id, owner, version_tag="v1.1.0", severity="minor",
                       changelog="Added per-repo breakdown view after several cohort members "
                                 "asked to see their contributions grouped by project, not "
                                 "just a flat total.", days_ago=15)
    await add_release(db, tid, proj10.id, owner, version_tag="v1.2.0", severity="major",
                       changelog="Migrated the GitHub sync from polling every 5 minutes to "
                                 "GitHub's webhook events — cut API calls by ~90% and fixed "
                                 "the rate-limit 403s a v1.1.0 patch had only worked around.",
                       days_ago=8)

    await add_artifact(db, tid, proj10.id, "maintenance", "retrospective", retrospective(
        surprise=(
            "How much simpler the webhook-based sync in v1.2.0 was than the polling "
            "approach it replaced, once I actually sat down to build it — I'd avoided "
            "it for weeks assuming webhooks would be the harder path."
        ),
        differently=(
            "I'd have profiled the polling approach's actual API call volume in week "
            "one instead of week six. The rate-limit problem was predictable from the "
            "start; I just didn't measure it until it was already hurting."
        ),
        lesson=(
            "'The simple approach first' is good advice for correctness, but not "
            "always for cost — measure the resource cost of your first approach "
            "early, even if it works, so a redesign is a planned decision and not "
            "a fire drill three weeks before a deadline."
        ),
    ))
    await add_gate(db, tid, proj10.id, "maintenance", passed=True, peer_count=0, days_ago=1,
                    ai_feedback="Specific technical surprise, an honest 'what I'd do "
                                "differently' that isn't just restating the surprise, and a "
                                "lesson that generalizes past this one project. Passes.")


async def seed_demo_projects() -> None:
    async with AsyncSessionLocal() as db:
        tenant = (
            await db.execute(select(Tenant).where(Tenant.slug == "alpha"))
        ).scalar_one_or_none()
        if tenant is None:
            print("Tenant 'alpha' not found — run `python -m app.utils.seed` first.")
            return

        users = (await db.execute(select(User).where(User.tenant_id == tenant.id))).scalars().all()
        by_email = {u.email: u for u in users}
        teacher = by_email.get("teacher@alpha.edu")
        p1 = by_email.get("peer1@alpha.edu")
        p2 = by_email.get("peer2@alpha.edu")
        p3 = by_email.get("peer3@alpha.edu")
        if not all([teacher, p1, p2, p3]):
            print("Expected alpha users not found — run `python -m app.utils.seed` first.")
            return
        owners = [p1, p2, p3, teacher]  # cycled across the 10 projects

        def validators_for(owner):
            return [u for u in [teacher, p1, p2, p3] if u.id != owner.id]

        existing_result = await db.execute(select(Project.slug).where(Project.slug.in_(DEMO_SLUGS)))
        existing_slugs = {row[0] for row in existing_result.all()}
        if existing_slugs:
            print(f"{len(existing_slugs)} of {len(DEMO_SLUGS)} demo projects already exist — "
                  "skipping those, creating the rest.")

        await build_demo_projects(db, tenant.id, owners, validators_for, existing_slugs)

        await db.commit()
        newly_created = len(DEMO_SLUGS) - len(existing_slugs)
        print(f"Done: {newly_created} demo project(s) created, "
              f"{len(existing_slugs)} already existed.")


async def build_demo_projects(db, tid, owners, validators_for, existing_slugs) -> None:
    """Add the 10 demonstration projects to tenant `tid` (skipping `existing_slugs`).

    `owners` are cycled across the projects; `validators_for(owner)` returns at
    least three OTHER users for peer validations. Doesn't commit. Used by this
    script (Alpha Academy's demo users) and by app.utils.seed_showcase (a live
    institution, owned by its admin).
    """
    if "bike-share-tracker" not in existing_slugs:
        await _seed_bike_share_tracker(db, tid, owners, validators_for)
    if "homework-deadline-cli" not in existing_slugs:
        await _seed_homework_deadline_cli(db, tid, owners, validators_for)
    if "climate-data-explorer" not in existing_slugs:
        await _seed_climate_data_explorer(db, tid, owners, validators_for)
    if "offline-recipe-box" not in existing_slugs:
        await _seed_offline_recipe_box(db, tid, owners, validators_for)
    if "study-group-matcher" not in existing_slugs:
        await _seed_study_group_matcher(db, tid, owners, validators_for)
    if "campus-events-aggregator" not in existing_slugs:
        await _seed_campus_events_aggregator(db, tid, owners, validators_for)
    if "personal-finance-dashboard" not in existing_slugs:
        await _seed_personal_finance_dashboard(db, tid, owners, validators_for)
    if "ticket-queue-platform" not in existing_slugs:
        await _seed_ticket_queue_platform(db, tid, owners, validators_for)
    if "dorm-sensor-network" not in existing_slugs:
        await _seed_dorm_sensor_network(db, tid, owners, validators_for)
    if "oss-contribution-tracker" not in existing_slugs:
        await _seed_oss_contribution_tracker(db, tid, owners, validators_for)


if __name__ == "__main__":
    asyncio.run(seed_demo_projects())
