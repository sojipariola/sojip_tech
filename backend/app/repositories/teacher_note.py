from uuid import UUID

from sqlalchemy import or_

from app.core.repository import TenantRepository
from app.models.teacher_note import TeacherNote


class TeacherNoteRepository(TenantRepository[TeacherNote]):
    model = TeacherNote

    async def list_published_for_phase(
        self, phase: str, topic: str | None = None, *, student_user_id: UUID | None = None
    ) -> list[TeacherNote]:
        """
        Notes visible to a STUDENT for this phase: published, AND
        actually sent (sent_at set — see TeacherNote.sent_at's
        docstring), AND either sent to the whole class
        (recipient_user_ids NULL/empty) or specifically to this student.

        student_user_id is required to apply that last targeting rule.
        It's optional only so the odd internal caller that doesn't have
        a specific student in mind (there isn't one today) isn't forced
        to pass a meaningless value — every real student-facing call
        site passes it.
        """
        stmt = self._base_query().where(
            TeacherNote.phase == phase,
            TeacherNote.is_published.is_(True),
            TeacherNote.sent_at.is_not(None),
        )
        if topic is not None:
            stmt = stmt.where(TeacherNote.topic == topic)
        if student_user_id is not None:
            stmt = stmt.where(
                or_(
                    TeacherNote.recipient_user_ids.is_(None),
                    TeacherNote.recipient_user_ids == [],
                    TeacherNote.recipient_user_ids.contains([str(student_user_id)]),
                )
            )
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
