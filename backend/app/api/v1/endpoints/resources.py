"""
Resource Library endpoints.

Read access: any authenticated user in the tenant (published resources only,
unless the caller is a teacher/admin asking to include drafts).
Write access: teacher or admin role only — same policy as Teacher Notes.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_tenant_context, get_tenant_db
from app.core.tenant_context import TenantContext
from app.repositories.resource import ResourceRepository
from app.schemas.resource import ResourceCreate, ResourceRead, ResourceUpdate

router = APIRouter()

WRITE_ROLES = {"teacher", "admin"}


def _ensure_can_write(ctx: TenantContext) -> None:
    if ctx.role not in WRITE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers and admins can manage the resource library",
        )


@router.get("", response_model=list[ResourceRead])
async def list_resources(
    category: str | None = None,
    topic: str | None = None,
    include_drafts: bool = False,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """List resources visible to the caller, optionally filtered by category or topic."""
    repo = ResourceRepository(db, ctx)
    if include_drafts and ctx.role not in WRITE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers can view unpublished resources",
        )
    return await repo.list_for_tenant(include_drafts=include_drafts, category=category, topic=topic)


@router.get("/categories", response_model=list[str])
async def list_categories(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Distinct categories among published resources — for building a filter UI."""
    repo = ResourceRepository(db, ctx)
    resources = await repo.list_for_tenant(include_drafts=False)
    seen: list[str] = []
    for r in resources:
        if r.category not in seen:
            seen.append(r.category)
    return seen


@router.post("", response_model=ResourceRead, status_code=status.HTTP_201_CREATED)
async def create_resource(
    payload: ResourceCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    _ensure_can_write(ctx)
    repo = ResourceRepository(db, ctx)
    if await repo.get_by_slug(payload.slug) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A resource with slug '{payload.slug}' already exists",
        )
    resource = await repo.create(created_by=ctx.user_id, **payload.model_dump())
    await db.refresh(resource)
    return resource


@router.patch("/{resource_id}", response_model=ResourceRead)
async def update_resource(
    resource_id: UUID,
    payload: ResourceUpdate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    _ensure_can_write(ctx)
    repo = ResourceRepository(db, ctx)
    resource = await repo.get_by_id(resource_id)
    if resource is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(resource, field, value)
    await db.flush()
    await db.refresh(resource)
    return resource


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resource(
    resource_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    _ensure_can_write(ctx)
    repo = ResourceRepository(db, ctx)
    resource = await repo.get_by_id(resource_id)
    if resource is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found")
    await db.delete(resource)
    await db.flush()
