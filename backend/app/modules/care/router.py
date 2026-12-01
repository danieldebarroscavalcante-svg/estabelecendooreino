"""Journey, consolidation tasks and absence alerts (F1-13, F1-14, F1-23).

Reach comes from the matrix rows "Jornada e consolidação" and "Alerta de membro afastado":
- the MER HOME leader sees and acts on the people of their group;
- the supervisor reads their network;
- the secretariat reads everything, and pastors also act and configure;
- whoever receives a consolidation task (a consolidator may be any member) sees and completes it.
"""

from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import forbidden, not_found
from app.core.time import utcnow
from app.modules.access.deps import client_ip, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.care import service as care
from app.modules.care.models import AbsenceAlert, FollowUpTask, JourneyEnrollment, JourneyStep, JourneyTrack
from app.modules.cells import service as cells
from app.modules.ministries import service as ministries
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people import service as people

router = APIRouter(prefix="/care", tags=["cuidado"])


class OutcomeIn(BaseModel):
    outcome: str = Field(max_length=30)


class TrackIn(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None
    is_default: bool | None = None


class StepIn(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    sla_hours: int | None = None
    completion: str | None = Field(default=None, max_length=60)
    is_active: bool | None = None
    position: int | None = None


class SettingsIn(BaseModel):
    consolidators: list[str] | None = Field(default=None, max_length=50)
    absence_weeks: int | None = None


class EnrollIn(BaseModel):
    track_id: str


# --- reach ----------------------------------------------------------------------------------


def _full(ctx: AccessContext, permission: str) -> bool:
    return any(
        g.permission == permission and not g.notes and (g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church")) for g in ctx.grants
    )


def _people_scope(db: Session, ctx: AccessContext, permission: str) -> set[int] | None:
    if _full(ctx, permission):
        return None
    return cells.people_in_scope(db, ctx, permission) or set()


def _can_person(db: Session, ctx: AccessContext, permission: str, person_id: int) -> bool:
    scope = _people_scope(db, ctx, permission)
    return scope is None or person_id in scope


def _name(db: Session, person_id: int | None) -> str | None:
    if person_id is None:
        return None
    person = people.get_person(db, person_id)
    return person.display_name if person else None


def _task_out(db: Session, task: FollowUpTask) -> dict:
    person = people.get_person(db, task.person_id)
    assert person is not None
    now = utcnow()
    return {
        "id": str(task.public_id),
        "person": {"id": str(person.public_id), "name": person.display_name, "phone": person.phone, "email": person.email},
        "assignee": _name(db, task.assignee_person_id),
        "level": task.escalation_level,
        "level_label": ["Consolidação", "Líder", "Pastor"][task.escalation_level],
        "due_at": task.due_at,
        "overdue": task.done_at is None and task.due_at < now,
        "attempts": task.attempts,
        "last_attempt_at": task.last_attempt_at,
        "created_at": task.created_at,
        "done_at": task.done_at,
        "outcome": task.outcome,
        "outcome_label": care.TASK_OUTCOMES.get(task.outcome or "", None),
    }


def _alert_out(db: Session, alert: AbsenceAlert) -> dict:
    person = people.get_person(db, alert.person_id)
    assert person is not None
    return {
        "id": str(alert.public_id),
        "person": {"id": str(person.public_id), "name": person.display_name, "phone": person.phone, "email": person.email},
        "cell": cells.cell_name(db, alert.cell_id),
        "weeks_absent": alert.weeks_absent,
        "last_presence_at": alert.last_presence_at,
        "status": alert.status,
        "outcome": alert.outcome,
        "created_at": alert.created_at,
    }


def _alerts_in_reach(db: Session, ctx: AccessContext, permission: str, status: str) -> list[AbsenceAlert]:
    stmt = select(AbsenceAlert).where(AbsenceAlert.status == status if status == "aberto" else AbsenceAlert.status != "aberto")
    if not _full(ctx, permission):
        # The MER HOME leader sees the alerts of their group; the ministry leader, those of their ministry.
        scope = cells.cell_ids_in_scope(db, ctx, permission) or set()
        ministry_people = ministries.people_in_scope(db, ctx, permission) or set()
        stmt = stmt.where(or_(AbsenceAlert.cell_id.in_(scope or {-1}), AbsenceAlert.person_id.in_(ministry_people or {-1})))
    return list(db.scalars(stmt.order_by(AbsenceAlert.created_at.desc()).limit(200)))


# --- my work --------------------------------------------------------------------------------


@router.get("/my")
def my_work(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> dict:
    """Tasks assigned to me and the absence alerts of the people I look after."""
    tasks = db.scalars(
        select(FollowUpTask).where(FollowUpTask.assignee_person_id == ctx.person_id, FollowUpTask.done_at.is_(None)).order_by(FollowUpTask.due_at)
    )
    alerts = _alerts_in_reach(db, ctx, "absence_alerts.write", "aberto") if ctx.has_any("absence_alerts.write") else []
    return {"tasks": [_task_out(db, t) for t in tasks], "alerts": [_alert_out(db, a) for a in alerts]}


@router.post("/tasks/{task_id}")
def register_task(
    task_id: str, body: OutcomeIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))
) -> dict:
    task = care.task_by_public_id(db, task_id)
    mine = task.assignee_person_id == ctx.person_id
    if not mine and not (ctx.has_any("journey.write") and _can_person(db, ctx, "journey.write", task.person_id)):
        raise not_found("Tarefa não encontrada.")
    care.register_task(db, task, body.outcome, ctx.account_id)
    audit.record(
        db,
        actor_account_id=ctx.account_id,
        action="follow_up.register",
        entity="follow_up_task",
        entity_id=task.id,
        ip=client_ip(request),
        details={"outcome": body.outcome},
    )
    db.commit()
    return _task_out(db, task)


@router.get("/tasks")
def list_tasks(
    status: Literal["abertas", "concluidas"] = "abertas", db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.read"))
) -> list[dict]:
    scope = _people_scope(db, ctx, "journey.read")
    stmt = select(FollowUpTask).where(FollowUpTask.done_at.is_(None) if status == "abertas" else FollowUpTask.done_at.is_not(None))
    if scope is not None:
        stmt = stmt.where(FollowUpTask.person_id.in_(scope or {-1}))
    order = FollowUpTask.due_at if status == "abertas" else FollowUpTask.done_at.desc()
    return [_task_out(db, t) for t in db.scalars(stmt.order_by(order).limit(200))]


# --- absence alerts -------------------------------------------------------------------------


@router.get("/alerts")
def list_alerts(
    status: Literal["aberto", "fechado"] = "aberto", db: Session = Depends(get_db), ctx: AccessContext = Depends(require("absence_alerts.read"))
) -> list[dict]:
    return [_alert_out(db, a) for a in _alerts_in_reach(db, ctx, "absence_alerts.read", status)]


@router.post("/alerts/{alert_id}")
def register_alert(
    alert_id: str, body: OutcomeIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("absence_alerts.write"))
) -> dict:
    alert = care.alert_by_public_id(db, alert_id)
    if alert not in _alerts_in_reach(db, ctx, "absence_alerts.write", "aberto") and not _full(ctx, "absence_alerts.write"):
        raise not_found("Alerta não encontrado.")
    care.register_alert(db, alert, body.outcome, ctx.account_id)
    audit.record(
        db,
        actor_account_id=ctx.account_id,
        action="absence_alert.register",
        entity="absence_alert",
        entity_id=alert.id,
        ip=client_ip(request),
        details={"outcome": body.outcome},
    )
    db.commit()
    return _alert_out(db, alert)


# --- journey --------------------------------------------------------------------------------


def _track_out(db: Session, track: JourneyTrack, all_steps: bool = False) -> dict:
    return {
        "id": str(track.public_id),
        "name": track.name,
        "description": track.description,
        "is_default": track.is_default,
        "is_active": track.is_active,
        "steps": [
            {
                "id": str(s.public_id),
                "position": s.position,
                "name": s.name,
                "sla_hours": s.sla_hours,
                "completion": s.completion,
                "completion_label": care.completion_label(s.completion),
                "is_active": s.is_active,
            }
            for s in care.steps(db, track.id, active_only=not all_steps)
        ],
    }


@router.get("/tracks")
def list_tracks(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.read"))) -> list[dict]:
    return [_track_out(db, t, all_steps=_full(ctx, "journey.write")) for t in care.tracks(db)]


@router.get("/journey")
def journey_board(track_id: str | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.read"))) -> dict:
    """Where each person is in a track: the next step of every active enrollment."""
    track = care.track_by_public_id(db, track_id) if track_id else next(iter(care.tracks(db)), None)
    if track is None:
        return {"track": None, "columns": []}
    scope = _people_scope(db, ctx, "journey.read")
    track_steps = care.steps(db, track.id)
    columns: dict[int, list[dict]] = {s.id: [] for s in track_steps}
    stmt = select(JourneyEnrollment).where(JourneyEnrollment.track_id == track.id, JourneyEnrollment.status == "ativo")
    if scope is not None:
        stmt = stmt.where(JourneyEnrollment.person_id.in_(scope or {-1}))
    now = utcnow()
    for enrollment in db.scalars(stmt.order_by(JourneyEnrollment.created_at)):
        done = care.done_steps(db, enrollment.id)
        next_step = next((s for s in track_steps if s.id not in done), None)
        if next_step is None:
            continue
        person = people.get_person(db, enrollment.person_id)
        if person is None or person.anonymized_at is not None:
            continue
        since = max([p.done_at for p in done.values()], default=enrollment.created_at)
        late = next_step.sla_hours is not None and now - since > timedelta(hours=next_step.sla_hours)
        columns[next_step.id].append(
            {"enrollment_id": str(enrollment.public_id), "person": {"id": str(person.public_id), "name": person.display_name}, "since": since, "late": late}
        )
    return {
        "track": {"id": str(track.public_id), "name": track.name},
        "columns": [
            {
                "step": {"id": str(s.public_id), "name": s.name, "completion_label": care.completion_label(s.completion), "sla_hours": s.sla_hours},
                "people": columns[s.id],
            }
            for s in track_steps
        ],
    }


@router.get("/people/{person_id}/journey")
def person_journey(person_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.read"))) -> dict:
    person = records.by_public_id(db, person_id)
    if not _can_person(db, ctx, "journey.read", person.id):
        raise not_found("Pessoa não encontrada.")
    can_edit = ctx.has_any("journey.write") and _can_person(db, ctx, "journey.write", person.id)
    items = []
    for enrollment in care.enrollments_of(db, person.id):
        track = db.get(JourneyTrack, enrollment.track_id)
        assert track is not None
        done = care.done_steps(db, enrollment.id)
        items.append(
            {
                "id": str(enrollment.public_id),
                "track": track.name,
                "status": enrollment.status,
                "started_at": enrollment.created_at,
                "steps": [
                    {
                        "id": str(s.public_id),
                        "name": s.name,
                        "completion_label": care.completion_label(s.completion),
                        "done_at": done[s.id].done_at if s.id in done else None,
                        "automatic": done[s.id].automatic if s.id in done else False,
                    }
                    for s in care.steps(db, track.id)
                ],
            }
        )
    enrolled = {e.track_id for e in care.enrollments_of(db, person.id) if e.status == "ativo"}
    return {
        "can_edit": can_edit,
        "enrollments": items,
        "available_tracks": [{"id": str(t.public_id), "name": t.name} for t in care.tracks(db) if t.is_active and t.id not in enrolled] if can_edit else [],
    }


@router.post("/people/{person_id}/enroll", status_code=201)
def enroll_person(
    person_id: str, body: EnrollIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.write"))
) -> dict:
    person = records.by_public_id(db, person_id)
    if not _can_person(db, ctx, "journey.write", person.id):
        raise not_found("Pessoa não encontrada.")
    track = care.track_by_public_id(db, body.track_id)
    enrollment = care.enroll(db, person, track, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="journey.enroll", entity="journey_enrollment", entity_id=enrollment.id, ip=client_ip(request))
    outbox.commit(db)
    return {"id": str(enrollment.public_id)}


def _enrollment_step(db: Session, ctx: AccessContext, enrollment_id: str, step_id: str) -> tuple[JourneyEnrollment, JourneyStep]:
    enrollment = care.enrollment_by_public_id(db, enrollment_id)
    if not _can_person(db, ctx, "journey.write", enrollment.person_id):
        raise not_found("Inscrição não encontrada.")
    return enrollment, care.step_by_public_id(db, step_id)


@router.post("/enrollments/{enrollment_id}/steps/{step_id}")
def mark_step(
    enrollment_id: str, step_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.write"))
) -> dict:
    enrollment, step = _enrollment_step(db, ctx, enrollment_id, step_id)
    care.mark_step(db, enrollment, step, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="journey.step", entity="journey_enrollment", entity_id=enrollment.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.delete("/enrollments/{enrollment_id}/steps/{step_id}")
def unmark_step(
    enrollment_id: str, step_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.write"))
) -> dict:
    enrollment, step = _enrollment_step(db, ctx, enrollment_id, step_id)
    care.unmark_step(db, enrollment, step)
    audit.record(db, actor_account_id=ctx.account_id, action="journey.unstep", entity="journey_enrollment", entity_id=enrollment.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


# --- configuration (pastors) ----------------------------------------------------------------


def _configure(ctx: AccessContext) -> None:
    if not _full(ctx, "journey.write"):
        raise forbidden()


@router.post("/tracks", status_code=201)
def create_track(body: TrackIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.write"))) -> dict:
    _configure(ctx)
    track = care.save_track(db, body.model_dump(exclude_unset=True))
    db.commit()
    return _track_out(db, track, all_steps=True)


@router.patch("/tracks/{track_id}")
def update_track(track_id: str, body: TrackIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.write"))) -> dict:
    _configure(ctx)
    track = care.track_by_public_id(db, track_id)
    care.save_track(db, body.model_dump(exclude_unset=True), track)
    db.commit()
    return _track_out(db, track, all_steps=True)


@router.post("/tracks/{track_id}/steps", status_code=201)
def create_step(track_id: str, body: StepIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.write"))) -> dict:
    _configure(ctx)
    track = care.track_by_public_id(db, track_id)
    care.save_step(db, track, body.model_dump(exclude_unset=True))
    db.commit()
    return _track_out(db, track, all_steps=True)


@router.patch("/steps/{step_id}")
def update_step(step_id: str, body: StepIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.write"))) -> dict:
    _configure(ctx)
    step = care.step_by_public_id(db, step_id)
    track = db.get(JourneyTrack, step.track_id)
    assert track is not None
    care.save_step(db, track, body.model_dump(exclude_unset=True), step)
    db.commit()
    return _track_out(db, track, all_steps=True)


def _settings_out(db: Session) -> dict:
    data = care.settings(db)
    team = [people.get_person(db, pid) for pid in data["consolidators"]]
    return {
        "absence_weeks": data["absence_weeks"],
        "consolidators": [{"id": str(p.public_id), "name": p.display_name} for p in team if p is not None and p.anonymized_at is None],
    }


@router.get("/settings")
def get_settings_(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.read"))) -> dict:
    return _settings_out(db)


@router.put("/settings")
def put_settings(body: SettingsIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.write"))) -> dict:
    _configure(ctx)
    ids = [records.by_public_id(db, pid).id for pid in body.consolidators] if body.consolidators is not None else None
    care.save_settings(db, ids, body.absence_weeks)
    audit.record(db, actor_account_id=ctx.account_id, action="care.settings", entity="church", ip=client_ip(request))
    db.commit()
    return _settings_out(db)


@router.post("/sweep")
def run_sweep(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("journey.write"))) -> dict:
    """Run now what the worker runs every 10 minutes."""
    _configure(ctx)
    result = care.sweep(db)
    outbox.commit(db)
    return result.__dict__
