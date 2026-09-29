"""
Single source of truth for "load this project, or 404" across every
phase endpoint.

Before this module existed, 13 different endpoint files each defined
their own copy of this exact same helper — and none of them checked
ownership, only tenant + existence. That meant any authenticated user
in a tenant could view (and, depending on the endpoint, act on) any
other user's project by ID, on every single phase page, even though
the top-level project list only ever showed a student their own work.

`load_project_or_404` is strict by default: a project is visible only
to its owner or to a teacher/admin. The one legitimate exception is
peer validation — a validator must load a project that is explicitly
NOT theirs — which is why `require_view_access=False` exists. Use it
only where a non-owner genuinely needs to reach the project for a
reason the endpoint itself gates separately (as create_validation does,
by rejecting the owner rather than requiring them).
"""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenant_context import TenantContext
from app.repositories.project import ProjectRepository

STAFF_ROLES = {"teacher", "admin"}


async def load_project_or_404(
    project_id: UUID,
    ctx: TenantContext,
    db: AsyncSession,
    *,
    require_view_access: bool = True,
):
    """Load a tenant-scoped project by id, or raise 404.

    require_view_access=True (default): also requires the caller to be
    the project's owner or a teacher/admin — anyone else gets the same
    404 a nonexistent project would give, so probing for other users'
    project ids reveals nothing.

    require_view_access=False: only tenant + existence are checked.
    Reserved for endpoints (like peer validation) whose whole point is
    that the caller does NOT own the project — those endpoints must
    enforce their own correct access rule instead.
    """
    repo = ProjectRepository(db, ctx)
    project = await repo.get_by_id(project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if require_view_access:
        is_owner = project.owner_id == ctx.user_id
        is_staff = ctx.role in STAFF_ROLES
        if not is_owner and not is_staff:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    return project
