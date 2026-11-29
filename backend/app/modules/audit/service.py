from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import scrub
from app.modules.audit.models import AuditLog


def record(
    db: Session,
    *,
    actor_account_id: int | None,
    action: str,
    entity: str,
    entity_id: int | None = None,
    sensitivity: str = "geral",
    ip: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_account_id=actor_account_id,
        action=action,
        entity=entity,
        entity_id=entity_id,
        sensitivity=sensitivity,
        ip=ip,
        details=scrub(details or {}),
    )
    db.add(entry)
    return entry


def list_entries(
    db: Session,
    *,
    sensitivities: set[str] | None = None,
    entity: str | None = None,
    entity_id: int | None = None,
    actor_account_id: int | None = None,
    limit: int = 100,
    before_id: int | None = None,
) -> list[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 500))
    if sensitivities is not None:
        stmt = stmt.where(AuditLog.sensitivity.in_(sensitivities))
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if actor_account_id is not None:
        stmt = stmt.where(AuditLog.actor_account_id == actor_account_id)
    if before_id is not None:
        stmt = stmt.where(AuditLog.id < before_id)
    return list(db.scalars(stmt))
