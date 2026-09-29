from app.core.repository import TenantRepository
from app.models.resource import Resource


class ResourceRepository(TenantRepository[Resource]):
    model = Resource

    async def list_for_tenant(
        self, include_drafts: bool = False, category: str | None = None, topic: str | None = None,
    ) -> list[Resource]:
        stmt = self._base_query()
        if not include_drafts:
            stmt = stmt.where(Resource.is_published.is_(True))
        if category is not None:
            stmt = stmt.where(Resource.category == category)
        if topic is not None:
            stmt = stmt.where(Resource.topics.contains([topic]))
        stmt = stmt.order_by(
            Resource.category.asc(), Resource.sort_order.asc(), Resource.title.asc()
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_slug(self, slug: str) -> Resource | None:
        stmt = self._base_query().where(Resource.slug == slug)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
