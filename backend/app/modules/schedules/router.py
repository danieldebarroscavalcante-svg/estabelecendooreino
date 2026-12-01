"""Schedules (F1-25, F1-26).

Matrix row "Escalas":
- the ministry leader sees, edits and approves the schedules of their ministry (and its departments);
- the secretariat and pastors see every schedule;
- whoever is scheduled confirms, declines, asks for a swap and tells when they are unavailable (note 6).
  That works on the person's own assignments, whatever role they hold.
"""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import not_found
from app.core.time import utcnow
from app.modules.access.deps import client_ip, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.ministries import service as ministries
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people import service as people
from app.modules.schedules import service as schedules
from app.modules.schedules.models import AvailabilityBlock, Schedule, ScheduleAssignment, SwapRequest
from app.modules.services import service as services

router = APIRouter(prefix="/schedules", tags=["escalas"])
me_router = APIRouter(prefix="/me", tags=["perfil"])

WEEKS_SHOWN = 8


class NeedIn(BaseModel):
    function_id: str
    quantity: int = Field(ge=0, le=50)


class TemplateIn(BaseModel):
    ministry_id: str
    service_template_id: str
    needs: list[NeedIn] = Field(default_factory=list, max_length=30)


class ScheduleIn(BaseModel):
    ministry_id: str
    service_id: str
    copy_previous: bool = True


class NeedsIn(BaseModel):
    needs: list[NeedIn] = Field(default_factory=list, max_length=30)


class AssignIn(BaseModel):
    person_id: str
    function_id: str


class DecisionIn(BaseModel):
    approve: bool


class RespondIn(BaseModel):
    action: str = Field(pattern="^(confirmar|recusar)$")
    reason: str | None = Field(default=None, max_length=200)


class SwapIn(BaseModel):
    colleague_id: str


class AnswerIn(BaseModel):
    accept: bool


class BlockIn(BaseModel):
    starts_on: date
    ends_on: date
    note: str | None = Field(default=None, max_length=120)


# --- reach ----------------------------------------------------------------------------------


def _scope(db: Session, ctx: AccessContext, permission: str) -> set[int] | None:
    """Ministries reached as staff. A volunteer's own grant (note 6) does not open the panel."""
    return ministries.ministry_ids_in_scope(db, ctx, permission, include_own=False)


def _ministry(db: Session, ctx: AccessContext, public_id: str, permission: str):
    ministry = ministries.by_public_id(db, public_id)
    scope = _scope(db, ctx, permission)
    if scope is not None and ministry.id not in scope:
        raise not_found("Ministério não encontrado.")
    return ministry


def _schedule(db: Session, ctx: AccessContext, public_id: str, permission: str) -> Schedule:
    schedule = schedules.schedule_by_public_id(db, public_id)
    scope = _scope(db, ctx, permission)
    if scope is not None and schedule.ministry_id not in scope:
        raise not_found("Escala não encontrada.")
    return schedule


def _can_edit(db: Session, ctx: AccessContext, ministry_id: int) -> bool:
    if not ctx.has_any("schedules.write"):
        return False
    scope = _scope(db, ctx, "schedules.write")
    return scope is None or ministry_id in scope


def _needs_in(db: Session, ministry, needs: list[NeedIn]) -> dict:
    return {str(ministries.function_by_public_id(db, ministry, n.function_id).id): n.quantity for n in needs}


# --- output ---------------------------------------------------------------------------------


def _function_out(db: Session, function_id: int) -> dict:
    function = ministries.function_by_id(db, function_id)
    assert function is not None
    return {"id": str(function.public_id), "name": function.name}


def _person_out(db: Session, person_id: int) -> dict:
    person = people.get_person(db, person_id)
    assert person is not None
    return {"id": str(person.public_id), "name": person.display_name}


def _service_out(service) -> dict:
    return {"id": str(service.public_id), "name": service.name, "starts_at": service.starts_at, "ends_at": service.ends_at, "status": service.status}


def _summary(db: Session, schedule: Schedule) -> dict:
    rows = schedules.assignments(db, schedule)
    active = [a for a in rows if a.status in schedules.ACTIVE]
    return {
        "id": str(schedule.public_id),
        "status": schedule.status,
        "needed": sum(schedule.needs.values()),
        "filled": len(active),
        "confirmed": sum(1 for a in active if a.status == "confirmado"),
        "declined": sum(1 for a in rows if a.status == "recusado"),
    }


def _swap_out(db: Session, swap: SwapRequest | None) -> dict | None:
    if swap is None:
        return None
    return {"id": str(swap.public_id), "status": swap.status, "colleague": _person_out(db, swap.colleague_person_id)}


def _detail(db: Session, ctx: AccessContext, schedule: Schedule) -> dict:
    ministry = ministries.ministry_by_id(db, schedule.ministry_id)
    service = services.service_by_id(db, schedule.service_id)
    assert ministry is not None and service is not None
    rows = schedules.assignments(db, schedule)
    functions = {f.id: f for f in ministries.functions(db, ministry.id)}
    for a in rows:
        if a.function_id not in functions:
            function = ministries.function_by_id(db, a.function_id)
            if function is not None:
                functions[function.id] = function
    slots = []
    for function in sorted(functions.values(), key=lambda f: f.name):
        mine = [a for a in rows if a.function_id == function.id]
        slots.append(
            {
                "function": {"id": str(function.public_id), "name": function.name},
                "needed": schedule.needs.get(str(function.id), 0),
                "assignments": [
                    {
                        "id": str(a.public_id),
                        "person": _person_out(db, a.person_id),
                        "status": a.status,
                        "decline_reason": a.decline_reason,
                        "swap": _swap_out(db, schedules.open_swap(db, a)),
                    }
                    for a in mine
                ],
            }
        )
    return {
        **_summary(db, schedule),
        "ministry": {"id": str(ministry.public_id), "name": ministry.name},
        "service": _service_out(service),
        "published_at": schedule.published_at,
        "can_edit": _can_edit(db, ctx, ministry.id) and service.ends_at > utcnow(),
        "slots": slots,
    }


# --- leader and staff -----------------------------------------------------------------------


@router.get("/board")
def board(ministry_id: str | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.read"))) -> dict:
    """The next weeks of services and how the schedule of a ministry is going in each one."""
    scope = _scope(db, ctx, "schedules.read")
    reachable = [m for m in ministries.list_ministries(db, scope) if m.is_active]
    if not reachable:
        return {"ministries": [], "ministry": None, "can_edit": False, "services": []}
    ministry = _ministry(db, ctx, ministry_id, "schedules.read") if ministry_id else reachable[0]
    now = utcnow()
    upcoming = services.upcoming(db, now, now + timedelta(weeks=WEEKS_SHOWN), include_cancelled=False)
    by_service = {
        s.service_id: s
        for s in db.scalars(select(Schedule).where(Schedule.ministry_id == ministry.id, Schedule.service_id.in_({s.id for s in upcoming} or {-1})))
    }
    return {
        "ministries": [{"id": str(m.public_id), "name": m.name} for m in reachable],
        "ministry": {"id": str(ministry.public_id), "name": ministry.name},
        "can_edit": _can_edit(db, ctx, ministry.id),
        "services": [{**_service_out(s), "schedule": _summary(db, by_service[s.id]) if s.id in by_service else None} for s in upcoming],
    }


@router.get("/templates")
def get_templates(ministry_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.read"))) -> list[dict]:
    ministry = _ministry(db, ctx, ministry_id, "schedules.read")
    saved = schedules.templates(db, ministry)
    functions = ministries.functions(db, ministry.id)
    return [
        {
            "service_template": {"id": str(t.public_id), "name": t.name, "weekday_label": services.weekday_label(t.weekday), "start_time": t.start_time},
            "needs": [{"function": {"id": str(f.public_id), "name": f.name}, "quantity": saved.get(t.id, {}).get(str(f.id), 0)} for f in functions],
        }
        for t in services.list_templates(db)
        if t.is_active
    ]


@router.put("/templates")
def save_template(body: TemplateIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.write"))) -> dict:
    ministry = _ministry(db, ctx, body.ministry_id, "schedules.write")
    template = next((t for t in services.list_templates(db) if str(t.public_id) == body.service_template_id), None)
    if template is None:
        raise not_found("Culto fixo não encontrado.")
    schedules.save_template(db, ministry, template.id, _needs_in(db, ministry, body.needs))
    db.commit()
    return {"ok": True}


@router.post("", status_code=201)
def create_schedule(body: ScheduleIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.write"))) -> dict:
    ministry = _ministry(db, ctx, body.ministry_id, "schedules.write")
    service = services.get_service(db, body.service_id)
    schedule = schedules.create_schedule(db, ministry, service.id, body.copy_previous, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="schedule.create", entity="schedule", entity_id=schedule.id, ip=client_ip(request))
    db.commit()
    return _detail(db, ctx, schedule)


@router.get("/swaps")
def leader_swaps(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.write"))) -> list[dict]:
    """Swaps already accepted by the colleague, waiting for the leader."""
    result = []
    for swap in schedules.pending_swaps(db, _scope(db, ctx, "schedules.write")):
        assignment = db.get(ScheduleAssignment, swap.assignment_id)
        assert assignment is not None
        schedule = db.get(Schedule, assignment.schedule_id)
        assert schedule is not None
        result.append(
            {
                "id": str(swap.public_id),
                "schedule_id": str(schedule.public_id),
                "label": schedules.label(db, assignment),
                "from": _person_out(db, assignment.person_id),
                "to": _person_out(db, swap.colleague_person_id),
            }
        )
    return result


@router.post("/swaps/{swap_id}/decision")
def decide_swap(
    swap_id: str, body: DecisionIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.write"))
) -> dict:
    swap = schedules.swap_by_public_id(db, swap_id)
    assignment = db.get(ScheduleAssignment, swap.assignment_id)
    assert assignment is not None
    _schedule(db, ctx, str(db.get(Schedule, assignment.schedule_id).public_id), "schedules.write")
    schedules.leader_decision(db, swap, body.approve, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="schedule.swap_decision", entity="swap_request", entity_id=swap.id, ip=client_ip(request))
    db.commit()
    return {"ok": True, "status": swap.status}


@router.get("/{schedule_id}")
def get_schedule(schedule_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.read"))) -> dict:
    return _detail(db, ctx, _schedule(db, ctx, schedule_id, "schedules.read"))


@router.patch("/{schedule_id}")
def update_needs(schedule_id: str, body: NeedsIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.write"))) -> dict:
    schedule = _schedule(db, ctx, schedule_id, "schedules.write")
    ministry = ministries.ministry_by_id(db, schedule.ministry_id)
    schedule.needs = schedules.clean_needs(db, ministry, _needs_in(db, ministry, body.needs))
    db.commit()
    return _detail(db, ctx, schedule)


@router.get("/{schedule_id}/candidates")
def candidates(schedule_id: str, function_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.write"))) -> list[dict]:
    """Who has the function: free people first, the others with the reason."""
    schedule = _schedule(db, ctx, schedule_id, "schedules.write")
    ministry = ministries.ministry_by_id(db, schedule.ministry_id)
    function = ministries.function_by_public_id(db, ministry, function_id)
    return [{**_person_out(db, c.person.id), "available": not c.reasons, "reasons": c.reasons} for c in schedules.candidates(db, schedule, function.id)]


@router.post("/{schedule_id}/assignments", status_code=201)
def assign(schedule_id: str, body: AssignIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.write"))) -> dict:
    schedule = _schedule(db, ctx, schedule_id, "schedules.write")
    ministry = ministries.ministry_by_id(db, schedule.ministry_id)
    function = ministries.function_by_public_id(db, ministry, body.function_id)
    person = records.by_public_id(db, body.person_id)
    schedules.assign(db, schedule, person, function.id, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="schedule.assign", entity="schedule", entity_id=schedule.id, ip=client_ip(request))
    db.commit()
    return _detail(db, ctx, schedule)


@router.delete("/{schedule_id}/assignments/{assignment_id}")
def unassign(
    schedule_id: str, assignment_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.write"))
) -> dict:
    schedule = _schedule(db, ctx, schedule_id, "schedules.write")
    assignment = schedules.assignment_by_public_id(db, assignment_id)
    if assignment.schedule_id != schedule.id:
        raise not_found("Escala não encontrada.")
    schedules.unassign(db, assignment)
    audit.record(db, actor_account_id=ctx.account_id, action="schedule.unassign", entity="schedule", entity_id=schedule.id, ip=client_ip(request))
    db.commit()
    return _detail(db, ctx, schedule)


@router.post("/{schedule_id}/publish")
def publish(schedule_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("schedules.write"))) -> dict:
    schedule = _schedule(db, ctx, schedule_id, "schedules.write")
    notified = schedules.publish(db, schedule)
    audit.record(db, actor_account_id=ctx.account_id, action="schedule.publish", entity="schedule", entity_id=schedule.id, ip=client_ip(request))
    db.commit()
    outbox.commit(db)
    return {**_detail(db, ctx, schedule), "notified": notified}


# --- the person's own schedules (note 6) ----------------------------------------------------


def _mine(db: Session, ctx: AccessContext, assignment_id: str) -> ScheduleAssignment:
    assignment = schedules.assignment_by_public_id(db, assignment_id)
    if assignment.person_id != ctx.person_id:
        raise not_found("Escala não encontrada.")
    return assignment


def _block_out(block: AvailabilityBlock) -> dict:
    return {"id": str(block.public_id), "starts_on": block.starts_on, "ends_on": block.ends_on, "note": block.note}


@me_router.get("/schedules")
def my_schedules(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> dict:
    items = []
    for assignment, schedule in schedules.my_assignments(db, ctx.person_id):
        ministry = ministries.ministry_by_id(db, schedule.ministry_id)
        service = services.service_by_id(db, schedule.service_id)
        assert ministry is not None and service is not None
        items.append(
            {
                "id": str(assignment.public_id),
                "ministry": ministry.name,
                "function": _function_out(db, assignment.function_id)["name"],
                "service": _service_out(service),
                "status": assignment.status,
                "decline_reason": assignment.decline_reason,
                "swap": _swap_out(db, schedules.open_swap(db, assignment)),
                "team": [
                    {"name": _person_out(db, a.person_id)["name"], "function": _function_out(db, a.function_id)["name"], "status": a.status}
                    for a in schedules.assignments(db, schedule)
                    if a.status in schedules.ACTIVE and a.id != assignment.id
                ],
            }
        )
    swap_requests = []
    for swap in schedules.swaps_for_me(db, ctx.person_id):
        assignment = db.get(ScheduleAssignment, swap.assignment_id)
        assert assignment is not None
        swap_requests.append({"id": str(swap.public_id), "from": _person_out(db, assignment.person_id)["name"], "label": schedules.label(db, assignment)})
    return {"items": items, "swap_requests": swap_requests, "blocks": [_block_out(b) for b in schedules.blocks(db, ctx.person_id)]}


@me_router.post("/schedules/{assignment_id}/respond")
def respond(assignment_id: str, body: RespondIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> dict:
    assignment = _mine(db, ctx, assignment_id)
    schedules.respond(db, assignment, ctx.person_id, body.action, body.reason)
    db.commit()
    outbox.commit(db)
    return {"ok": True, "status": assignment.status}


@me_router.get("/schedules/{assignment_id}/swap-candidates")
def swap_candidates(assignment_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> list[dict]:
    """Colleagues with the same function who are free. Only the name, like the reception search."""
    assignment = _mine(db, ctx, assignment_id)
    return [{"id": str(p.public_id), "name": p.display_name} for p in schedules.swap_candidates(db, assignment)]


@me_router.post("/schedules/{assignment_id}/swap", status_code=201)
def request_swap(assignment_id: str, body: SwapIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> dict:
    assignment = _mine(db, ctx, assignment_id)
    colleague = records.by_public_id(db, body.colleague_id)
    swap = schedules.request_swap(db, assignment, ctx.person_id, colleague)
    db.commit()
    outbox.commit(db)
    return {"id": str(swap.public_id), "status": swap.status}


@me_router.post("/swaps/{swap_id}/answer")
def answer_swap(swap_id: str, body: AnswerIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> dict:
    swap = schedules.swap_by_public_id(db, swap_id)
    schedules.colleague_answer(db, swap, ctx.person_id, body.accept)
    db.commit()
    outbox.commit(db)
    return {"ok": True, "status": swap.status}


@me_router.post("/availability", status_code=201)
def add_block(body: BlockIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> dict:
    block = schedules.add_block(db, ctx.person_id, body.starts_on, body.ends_on, body.note)
    db.commit()
    return _block_out(block)


@me_router.delete("/availability/{block_id}")
def remove_block(block_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> dict:
    schedules.remove_block(db, ctx.person_id, block_id)
    db.commit()
    return {"ok": True}
