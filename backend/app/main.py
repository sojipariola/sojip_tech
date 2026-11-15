from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.config import settings
from app.core.errors import AccessBlocked
from app.core.phases import PHASE_ORDER
from app.services.avatar_service import MEDIA_ROOT

API_DESCRIPTION = """
The API behind SOJIP — a phase-gated project workspace that turns
abstract ideas into deployable software through seven phases: **Idea,
Plan, Blueprint, Scaffold, Development, Deployment, Maintenance**.

## Multi-tenancy
Every institution (a school, a company, an independent cohort) is a
**tenant**. Nearly every endpoint is scoped to the caller's own tenant,
enforced from the JWT's `tid` claim — never from a request body or
query parameter, which a caller could tamper with. A handful of
endpoints are deliberately public (`/tenants/public`, `/plans`) or
platform-admin-only and cross tenant boundaries on purpose; those say
so explicitly in their own description.

## Authentication
`POST /auth/login` returns a Bearer JWT. Send it as
`Authorization: Bearer <token>` on every subsequent request. The token
carries the user id, tenant id, role, and skill tier — that's what
`get_current_user` and `get_tenant_context` decode on each request.

## Roles
`student`, `teacher`, `innovator`, `admin` — `admin` is scoped to one
tenant (there is no cross-tenant platform superadmin yet). `teacher`
and `admin` together are referred to as "staff" throughout — they can
see every project in the tenant, not just their own.
"""

app = FastAPI(
    title="SOJIP Platform API",
    description=API_DESCRIPTION,
    version="0.1.0",
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url="/redoc" if settings.environment != "production" else None,
    # The schema lists every route and field; with the docs pages off there
    # is no reason to serve it in production either.
    openapi_url="/openapi.json" if settings.environment != "production" else None,
    openapi_tags=[
        {"name": "meta", "description": "Root/service-info endpoint. Not part of /api/v1."},
        {"name": "health", "description": "Liveness check — actually pings Postgres and Redis."},
        {"name": "auth", "description": (
            "Register, login, password reset, GitHub OAuth, and the current user's own profile."
        )},
        {"name": "github", "description": (
            "GitHub OAuth connection and repo browsing, used by Scaffold and Development."
        )},
        {"name": "tenants", "description": (
            "Tenant info and rosters. /public is the only unauthenticated one — it powers "
            "the login page's institution picker."
        )},
        {"name": "users", "description": (
            "The student roster (for pushing projects) and self-service profile actions "
            "(avatar upload)."
        )},
        {"name": "admin-users", "description": (
            "An institution admin managing their own people: create accounts in any role, "
            "change roles, deactivate, issue reset links, and set how people may join."
        )},
        {"name": "platform", "description": (
            "Cross-tenant console for SOJIP platform operators only: institutions, plans, "
            "registration dates, provisioning, suspension. Metadata only — never a "
            "student's work."
        )},
        {"name": "phases", "description": (
            "Static metadata about the seven phases themselves — labels, order, descriptions."
        )},
        {"name": "projects", "description": (
            "Project CRUD, the review queue, and dossier PDF export. A project is visible "
            "only to its owner or to staff."
        )},
        {"name": "ideas", "description": (
            "The Idea phase: Lean Canvas artifact and peer validation."
        )},
        {"name": "plan", "description": (
            "The Plan PHASE of a project: task graphs, dependencies, critical path. "
            "Not billing — see 'plans' for that."
        )},
        {"name": "blueprint", "description": (
            "The Blueprint phase: system diagrams (nodes, edges, tech stack)."
        )},
        {"name": "scaffold", "description": (
            "The Scaffold phase: generating a starter repo from a project's Blueprint."
        )},
        {"name": "scaffold-templates", "description": (
            "The catalog of scaffold templates a project's tech stack can match against."
        )},
        {"name": "development", "description": (
            "The Development phase: commit review against the Blueprint."
        )},
        {"name": "deployments", "description": (
            "The Deployment phase: recording deployments and health-check status."
        )},
        {"name": "releases", "description": (
            "Release/changelog records, primarily used in the Maintenance phase."
        )},
        {"name": "maintenance", "description": "The Maintenance phase: retrospectives."},
        {"name": "gates", "description": (
            "Gate evaluation — the pass/fail check + AI critique run when advancing a "
            "project from one phase to the next."
        )},
        {"name": "phase-advance", "description": (
            "The actual 'advance to the next phase' action, gate-checked."
        )},
        {"name": "workspace", "description": (
            "The Workspace UI data model: components placed on a project's canvas."
        )},
        {"name": "workspace-ui", "description": (
            "Workspace UI layout actions (add/reorder/delete components) — distinct "
            "from the 'workspace' data endpoints."
        )},
        {"name": "games", "description": (
            "Phase Rush — the quiz game testing what each phase's gate actually checks."
        )},
        {"name": "resources", "description": (
            "The Resource Library — curriculum PDFs and other learning materials."
        )},
        {"name": "project-ideas", "description": (
            "A read-only catalogue of real-world problems a student could take on as a project."
        )},
        {"name": "teacher-notes", "description": (
            "Per-phase guidance a teacher writes, optionally downloadable as a PDF."
        )},
        {"name": "plans", "description": (
            "Billing PLANS (Free/Pro/Institution, graded by weekly/monthly/annual interval). "
            "Not the Plan phase — see 'plan' for that."
        )},
        {"name": "subscriptions", "description": (
            "Which billing plan a tenant is on, and changing it."
        )},
        {"name": "ai-planner", "description": (
            "AI-assisted drafting for the Plan phase's task graph."
        )},
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Uploaded user content (currently just avatars). MEDIA_ROOT must exist
# before mounting, or StaticFiles refuses to start.
Path(MEDIA_ROOT).mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_ROOT), name="media")

# Authored, repo-tracked assets (curriculum PDFs, etc.) — distinct from
# /media, which is dynamic and gitignored. Everything under here ships
# with the codebase itself.
STATIC_ROOT = Path(__file__).resolve().parent.parent / "static"
STATIC_ROOT.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_ROOT), name="static")

app.include_router(api_router, prefix="/api/v1")


@app.exception_handler(AccessBlocked)
async def access_blocked_handler(request: Request, exc: AccessBlocked) -> JSONResponse:
    """403 with WHY: `code` lets the frontend explain instead of guessing, and
    `support_email` (SUPPORT_EMAIL) gives someone locked out somewhere to go."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "code": exc.code,
            "support_email": settings.support_email or None,
        },
    )


@app.get("/", tags=["meta"], summary="Service info")
async def root():
    """Basic service info — not part of the versioned /api/v1 surface.
    Useful as an unauthenticated liveness ping that also confirms
    routing works end-to-end."""
    return {
        "name": "SOJIP Platform API",
        "version": "0.1.0",
        "phases": list(PHASE_ORDER),
    }
