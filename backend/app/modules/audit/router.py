from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.modules.access.deps import require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit

router = APIRouter(prefix="/audit", tags=["auditoria"])

# Note 15 of the matrix: the fiscal council sees only the financial trail.
FISCAL_COUNCIL_NOTE = 15


class AuditOut(BaseModel):
    id: int
    occurred_at: datetime
    actor_account_id: int | None
    action: str
    entity: str
    entity_id: int | None
    sensitivity: str
    details: dict


@router.get("")
def list_audit(
    entity: str | None = None,
    entity_id: int | None = None,
    before_id: int | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
    ctx: AccessContext = Depends(require("audit.read")),
) -> list[AuditOut]:
    sensitivities = {"financeiro"} if FISCAL_COUNCIL_NOTE in ctx.notes("audit.read") else None
    entries = audit.list_entries(db, sensitivities=sensitivities, entity=entity, entity_id=entity_id, before_id=before_id, limit=limit)
    return [AuditOut.model_validate(e, from_attributes=True) for e in entries]
