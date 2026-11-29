import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import not_found
from app.modules.access import service as access
from app.modules.access.catalog import ROLES
from app.modules.access.deps import client_ip, require
from app.modules.access.matrix import MATRIX, ROLE_COLUMNS
from app.modules.access.models import Role, RoleAssignment
from app.modules.access.service import AccessContext
from app.modules.identity import service as identity
from app.modules.identity.models import UserAccount
from app.modules.people.models import Person

router = APIRouter(prefix="/access", tags=["papéis"])


class AssignmentIn(BaseModel):
    account_id: uuid.UUID
    role: str
    scope_type: str = "church"
    scope_id: int | None = None
    ends_at: datetime | None = None


class AssignmentOut(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    person_name: str
    role: str
    role_name: str
    scope_type: str
    scope_id: int | None
    status: str
    ends_at: datetime | None


def _out(db: Session, assignment: RoleAssignment) -> AssignmentOut:
    account = identity.get_account(db, assignment.account_id)
    assert account is not None
    person = db.get(Person, account.person_id)
    role_row = db.get(Role, assignment.role_id)
    assert role_row is not None
    role = ROLES[role_row.key]
    return AssignmentOut(
        id=assignment.public_id,
        account_id=account.public_id,
        person_name=person.display_name if person else "",
        role=role.key,
        role_name=role.name,
        scope_type=assignment.scope_type,
        scope_id=assignment.scope_id,
        status=assignment.status,
        ends_at=assignment.ends_at,
    )


def _assignment(db: Session, public_id: uuid.UUID) -> RoleAssignment:
    assignment = db.scalar(select(RoleAssignment).where(RoleAssignment.public_id == public_id))
    if assignment is None:
        raise not_found("Atribuição não encontrada.")
    return assignment


@router.get("/catalog")
def catalog(ctx: AccessContext = Depends(require("access_admin.read"))) -> dict:
    return {
        "roles": [
            {
                "key": r.key,
                "name": r.name,
                "sensitive": r.sensitive,
                "requires_mfa": r.requires_mfa,
                "implicit": r.implicit,
                "allowed_scopes": list(r.allowed_scopes),
            }
            for r in ROLES.values()
        ],
        "columns": list(ROLE_COLUMNS),
        "matrix": [{"key": key, "label": label, "cells": list(cells)} for key, (label, cells) in MATRIX.items()],
    }


@router.get("/accounts")
def search_accounts(q: str = "", db: Session = Depends(get_db), ctx: AccessContext = Depends(require("access_admin.read"))) -> list[dict]:
    stmt = (
        select(UserAccount, Person).join(Person, Person.id == UserAccount.person_id).where(UserAccount.is_active.is_(True)).order_by(Person.full_name).limit(20)
    )
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Person.full_name.ilike(like), UserAccount.email.ilike(like)))
    return [{"account_id": str(a.public_id), "name": p.display_name, "email": a.email} for a, p in db.execute(stmt)]


@router.get("/assignments")
def list_assignments(
    account_id: uuid.UUID | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("access_admin.read"))
) -> list[AssignmentOut]:
    internal = None
    if account_id is not None:
        account = identity.get_account_by_public_id(db, account_id)
        if account is None:
            raise not_found("Conta não encontrada.")
        internal = account.id
    return [_out(db, a) for a, _ in access.list_assignments(db, internal)]


@router.post("/assignments", status_code=201)
def create_assignment(
    body: AssignmentIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("access_admin.write"))
) -> AssignmentOut:
    account = identity.get_account_by_public_id(db, body.account_id)
    if account is None:
        raise not_found("Conta não encontrada.")
    assignment = access.assign_role(
        db, ctx, account_id=account.id, role_key=body.role, scope_type=body.scope_type, scope_id=body.scope_id, ends_at=body.ends_at, ip=client_ip(request)
    )
    db.commit()
    return _out(db, assignment)


@router.post("/assignments/{assignment_id}/approve")
def approve(
    assignment_id: uuid.UUID, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("access_admin.approve"))
) -> AssignmentOut:
    assignment = access.approve_assignment(db, ctx, _assignment(db, assignment_id).id, ip=client_ip(request))
    db.commit()
    return _out(db, assignment)


@router.delete("/assignments/{assignment_id}")
def revoke(
    assignment_id: uuid.UUID, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("access_admin.write"))
) -> AssignmentOut:
    assignment = access.revoke_assignment(db, ctx, _assignment(db, assignment_id).id, ip=client_ip(request))
    db.commit()
    return _out(db, assignment)
