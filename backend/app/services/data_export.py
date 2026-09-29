"""
"Download my data": everything the platform holds about ONE person, as JSON.

Rule of thumb: it is YOUR data, and not anyone else's. Where another person is
involved the export keeps what was said to or about you and drops who said it —
a classmate's review of your idea appears as a review from "a classmate", a
teacher's feedback as feedback from "your teacher". (A person's own identity is
theirs to disclose; it isn't ours to hand to someone else via an export.)

Deliberately not included: the password hash and the stored GitHub token
(credentials, not data about you), and teacher notes you wrote (those belong to
your institution).
"""
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.artifact import Artifact
from app.models.audit_event import SCOPE_PLATFORM, AuditEvent
from app.models.game_score import GameScore
from app.models.project import Project
from app.models.remark import Remark
from app.models.tenant import Tenant
from app.models.user import User
from app.models.validation import PeerValidation

FORMAT_VERSION = 1


def _who(scope: str, is_you: bool) -> str:
    if is_you:
        return "you"
    if scope == SCOPE_PLATFORM:
        return "SOJIP platform team"
    return "an administrator of your institution"


def _remark_author(role: str | None) -> str:
    return "your teacher" if role in ("teacher", "admin") else "a classmate"


async def build_user_export(db: AsyncSession, user: User) -> dict:
    tenant = (await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))).scalar_one()

    projects = (await db.execute(
        select(Project).where(Project.owner_id == user.id).order_by(Project.created_at)
    )).scalars().all()
    project_ids: list[UUID] = [p.id for p in projects]

    artifacts_by_project: dict[UUID, list[Artifact]] = {pid: [] for pid in project_ids}
    remarks_by_project: dict[UUID, list[Remark]] = {pid: [] for pid in project_ids}
    reviews_by_project: dict[UUID, list[PeerValidation]] = {pid: [] for pid in project_ids}
    if project_ids:
        for a in (await db.execute(
            select(Artifact).where(Artifact.project_id.in_(project_ids))
            .order_by(Artifact.phase, Artifact.version)
        )).scalars():
            artifacts_by_project[a.project_id].append(a)
        for r in (await db.execute(
            select(Remark).where(Remark.project_id.in_(project_ids)).order_by(Remark.created_at)
        )).scalars():
            remarks_by_project[r.project_id].append(r)
        for v in (await db.execute(
            select(PeerValidation).where(PeerValidation.project_id.in_(project_ids))
            .order_by(PeerValidation.created_at)
        )).scalars():
            reviews_by_project[v.project_id].append(v)

    written_reviews = (await db.execute(
        select(PeerValidation).where(PeerValidation.validator_id == user.id)
        .order_by(PeerValidation.created_at)
    )).scalars().all()
    written_remarks = (await db.execute(
        select(Remark).where(Remark.author_id == user.id).order_by(Remark.created_at)
    )).scalars().all()
    scores = (await db.execute(
        select(GameScore).where(GameScore.user_id == user.id).order_by(GameScore.created_at)
    )).scalars().all()
    events = (await db.execute(
        select(AuditEvent).where(or_(
            AuditEvent.actor_id == user.id,
            (AuditEvent.target_type == "user") & (AuditEvent.target_id == user.id),
        )).order_by(AuditEvent.created_at)
    )).scalars().all()

    return {
        "about_this_file": (
            "Everything SOJIP holds about you. Other people's names are left out: feedback "
            "and reviews are shown as coming from 'a classmate' or 'your teacher'. Your "
            "password and stored GitHub token are not included (they are credentials, not "
            "data about you)."
        ),
        "format_version": FORMAT_VERSION,
        "exported_at": datetime.now(UTC),
        "account": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "skill_tier": user.skill_tier,
            "institution": tenant.name,
            "registered_at": user.created_at,
            "terms_accepted_at": user.terms_accepted_at,
            "terms_version": user.terms_version,
            "has_profile_picture": bool(user.avatar_path),
            "github_username": user.github_username,
            "github_connected_at": user.github_connected_at,
        },
        "projects": [
            {
                "id": p.id, "name": p.name, "description": p.description,
                "current_phase": p.current_phase, "tier": p.tier,
                "github_repo": p.github_repo, "created_at": p.created_at,
                "artifacts": [
                    {"phase": a.phase, "kind": a.kind, "version": a.version,
                     "is_current": a.is_current, "locked_at": a.locked_at,
                     "content": a.data, "saved_at": a.created_at}
                    for a in artifacts_by_project[p.id]
                ],
                "feedback_you_received": [
                    {"from": _remark_author(r.author_role), "about": r.field_path,
                     "kind": r.kind, "text": r.body, "at": r.created_at}
                    for r in remarks_by_project[p.id]
                ],
                "peer_reviews_you_received": [
                    {"from": "a classmate", "phase": v.phase, "comment": v.comment,
                     "at": v.created_at}
                    for v in reviews_by_project[p.id]
                ],
            }
            for p in projects
        ],
        "peer_reviews_you_wrote": [
            {"on": "a classmate's project", "phase": v.phase, "comment": v.comment,
             "at": v.created_at}
            for v in written_reviews
        ],
        "feedback_you_wrote": [
            {"kind": r.kind, "about": r.field_path, "text": r.body, "at": r.created_at}
            for r in written_remarks
        ],
        "game_scores": [
            {"game": s.game, "phase": s.phase, "correct": s.correct_count,
             "out_of": s.total_questions, "seconds": s.duration_seconds,
             "score": s.score, "at": s.created_at}
            for s in scores
        ],
        "account_activity": [
            {"at": e.created_at, "what": e.action, "by": _who(e.scope, e.actor_id == user.id),
             "details": e.detail}
            for e in events
        ],
    }
