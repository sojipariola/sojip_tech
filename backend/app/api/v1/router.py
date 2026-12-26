from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin_users,
    ai_jobs,
    ai_planner,
    auth,
    blueprint,
    code_snippets,
    concepts,
    deployments,
    development,
    games,
    gates,
    github_oauth,
    health,
    ideas,
    maintenance,
    notifications,
    phase_advance,
    phases,
    plan,
    plans,
    platform,
    project_ideas,
    projects,
    releases,
    resources,
    scaffold,
    skillpath_sso,
    subscriptions,
    teacher_notes,
    tenant,
    users,
    workspace,
    workspace_ui,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(github_oauth.router, prefix="/auth", tags=["github"])
api_router.include_router(skillpath_sso.router, prefix="/auth", tags=["auth"])
api_router.include_router(tenant.router, prefix="/tenants", tags=["tenants"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(admin_users.router, prefix="/admin", tags=["admin-users"])
api_router.include_router(platform.router, prefix="/platform", tags=["platform"])
api_router.include_router(phases.router, prefix="/phases", tags=["phases"])

# Templates at top level — avoids collision with /projects/{project_id}
api_router.include_router(
    scaffold.templates_router, prefix="/scaffold", tags=["scaffold-templates"]
)

api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(ideas.router, prefix="/projects", tags=["ideas"])
api_router.include_router(workspace.router, prefix="/projects", tags=["workspace"])
api_router.include_router(
    phase_advance.router, prefix="/projects", tags=["phase-advance"]
)
api_router.include_router(
    teacher_notes.router, prefix="/teacher-notes", tags=["teacher-notes"]
)
api_router.include_router(ai_jobs.router, prefix="/ai/jobs", tags=["ai-jobs"])
api_router.include_router(plan.router, prefix="/projects", tags=["plan"])
api_router.include_router(blueprint.router, prefix="/projects", tags=["blueprint"])
api_router.include_router(development.router, prefix="/projects", tags=["development"])
api_router.include_router(scaffold.router, prefix="/projects", tags=["scaffold"])
api_router.include_router(gates.router, prefix="/projects", tags=["gates"])
api_router.include_router(
    ai_planner.router, prefix="/projects", tags=["ai-planner"]
)
api_router.include_router(
    maintenance.router, prefix="/projects", tags=["maintenance"]
)
api_router.include_router(
    releases.router, prefix="/projects", tags=["releases"]
)
api_router.include_router(
    deployments.router, prefix="/projects", tags=["deployments"]
)
api_router.include_router(plans.router, prefix="/plans", tags=["plans"])
api_router.include_router(
    subscriptions.router, prefix="/subscriptions", tags=["subscriptions"]
)
api_router.include_router(
    workspace_ui.router, prefix="/projects", tags=["workspace-ui"]
)
api_router.include_router(games.router, prefix="/games", tags=["games"])
api_router.include_router(resources.router, prefix="/resources", tags=["resources"])
api_router.include_router(concepts.router, prefix="/concepts", tags=["concepts"])
api_router.include_router(code_snippets.router, prefix="/code-snippets", tags=["code-snippets"])
api_router.include_router(project_ideas.router, prefix="/project-ideas", tags=["project-ideas"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
