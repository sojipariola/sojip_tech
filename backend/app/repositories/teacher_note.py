

from app.core.repository import TenantRepository
from app.models.teacher_note import TeacherNote


class TeacherNoteRepository(TenantRepository[TeacherNote]):
    model = TeacherNote

    async def list_published_for_phase(
        self, phase: str, topic: str | None = None
    ) -> list[TeacherNote]:
        stmt = self._base_query().where(
            TeacherNote.phase == phase,
            TeacherNote.is_published.is_(True),
        )
        if topic is not None:
            stmt = stmt.where(TeacherNote.topic == topic)
        stmt = stmt.order_by(TeacherNote.created_at.desc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def list_for_tenant(
        self, include_drafts: bool = False, topic: str | None = None
    ) -> list[TeacherNote]:
        stmt = self._base_query()
        if not include_drafts:
            stmt = stmt.where(TeacherNote.is_published.is_(True))
        if topic is not None:
            stmt = stmt.where(TeacherNote.topic == topic)
        stmt = stmt.order_by(TeacherNote.phase.asc(), TeacherNote.created_at.desc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
