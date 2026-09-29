from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AuditEventRead(BaseModel):
    id: UUID
    created_at: datetime
    scope: str
    # An email for institution/self actions. For platform-operator actions
    # seen by an institution this is "SOJIP platform team" — an institution
    # is entitled to know its plan was changed, not which employee did it.
    actor: str
    action: str
    target_type: str
    target_id: UUID | None
    target_label: str
    tenant_id: UUID | None
    tenant_name: str | None = None
    detail: dict
