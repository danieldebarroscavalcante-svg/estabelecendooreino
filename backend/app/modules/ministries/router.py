"""Ministries, functions, members and leaders (F1-24).

Reach comes from the matrix row "Ministérios e membros":
- members and volunteers see their own ministries;
- the ministry leader reads and edits their ministry (and its departments);
- the secretariat and pastors edit every ministry, and the senior pastor also approves.
"""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import forbidden, not_found
from app.modules.access.deps import client_ip, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.ministries import service as ministries
from app.modules.ministries.models import Ministry
from app.modules.people import records

router = APIRouter(prefix="/ministries", tags=["ministérios"])
me_router = APIRouter(prefix="/me", tags=["perfil"])


class MinistryIn(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None
    parent_id: str | None = None


class FunctionIn(BaseModel):
    name: str | None = Field(default=None, max_length=60)
    is_active: bool | None = None


class MemberIn(BaseModel):
    person_id: str
    function_ids: list[str] = Field(default_factory=list, max_length=20)


class MemberFunctionsIn(BaseModel):
    function_ids: list[str] = Field(default_factory=list, max_length=20)


class LeaderIn(BaseModel):
    person_id: str


def _full(ctx: AccessContext, permission: str) -> bool:
    return any(
        g.permission == permission and not g.notes and (g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church")) for g in ctx.grants
    )


def _manage(ctx: AccessContext) -> None:
    """Create ministries and set leaders: whole-church write (secretariat and pastors)."""
    if not _full(ctx, "ministries.write"):
        raise forbidden()


def _reach(db: Session, ctx: AccessContext, permission: str, ministry: Ministry) -> None:
    if not ministries.can_reach(db, ctx, permission, ministry):
        raise not_found("Ministério não encontrado.")


def _function_ids(db: Session, ministry: Ministry, public_ids: list[str]) -> list[int]:
    return [ministries.function_by_public_id(db, ministry, fid).id for fid in public_ids]


def _summary(db: Session, ministry: Ministry, leaders: dict, counts: dict | None = None) -> dict:
    parent = db.get(Ministry, ministry.parent_id) if ministry.parent_id else None
    return {
        "id": str(ministry.public_id),
        "name": ministry.name,
        "kind": ministry.kind,
        "description": ministry.description,
        "is_active": ministry.is_active,
        "parent": {"id": str(parent.public_id), "name": parent.name} if parent else None,
        "leaders": [p.display_name for _, p in leaders.get(ministry.id, [])],
        "functions": [{"id": str(f.public_id), "name": f.name} for f in ministries.functions(db, ministry.id)],
        "members": (counts or {}).get(ministry.id),
    }


@router.get("")
def list_ministries(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.read"))) -> dict:
    scope = ministries.ministry_ids_in_scope(db, ctx, "ministries.read")
    items = ministries.list_ministries(db, scope)
    leaders = ministries.leaders_by_ministry(db, {m.id for m in items})
    counts = {m.id: len(ministries.members(db, m)) for m in items}
    return {"can_manage": _full(ctx, "ministries.write"), "items": [_summary(db, m, leaders, counts) for m in items]}


@router.post("", status_code=201)
def create_ministry(body: MinistryIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))) -> dict:
    _manage(ctx)
    data = body.model_dump(exclude_unset=True)
    if "parent_id" in data:
        data["parent_id"] = ministries.by_public_id(db, data["parent_id"]).id if data["parent_id"] else None
    ministry = ministries.save_ministry(db, data)
    audit.record(db, actor_account_id=ctx.account_id, action="ministry.create", entity="ministry", entity_id=ministry.id, ip=client_ip(request))
    db.commit()
    return _summary(db, ministry, {})


@router.get("/{ministry_id}")
def get_ministry(ministry_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.read"))) -> dict:
    ministry = ministries.by_public_id(db, ministry_id)
    _reach(db, ctx, "ministries.read", ministry)
    leaders = ministries.leaders_by_ministry(db, {ministry.id})
    can_edit = ctx.has_any("ministries.write") and ministries.can_reach(db, ctx, "ministries.write", ministry)
    # A member (reach "own") sees the ministry and who leads it, not the list with phones.
    staff = can_edit or ministries.ministry_ids_in_scope(db, ctx, "ministries.read") is None
    detail = _summary(db, ministry, leaders)
    detail.update(
        {
            "can_edit": can_edit,
            "can_manage": _full(ctx, "ministries.write"),
            "leader_ids": [str(p.public_id) for _, p in leaders.get(ministry.id, [])],
            "all_functions": [
                {"id": str(f.public_id), "name": f.name, "is_active": f.is_active} for f in ministries.functions(db, ministry.id, active_only=False)
            ]
            if can_edit
            else None,
            "departments": [{"id": str(d.public_id), "name": d.name} for d in ministries.list_ministries(db, None) if d.parent_id == ministry.id],
            "members": [
                {
                    "id": str(m.person.public_id),
                    "name": m.person.display_name,
                    "phone": m.person.phone,
                    "joined_on": m.membership.joined_on,
                    "functions": [{"id": str(f.public_id), "name": f.name} for f in m.functions],
                }
                for m in ministries.members(db, ministry)
            ]
            if staff
            else None,
        }
    )
    return detail


@router.patch("/{ministry_id}")
def update_ministry(
    ministry_id: str, body: MinistryIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))
) -> dict:
    ministry = ministries.by_public_id(db, ministry_id)
    _reach(db, ctx, "ministries.write", ministry)
    data = body.model_dump(exclude_unset=True)
    if ({"is_active", "parent_id"} & set(data)) and not _full(ctx, "ministries.write"):
        raise forbidden("Ativar, desativar e organizar departamentos fica com a secretaria e os pastores.")
    if "parent_id" in data:
        data["parent_id"] = ministries.by_public_id(db, data["parent_id"]).id if data["parent_id"] else None
    ministries.save_ministry(db, data, ministry)
    audit.record(db, actor_account_id=ctx.account_id, action="ministry.update", entity="ministry", entity_id=ministry.id, ip=client_ip(request))
    db.commit()
    return get_ministry(ministry_id, db, ctx)


@router.post("/{ministry_id}/functions", status_code=201)
def create_function(ministry_id: str, body: FunctionIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))) -> dict:
    ministry = ministries.by_public_id(db, ministry_id)
    _reach(db, ctx, "ministries.write", ministry)
    function = ministries.save_function(db, ministry, body.model_dump(exclude_unset=True))
    db.commit()
    return {"id": str(function.public_id), "name": function.name, "is_active": function.is_active}


@router.patch("/{ministry_id}/functions/{function_id}")
def update_function(
    ministry_id: str, function_id: str, body: FunctionIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))
) -> dict:
    ministry = ministries.by_public_id(db, ministry_id)
    _reach(db, ctx, "ministries.write", ministry)
    function = ministries.function_by_public_id(db, ministry, function_id)
    ministries.save_function(db, ministry, body.model_dump(exclude_unset=True), function)
    db.commit()
    return {"id": str(function.public_id), "name": function.name, "is_active": function.is_active}


@router.get("/{ministry_id}/candidates")
def candidates(ministry_id: str, q: str = "", db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))) -> list[dict]:
    """Find someone to add. Shows only the name, like the reception search."""
    ministry = ministries.by_public_id(db, ministry_id)
    _reach(db, ctx, "ministries.write", ministry)
    if len(q.strip()) < 2:
        return []
    current = {m.person.id for m in ministries.members(db, ministry)}
    rows, _ = records.search(db, q, limit=10)
    return [{"id": str(p.public_id), "name": p.display_name, "member": p.id in current} for p, _ in rows]


@router.post("/{ministry_id}/members", status_code=201)
def add_member(
    ministry_id: str, body: MemberIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))
) -> dict:
    ministry = ministries.by_public_id(db, ministry_id)
    _reach(db, ctx, "ministries.write", ministry)
    person = records.by_public_id(db, body.person_id)
    ministries.add_member(db, ministry, person, _function_ids(db, ministry, body.function_ids), ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="ministry.add_member", entity="ministry", entity_id=ministry.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.put("/{ministry_id}/members/{person_id}")
def set_member_functions(
    ministry_id: str, person_id: str, body: MemberFunctionsIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))
) -> dict:
    ministry = ministries.by_public_id(db, ministry_id)
    _reach(db, ctx, "ministries.write", ministry)
    person = records.by_public_id(db, person_id)
    ministries.update_member(db, ministry, person, _function_ids(db, ministry, body.function_ids))
    db.commit()
    return {"ok": True}


@router.delete("/{ministry_id}/members/{person_id}")
def remove_member(
    ministry_id: str, person_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))
) -> dict:
    ministry = ministries.by_public_id(db, ministry_id)
    _reach(db, ctx, "ministries.write", ministry)
    person = records.by_public_id(db, person_id)
    ministries.remove_member(db, ministry, person, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="ministry.remove_member", entity="ministry", entity_id=ministry.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.post("/{ministry_id}/leaders", status_code=201)
def add_leader(
    ministry_id: str, body: LeaderIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))
) -> dict:
    _manage(ctx)
    ministry = ministries.by_public_id(db, ministry_id)
    person = records.by_public_id(db, body.person_id)
    ministries.add_leader(db, ctx, ministry, person, client_ip(request))
    db.commit()
    return {"ok": True}


@router.delete("/{ministry_id}/leaders/{person_id}")
def remove_leader(
    ministry_id: str, person_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("ministries.write"))
) -> dict:
    _manage(ctx)
    ministry = ministries.by_public_id(db, ministry_id)
    person = records.by_public_id(db, person_id)
    ministries.remove_leader(db, ctx, ministry, person, client_ip(request))
    db.commit()
    return {"ok": True}


@me_router.get("/ministries")
def my_ministries(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> list[dict]:
    mine = ministries.ministries_of(db, ctx.person_id)
    leaders = ministries.leaders_by_ministry(db, {m.id for m in mine})
    result = []
    for ministry in mine:
        membership = ministries.active_membership(db, ministry, ctx.person_id)
        own = next((m for m in ministries.members(db, ministry) if m.membership.id == membership.id), None) if membership else None
        result.append({**_summary(db, ministry, leaders), "my_functions": [f.name for f in own.functions] if own else []})
    return result
