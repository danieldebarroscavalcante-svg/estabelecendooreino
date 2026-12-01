"""MER HOME groups, hierarchy, public map and join requests (F1-20, F1-22).

Reach comes from the matrix row "Células e participantes":
- visitors see the public map, with an approximate point (note 4);
- members see their own groups;
- the leader reads and edits their group, and the supervisor their network or supervision;
- the secretariat reads everything, and pastors also write.
"""

import uuid
from datetime import date, time
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core import ratelimit
from app.core.db import get_db
from app.core.errors import AppError, bad_request, forbidden, not_found
from app.modules.access.deps import client_ip, get_access, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.cells import reports
from app.modules.cells import service as cells
from app.modules.cells.models import Cell, CellNetwork, CellSupervision
from app.modules.outbox import service as outbox
from app.modules.people import records, reviews
from app.modules.people import service as people

router = APIRouter(prefix="/cells", tags=["MER HOME"])
public_router = APIRouter(prefix="/public/cells", tags=["público"])
me_router = APIRouter(prefix="/me", tags=["perfil"])

JOIN_LIMIT_PER_HOUR = 5


class Location(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class CellIn(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    meeting_weekday: int | None = Field(default=None, ge=0, le=6)
    meeting_time: time | None = None
    cep: str | None = Field(default=None, max_length=9)
    street: str | None = Field(default=None, max_length=150)
    number: str | None = Field(default=None, max_length=20)
    complement: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    status: Literal["ativa", "multiplicando", "pausada"] | None = None
    accepts_visitors: bool | None = None
    supervision_id: str | None = None
    parent_cell_id: str | None = None
    location: Location | None = None


class GroupIn(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    network_id: str | None = None
    is_active: bool | None = None


class MemberIn(BaseModel):
    person_id: str
    role: Literal["participante", "anfitriao", "auxiliar", "visitante"] = "participante"


class LeaderIn(BaseModel):
    person_id: str


class JoinIn(BaseModel):
    message: str | None = Field(default=None, max_length=500)


class PublicJoinIn(BaseModel):
    full_name: str = Field(min_length=3, max_length=150)
    phone: str = Field(max_length=20)
    email: EmailStr | None = None
    message: str | None = Field(default=None, max_length=500)
    contact_consent: bool
    website: str = ""


class ForwardIn(BaseModel):
    cell_id: str


class ReportVisitor(BaseModel):
    full_name: str = Field(max_length=150)
    phone: str | None = Field(default=None, max_length=20)
    contact_consent: bool = False


class ReportIn(BaseModel):
    client_id: uuid.UUID
    held_on: date
    present: list[str] = Field(default_factory=list, max_length=300)
    visitors: list[ReportVisitor] = Field(default_factory=list, max_length=30)
    offering_amount: Decimal | None = Field(default=None, max_digits=10, decimal_places=2)
    notes: str | None = Field(default=None, max_length=1000)


# --- helpers --------------------------------------------------------------------------------


def _group_id(db: Session, model: type[CellNetwork] | type[CellSupervision], public_id: str | None) -> int | None:
    if public_id is None:
        return None
    uid = records._uuid(public_id)
    found = db.query(model).filter_by(public_id=uid).one_or_none() if uid else None
    if found is None:
        raise bad_request("invalid_group", "Rede ou supervisão não encontrada.")
    return found.id


def _cell_id(db: Session, public_id: str | None) -> int | None:
    return None if public_id is None else cells.by_public_id(db, public_id).id


def _summary(db: Session, cell: Cell, leaders: dict[int, list], extra: dict | None = None) -> dict:
    supervision = db.get(CellSupervision, cell.supervision_id) if cell.supervision_id else None
    network = db.get(CellNetwork, supervision.network_id) if supervision and supervision.network_id else None
    return {
        "id": str(cell.public_id),
        "name": cell.name,
        "meeting": cells.meeting_label(cell),
        "meeting_weekday": cell.meeting_weekday,
        "meeting_time": cell.meeting_time,
        "district": cell.district,
        "status": cell.status,
        "accepts_visitors": cell.accepts_visitors,
        "supervision": {"id": str(supervision.public_id), "name": supervision.name} if supervision else None,
        "network": {"id": str(network.public_id), "name": network.name} if network else None,
        "leaders": [p.display_name for p in leaders.get(cell.id, [])],
        "has_location": cell.latitude is not None,
        **(extra or {}),
    }


def _full_write(db: Session, ctx: AccessContext) -> None:
    """Creates groups, sets leaders and the hierarchy: pastors (whole church)."""
    if not ctx.church_wide("cells.write"):
        raise forbidden()


def _reach(db: Session, ctx: AccessContext, permission: str, cell: Cell) -> None:
    if not cells.can_reach(db, ctx, permission, cell):
        raise not_found("Grupo não encontrado.")


# --- hierarchy ------------------------------------------------------------------------------


@router.get("/meta")
def meta(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.read"))) -> dict:
    """The label of the groups and the hierarchy levels in use (screens hide unused levels)."""
    return {
        "label": cells.label(db),
        "networks": [{"id": str(n.public_id), "name": n.name, "is_active": n.is_active} for n in cells.networks(db)],
        "supervisions": [
            {
                "id": str(s.public_id),
                "name": s.name,
                "is_active": s.is_active,
                "network_id": str(db.get(CellNetwork, s.network_id).public_id) if s.network_id else None,
            }
            for s in cells.supervisions(db)
        ],
        "can_manage": ctx.church_wide("cells.write"),
    }


@router.post("/networks", status_code=201)
def create_network(body: GroupIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    _full_write(db, ctx)
    network = cells.save_network(db, body.model_dump(exclude_unset=True))
    audit.record(db, actor_account_id=ctx.account_id, action="cell_network.create", entity="cell_network", entity_id=network.id, ip=client_ip(request))
    db.commit()
    return {"id": str(network.public_id), "name": network.name}


@router.patch("/networks/{network_id}")
def update_network(network_id: str, body: GroupIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    _full_write(db, ctx)
    network = db.get(CellNetwork, _group_id(db, CellNetwork, network_id))
    cells.save_network(db, body.model_dump(exclude_unset=True), network)
    db.commit()
    return {"id": network_id, "name": network.name}


@router.post("/supervisions", status_code=201)
def create_supervision(body: GroupIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    _full_write(db, ctx)
    data = body.model_dump(exclude_unset=True)
    if "network_id" in data:
        data["network_id"] = _group_id(db, CellNetwork, data["network_id"])
    supervision = cells.save_supervision(db, data)
    audit.record(
        db, actor_account_id=ctx.account_id, action="cell_supervision.create", entity="cell_supervision", entity_id=supervision.id, ip=client_ip(request)
    )
    db.commit()
    return {"id": str(supervision.public_id), "name": supervision.name}


@router.patch("/supervisions/{supervision_id}")
def update_supervision(supervision_id: str, body: GroupIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    _full_write(db, ctx)
    supervision = db.get(CellSupervision, _group_id(db, CellSupervision, supervision_id))
    data = body.model_dump(exclude_unset=True)
    if "network_id" in data:
        data["network_id"] = _group_id(db, CellNetwork, data["network_id"])
    cells.save_supervision(db, data, supervision)
    db.commit()
    return {"id": supervision_id, "name": supervision.name}


# --- groups ---------------------------------------------------------------------------------


@router.get("")
def list_cells(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.read"))) -> list[dict]:
    scope = cells.cell_ids_in_scope(db, ctx, "cells.read")
    items = cells.list_cells(db, scope)
    leaders = cells.leaders_by_cell(db, {c.id for c in items})
    pending = {c.id: 0 for c in items}
    for _join, cell, _ in cells.requests_for(db, scope):
        pending[cell.id] = pending.get(cell.id, 0) + 1
    counts = {c.id: len(cells.members(db, c)) for c in items}
    return [_summary(db, c, leaders, {"members": counts[c.id], "pending_requests": pending.get(c.id, 0)}) for c in items]


@router.post("", status_code=201)
def create_cell(body: CellIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    _full_write(db, ctx)
    data = body.model_dump(exclude_unset=True)
    data["supervision_id"] = _group_id(db, CellSupervision, data.get("supervision_id"))
    data["parent_cell_id"] = _cell_id(db, data.get("parent_cell_id"))
    if "location" in data and data["location"] is not None:
        data["location"] = body.location.model_dump() if body.location else None
    cell = cells.save_cell(db, data)
    audit.record(db, actor_account_id=ctx.account_id, action="cell.create", entity="cell", entity_id=cell.id, ip=client_ip(request))
    db.commit()
    return _summary(db, cell, {})


@router.get("/requests")
def list_requests(
    status: Literal["pendente", "aceito", "encaminhado", "recusado"] = "pendente",
    db: Session = Depends(get_db),
    ctx: AccessContext = Depends(require("cells.write")),
) -> list[dict]:
    scope = cells.cell_ids_in_scope(db, ctx, "cells.write")
    return [
        {
            "id": str(r.public_id),
            "cell": {"id": str(c.public_id), "name": c.name},
            "name": p.display_name,
            "phone": p.phone,
            "email": p.email,
            "message": r.message,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r, c, p in cells.requests_for(db, scope, status)
    ]


def _request_in_reach(db: Session, ctx: AccessContext, request_id: str):
    join = cells.get_request(db, request_id)
    cell = db.get(Cell, join.cell_id)
    assert cell is not None
    _reach(db, ctx, "cells.write", cell)
    return join, cell


@router.post("/requests/{request_id}/accept")
def accept_request(request_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    """The exact address goes to the person by e-mail now, and the leader also sees it to send by WhatsApp."""
    join, cell = _request_in_reach(db, ctx, request_id)
    cells.accept(db, join, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="cell_join.accept", entity="cell", entity_id=cell.id, ip=client_ip(request))
    outbox.commit(db)
    return {"ok": True, "address": cells.address_text(cell), "meeting": cells.meeting_label(cell)}


@router.post("/requests/{request_id}/forward")
def forward_request(
    request_id: str, body: ForwardIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))
) -> dict:
    """Points the person to another group, for example one closer to home."""
    join, cell = _request_in_reach(db, ctx, request_id)
    target = cells.by_public_id(db, body.cell_id)
    cells.forward(db, join, target, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="cell_join.forward", entity="cell", entity_id=cell.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.post("/requests/{request_id}/decline")
def decline_request(request_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    join, cell = _request_in_reach(db, ctx, request_id)
    cells.decline(db, join, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="cell_join.decline", entity="cell", entity_id=cell.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.get("/reports/overview")
def reports_overview(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cell_reports.read"))) -> list[dict]:
    """Which groups sent the report of their last meeting (supervisors, secretariat, pastors)."""
    scope = cells.cell_ids_in_scope(db, ctx, "cell_reports.read")
    leaders = cells.leaders_by_cell(db, {c.id for c in cells.list_cells(db, scope)})
    return [
        {
            **_summary(db, o.cell, leaders),
            "last_report": o.last.held_on if o.last else None,
            "last_present": o.last_present,
            "last_visitors": o.last.visitors_count if o.last else None,
            "missing_last_week": o.missing_last_week,
        }
        for o in reports.overview(db, scope)
    ]


@router.get("/{cell_id}")
def get_cell(cell_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.read"))) -> dict:
    cell = cells.by_public_id(db, cell_id)
    _reach(db, ctx, "cells.read", cell)
    leaders = cells.leaders_by_cell(db, {cell.id})
    can_edit = cells.can_reach(db, ctx, "cells.write", cell) and ctx.has_any("cells.write")
    # A participant (reach "own") sees the group but not the list of the other participants;
    # leaders and supervisors (write reach) and the whole-church readers do.
    staff = cells.cell_ids_in_scope(db, ctx, "cells.read") is None or (ctx.has_any("cells.write") and cells.can_reach(db, ctx, "cells.write", cell))
    detail = _summary(db, cell, leaders)
    detail.update(
        {
            "description": cell.description,
            "address": {
                "cep": cell.cep,
                "street": cell.street,
                "number": cell.number,
                "complement": cell.complement,
                "district": cell.district,
                "city": cell.city,
            },
            "location": {"latitude": float(cell.latitude), "longitude": float(cell.longitude)} if cell.latitude is not None else None,
            "parent_cell": None,
            "can_edit": can_edit,
            "can_manage": ctx.church_wide("cells.write"),
            "leader_ids": [str(p.public_id) for p in leaders.get(cell.id, [])],
            "members": [
                {
                    "id": str(row.person.public_id),
                    "name": row.person.display_name,
                    "role": row.membership.role,
                    "role_label": cells.MEMBER_ROLES[row.membership.role],
                    "phone": row.person.phone,
                    "joined_on": row.membership.joined_on,
                }
                for row in cells.members(db, cell)
            ]
            if staff
            else None,
        }
    )
    if cell.parent_cell_id:
        parent = db.get(Cell, cell.parent_cell_id)
        detail["parent_cell"] = {"id": str(parent.public_id), "name": parent.name} if parent else None
    return detail


@router.patch("/{cell_id}")
def update_cell(cell_id: str, body: CellIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    """The leader edits day, time, address and the map point; the hierarchy stays with the pastors."""
    cell = cells.by_public_id(db, cell_id)
    _reach(db, ctx, "cells.write", cell)
    data = body.model_dump(exclude_unset=True)
    hierarchy = {"supervision_id", "parent_cell_id", "status"} & set(data)
    if hierarchy and not ctx.church_wide("cells.write"):
        raise forbidden("A situação e a hierarquia do grupo são definidas pelos pastores.")
    if "supervision_id" in data:
        data["supervision_id"] = _group_id(db, CellSupervision, data["supervision_id"])
    if "parent_cell_id" in data:
        data["parent_cell_id"] = _cell_id(db, data["parent_cell_id"])
    if "location" in data:
        data["location"] = body.location.model_dump() if body.location else None
    cells.save_cell(db, data, cell)
    audit.record(
        db, actor_account_id=ctx.account_id, action="cell.update", entity="cell", entity_id=cell.id, ip=client_ip(request), details={"fields": sorted(data)}
    )
    db.commit()
    return get_cell(cell_id, db, ctx)


@router.get("/{cell_id}/candidates")
def candidates(cell_id: str, q: str = "", db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> list[dict]:
    """Find someone to add to the group. Shows only the name, like the reception search."""
    cell = cells.by_public_id(db, cell_id)
    _reach(db, ctx, "cells.write", cell)
    if len(q.strip()) < 2:
        return []
    current = {row.person.id for row in cells.members(db, cell)}
    rows, _ = records.search(db, q, limit=10)
    return [{"id": str(p.public_id), "name": p.display_name, "member": p.id in current} for p, _ in rows]


@router.post("/{cell_id}/members", status_code=201)
def add_member(cell_id: str, body: MemberIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    cell = cells.by_public_id(db, cell_id)
    _reach(db, ctx, "cells.write", cell)
    person = records.by_public_id(db, body.person_id)
    cells.add_member(db, cell, person, body.role, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="cell.add_member", entity="cell", entity_id=cell.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.delete("/{cell_id}/members/{person_id}")
def remove_member(cell_id: str, person_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    cell = cells.by_public_id(db, cell_id)
    _reach(db, ctx, "cells.write", cell)
    person = records.by_public_id(db, person_id)
    cells.remove_member(db, cell, person, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="cell.remove_member", entity="cell", entity_id=cell.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.post("/{cell_id}/leaders", status_code=201)
def add_leader(cell_id: str, body: LeaderIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    _full_write(db, ctx)
    cell = cells.by_public_id(db, cell_id)
    person = records.by_public_id(db, body.person_id)
    cells.add_leader(db, ctx, cell, person, client_ip(request))
    db.commit()
    return {"ok": True}


@router.delete("/{cell_id}/leaders/{person_id}")
def remove_leader(cell_id: str, person_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cells.write"))) -> dict:
    _full_write(db, ctx)
    cell = cells.by_public_id(db, cell_id)
    person = records.by_public_id(db, person_id)
    cells.remove_leader(db, ctx, cell, person, client_ip(request))
    db.commit()
    return {"ok": True}


@router.post("/{cell_id}/join", status_code=201)
def join_as_user(cell_id: str, body: JoinIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> dict:
    """Someone signed in asks to join a group from the map."""
    cell = cells.by_public_id(db, cell_id)
    person = people.get_person(db, ctx.person_id)
    assert person is not None
    cells.open_request(db, cell, person, body.message)
    db.commit()
    return {"ok": True}


# --- public map and participant view --------------------------------------------------------


@public_router.get("")
def public_map(db: Session = Depends(get_db)) -> dict:
    """Groups open to visitors: approximate point (a few blocks), day, time and district. Never the address."""
    items = [c for c in cells.list_cells(db, None, include_paused=False) if c.accepts_visitors]
    return {
        "label": cells.label(db),
        "items": [
            {
                "id": str(c.public_id),
                "name": c.name,
                "meeting": cells.meeting_label(c),
                "district": c.district,
                "latitude": float(c.public_latitude) if c.public_latitude is not None else None,
                "longitude": float(c.public_longitude) if c.public_longitude is not None else None,
            }
            for c in items
        ],
    }


@public_router.post("/{cell_id}/join", status_code=202)
def join_public(cell_id: str, body: PublicJoinIn, request: Request, db: Session = Depends(get_db)) -> dict:
    """A visitor without an account asks to join. They become a visitor in the registration queue too."""
    ip = client_ip(request)
    if ip and not ratelimit.allow(f"cell-join-ip:{ip}", JOIN_LIMIT_PER_HOUR, 3600):
        raise AppError(429, "too_many", "Recebemos vários pedidos deste aparelho. Tente de novo mais tarde.")
    if body.website:
        return {"ok": True}
    if not body.contact_consent:
        raise bad_request("consent_required", "Para o líder procurar você, marque a autorização de contato.")
    cell = cells.by_public_id(db, cell_id)
    person = reviews.create_visitor(
        db,
        full_name=body.full_name,
        phone=body.phone,
        email=body.email,
        source="mer_home",
        title=f"Pediu para participar do {cells.label(db)} {cell.name} pelo mapa",
        details={"message": (body.message or "").strip() or None, "cell": cell.name},
        ip=ip,
    )
    cells.open_request(db, cell, person, body.message)
    audit.record(db, actor_account_id=None, action="cell_join.public", entity="cell", entity_id=cell.id, ip=ip)
    db.commit()
    return {"ok": True}


@me_router.get("/cells")
def my_cells(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> dict:
    """The person's own groups, with the address (participants know where they meet)."""
    mine = cells.cells_of(db, ctx.person_id)
    leaders = cells.leaders_by_cell(db, {c.id for c, _ in mine})
    return {
        "label": cells.label(db),
        "items": [
            {
                **_summary(db, c, leaders),
                "role": m.role,
                "role_label": cells.MEMBER_ROLES[m.role],
                "address": cells.address_text(c),
                "joined_on": m.joined_on,
                "description": c.description,
            }
            for c, m in mine
        ],
    }


# --- weekly report (F1-21) ------------------------------------------------------------------


def _reports_reader(ctx: AccessContext = Depends(get_access)) -> AccessContext:
    """The leader only writes reports in the matrix (E·c) but sees the history of their own group."""
    if ctx.legal_pending:
        raise AppError(428, "legal_pending", "Leia e aceite os termos para continuar.")
    if not (ctx.has_any("cell_reports.read") or ctx.has_any("cell_reports.write")):
        raise forbidden()
    return ctx


def _report_reach(db: Session, ctx: AccessContext, cell: Cell, write: bool) -> None:
    allowed = cells.cell_ids_in_scope(db, ctx, "cell_reports.write")
    if allowed is None or cell.id in allowed:
        return
    if not write:
        readable = cells.cell_ids_in_scope(db, ctx, "cell_reports.read")
        if readable is None or cell.id in readable:
            return
    raise not_found("Grupo não encontrado.")


@router.get("/{cell_id}/report")
def report_draft(cell_id: str, held_on: date | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cell_reports.write"))) -> dict:
    """What the phone needs to send the report: participants pre-marked as in the last meeting."""
    cell = cells.by_public_id(db, cell_id)
    _report_reach(db, ctx, cell, write=True)
    draft = reports.draft(db, cell, held_on)
    return {
        "cell": {"id": str(cell.public_id), "name": cell.name, "meeting": cells.meeting_label(cell)},
        "label": cells.label(db),
        "held_on": draft.held_on,
        "already_sent": draft.already_sent,
        "offering_amount": draft.offering_amount,
        "notes": draft.notes,
        "people": [{"id": str(p.public_id), "name": p.display_name, "role": role, "present": pre} for p, role, pre in draft.people],
    }


@router.post("/{cell_id}/reports")
def submit_report(
    cell_id: str, body: ReportIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("cell_reports.write"))
) -> dict:
    cell = cells.by_public_id(db, cell_id)
    _report_reach(db, ctx, cell, write=True)
    present = set()
    for public_id in body.present:
        present.add(records.by_public_id(db, public_id).id)
    result = reports.submit(
        db,
        cell,
        client_id=body.client_id,
        held_on=body.held_on,
        present=present,
        visitors=[reports.VisitorIn(v.full_name, v.phone, v.contact_consent) for v in body.visitors],
        offering_amount=body.offering_amount,
        notes=body.notes,
        actor_account_id=ctx.account_id,
    )
    if result.created or result.new_people:
        audit.record(
            db, actor_account_id=ctx.account_id, action="cell_report.submit", entity="cell_meeting", entity_id=result.meeting.id, ip=client_ip(request)
        )
    db.commit()
    return {"ok": True, "held_on": result.meeting.held_on, "created": result.created, "present": len(present)}


@router.get("/{cell_id}/reports")
def report_history(cell_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(_reports_reader)) -> list[dict]:
    cell = cells.by_public_id(db, cell_id)
    _report_reach(db, ctx, cell, write=False)
    return [
        {"id": str(r.meeting.public_id), "held_on": r.meeting.held_on, "present": r.present, "visitors": r.meeting.visitors_count, "notes": r.meeting.notes}
        for r in reports.history(db, cell)
    ]
