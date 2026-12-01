"""Schedules by service, conflicts, answers, swaps, unavailability and reminders (M4: F1-25, F1-26)."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import Email, render, send_email
from app.core.errors import bad_request, conflict, not_found
from app.core.time import local_tz, utcnow
from app.modules.identity.models import UserAccount
from app.modules.ministries import service as ministries
from app.modules.notifications import service as notifications
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import Person
from app.modules.schedules.models import AvailabilityBlock, Schedule, ScheduleAssignment, ScheduleTemplate, SwapRequest
from app.modules.services import service as services

ACTIVE = ("pendente", "confirmado")
OPEN_SWAP = ("aguardando_colega", "aguardando_lider")
EMAIL = "schedule_email"
REMINDER_HOURS = 24
WEEKDAY = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def when(starts_at: datetime) -> str:
    local = starts_at.astimezone(local_tz())
    return f"{WEEKDAY[local.weekday()]}, {local:%d/%m} às {local:%Hh%M}".replace("h00", "h")


def _uuid_lookup(db: Session, model, public_id: str, message: str):
    uid = records._uuid(public_id)
    found = db.scalar(select(model).where(model.public_id == uid)) if uid else None
    if found is None:
        raise not_found(message)
    return found


def schedule_by_public_id(db: Session, public_id: str) -> Schedule:
    return _uuid_lookup(db, Schedule, public_id, "Escala não encontrada.")


def assignment_by_public_id(db: Session, public_id: str) -> ScheduleAssignment:
    return _uuid_lookup(db, ScheduleAssignment, public_id, "Escala não encontrada.")


def swap_by_public_id(db: Session, public_id: str) -> SwapRequest:
    return _uuid_lookup(db, SwapRequest, public_id, "Pedido de troca não encontrado.")


def clean_needs(db: Session, ministry, needs: dict) -> dict:
    valid = {f.id for f in ministries.functions(db, ministry.id)}
    clean = {}
    for key, quantity in (needs or {}).items():
        function_id = int(key)
        if function_id not in valid:
            raise bad_request("invalid_function", "Função inválida para este ministério.")
        if not 0 <= int(quantity) <= 50:
            raise bad_request("invalid_quantity", "Quantidade inválida.")
        if int(quantity):
            clean[str(function_id)] = int(quantity)
    return clean


# --- templates ------------------------------------------------------------------------------


def templates(db: Session, ministry) -> dict[int, dict]:
    """{service_template_id: needs} of a ministry."""
    return {t.service_template_id: t.needs for t in db.scalars(select(ScheduleTemplate).where(ScheduleTemplate.ministry_id == ministry.id))}


def save_template(db: Session, ministry, service_template_id: int, needs: dict) -> ScheduleTemplate:
    template = db.scalar(
        select(ScheduleTemplate).where(ScheduleTemplate.ministry_id == ministry.id, ScheduleTemplate.service_template_id == service_template_id)
    )
    if template is None:
        template = ScheduleTemplate(ministry_id=ministry.id, service_template_id=service_template_id, needs={})
        db.add(template)
    template.needs = clean_needs(db, ministry, needs)
    db.flush()
    return template


# --- schedules ------------------------------------------------------------------------------


def create_schedule(db: Session, ministry, service_id: int, copy_previous: bool, actor_account_id: int | None) -> Schedule:
    service = services.service_by_id(db, service_id)
    if service is None:
        raise not_found("Culto não encontrado.")
    if service.ends_at < utcnow():
        raise bad_request("past_service", "Esse culto já passou.")
    existing = db.scalar(select(Schedule).where(Schedule.ministry_id == ministry.id, Schedule.service_id == service.id))
    if existing is not None:
        return existing
    template = (
        db.scalar(select(ScheduleTemplate).where(ScheduleTemplate.ministry_id == ministry.id, ScheduleTemplate.service_template_id == service.template_id))
        if service.template_id
        else None
    )
    schedule = Schedule(ministry_id=ministry.id, service_id=service.id, status="rascunho", needs=dict(template.needs) if template else {})
    db.add(schedule)
    db.flush()
    if copy_previous and service.template_id:
        earlier = list(db.scalars(select(Schedule).where(Schedule.ministry_id == ministry.id, Schedule.id != schedule.id)))
        by_service = services.services_by_ids(db, {e.service_id for e in earlier})
        same = [e for e in earlier if by_service[e.service_id].template_id == service.template_id and by_service[e.service_id].starts_at < service.starts_at]
        previous = max(same, key=lambda e: by_service[e.service_id].starts_at, default=None)
        if previous is not None:
            for old in assignments(db, previous):
                if old.status == "trocado" or old.status == "recusado":
                    continue
                person = people.get_person(db, old.person_id)
                if person is not None and not problems(db, schedule, person.id, old.function_id):
                    db.add(ScheduleAssignment(schedule_id=schedule.id, function_id=old.function_id, person_id=old.person_id, status="pendente"))
            db.flush()
    return schedule


def assignments(db: Session, schedule: Schedule) -> list[ScheduleAssignment]:
    return list(db.scalars(select(ScheduleAssignment).where(ScheduleAssignment.schedule_id == schedule.id).order_by(ScheduleAssignment.id)))


def problems(db: Session, schedule: Schedule, person_id: int, function_id: int, ignore_assignment_id: int | None = None) -> list[str]:
    """Why someone cannot take a function in a schedule. An empty list means they can."""
    reasons: list[str] = []
    ministry = ministries.ministry_by_id(db, schedule.ministry_id)
    service = services.service_by_id(db, schedule.service_id)
    assert ministry is not None and service is not None
    member = next((m for m in ministries.members(db, ministry) if m.person.id == person_id), None)
    if member is None:
        return [f"Não serve no {ministry.name}."]
    if function_id not in {f.id for f in member.functions}:
        reasons.append("Essa função não está ligada para a pessoa no ministério.")
    day = service.starts_at.astimezone(local_tz()).date()
    block = db.scalar(
        select(AvailabilityBlock).where(AvailabilityBlock.person_id == person_id, AvailabilityBlock.starts_on <= day, AvailabilityBlock.ends_on >= day)
    )
    if block is not None:
        reasons.append(f"Indisponível de {block.starts_on:%d/%m} a {block.ends_on:%d/%m}" + (f" ({block.note})" if block.note else "") + ".")
    overlapping = services.overlapping_service_ids(db, service.starts_at, service.ends_at)
    clashes = db.execute(
        select(ScheduleAssignment, Schedule)
        .join(Schedule, Schedule.id == ScheduleAssignment.schedule_id)
        .where(ScheduleAssignment.person_id == person_id, ScheduleAssignment.status.in_(ACTIVE), Schedule.service_id.in_(overlapping or {-1}))
    ).all()
    for assignment, other_schedule in clashes:
        if assignment.id == ignore_assignment_id:
            continue
        function = ministries.function_by_id(db, assignment.function_id)
        other_ministry = ministries.ministry_by_id(db, other_schedule.ministry_id)
        assert function is not None and other_ministry is not None
        if other_schedule.id == schedule.id and assignment.function_id == function_id:
            reasons.append("Já está escalada nesta função.")
        elif other_schedule.id == schedule.id:
            reasons.append(f"Já está escalada como {function.name} nesta escala.")
        else:
            other_service = services.service_by_id(db, other_schedule.service_id)
            assert other_service is not None
            reasons.append(f"Já escalada no {other_ministry.name} ({function.name}), {when(other_service.starts_at)}.")
    return reasons


def assign(db: Session, schedule: Schedule, person: Person, function_id: int, actor_account_id: int | None) -> ScheduleAssignment:
    reasons = problems(db, schedule, person.id, function_id)
    if reasons:
        raise conflict("schedule_conflict", " ".join(reasons))
    assignment = ScheduleAssignment(schedule_id=schedule.id, function_id=function_id, person_id=person.id, status="pendente")
    db.add(assignment)
    db.flush()
    if schedule.status == "publicada":
        _notify(db, assignment, "nova")
    return assignment


def unassign(db: Session, assignment: ScheduleAssignment) -> None:
    db.delete(assignment)
    db.flush()


def publish(db: Session, schedule: Schedule) -> int:
    """Publish and notify everyone not yet notified. Returns how many were notified."""
    schedule.status = "publicada"
    schedule.published_at = schedule.published_at or utcnow()
    count = 0
    for assignment in assignments(db, schedule):
        if assignment.notified_at is None and assignment.status in ACTIVE:
            _notify(db, assignment, "nova")
            count += 1
    db.flush()
    return count


@dataclass
class Candidate:
    person: Person
    reasons: list[str]


def candidates(db: Session, schedule: Schedule, function_id: int) -> list[Candidate]:
    """Members with the function, free ones first; the others carry the reason."""
    ministry = ministries.ministry_by_id(db, schedule.ministry_id)
    assert ministry is not None
    result = []
    for member in ministries.members(db, ministry):
        if function_id not in {f.id for f in member.functions}:
            continue
        result.append(Candidate(member.person, problems(db, schedule, member.person.id, function_id)))
    return sorted(result, key=lambda c: (bool(c.reasons), c.person.full_name))


# --- answers and swaps (F1-26) --------------------------------------------------------------


def respond(db: Session, assignment: ScheduleAssignment, person_id: int, action: str, reason: str | None) -> None:
    if assignment.person_id != person_id:
        raise not_found("Escala não encontrada.")
    if assignment.status not in ACTIVE:
        raise conflict("not_active", "Essa escala não está mais ativa para você.")
    if action == "confirmar":
        assignment.status = "confirmado"
        assignment.decline_reason = None
    elif action == "recusar":
        assignment.status = "recusado"
        assignment.decline_reason = (reason or "").strip()[:200] or None
        _notify_leaders(db, assignment, "recusa")
    else:
        raise bad_request("invalid_action", "Resposta inválida.")
    assignment.responded_at = utcnow()
    db.flush()


def swap_candidates(db: Session, assignment: ScheduleAssignment) -> list[Person]:
    """Colleagues with the same function who are free at that time."""
    schedule = db.get(Schedule, assignment.schedule_id)
    assert schedule is not None
    return [c.person for c in candidates(db, schedule, assignment.function_id) if not c.reasons and c.person.id != assignment.person_id]


def request_swap(db: Session, assignment: ScheduleAssignment, person_id: int, colleague: Person) -> SwapRequest:
    if assignment.person_id != person_id:
        raise not_found("Escala não encontrada.")
    if assignment.status not in ACTIVE:
        raise conflict("not_active", "Essa escala não está mais ativa para você.")
    if colleague.id not in {p.id for p in swap_candidates(db, assignment)}:
        raise bad_request("colleague_unavailable", "Essa pessoa não está livre ou não tem a função.")
    if open_swap(db, assignment) is not None:
        raise conflict("swap_open", "Já existe um pedido de troca em andamento para esta escala.")
    swap = SwapRequest(assignment_id=assignment.id, colleague_person_id=colleague.id)
    db.add(swap)
    db.flush()
    _email(
        db,
        colleague.id,
        "Pedido de troca de escala",
        [f"{_first(db, person_id)} pediu para você assumir a escala dele(a): {label(db, assignment)}.", "Abra o app para aceitar ou recusar."],
    )
    return swap


def colleague_answer(db: Session, swap: SwapRequest, person_id: int, accept: bool) -> None:
    if swap.colleague_person_id != person_id:
        raise not_found("Pedido de troca não encontrado.")
    if swap.status != "aguardando_colega":
        raise conflict("swap_closed", "Esse pedido de troca já foi respondido.")
    assignment = db.get(ScheduleAssignment, swap.assignment_id)
    assert assignment is not None
    if accept:
        swap.status = "aguardando_lider"
        _notify_leaders(db, assignment, "troca")
    else:
        swap.status = "recusada"
        swap.resolved_at = utcnow()
        _email(db, assignment.person_id, "Troca recusada", [f"{_first(db, person_id)} não pode assumir a escala {label(db, assignment)}. Tente outro colega."])
    db.flush()


def leader_decision(db: Session, swap: SwapRequest, approve: bool, actor_account_id: int | None) -> None:
    if swap.status != "aguardando_lider":
        raise conflict("swap_closed", "Esse pedido de troca não espera aprovação.")
    assignment = db.get(ScheduleAssignment, swap.assignment_id)
    assert assignment is not None
    swap.resolved_at = utcnow()
    swap.resolved_by_account_id = actor_account_id
    if not approve:
        swap.status = "recusada"
        _email(
            db, assignment.person_id, "Troca não aprovada", [f"A liderança não aprovou a troca da escala {label(db, assignment)}. Você continua escalado(a)."]
        )
        db.flush()
        return
    schedule = db.get(Schedule, assignment.schedule_id)
    assert schedule is not None
    reasons = problems(db, schedule, swap.colleague_person_id, assignment.function_id, ignore_assignment_id=assignment.id)
    if reasons:
        raise conflict("schedule_conflict", " ".join(reasons))
    swap.status = "aprovada"
    assignment.status = "trocado"
    replacement = ScheduleAssignment(
        schedule_id=schedule.id,
        function_id=assignment.function_id,
        person_id=swap.colleague_person_id,
        status="confirmado",
        responded_at=utcnow(),
        notified_at=utcnow(),
    )
    db.add(replacement)
    db.flush()
    for person_id in (assignment.person_id, swap.colleague_person_id):
        _email(
            db,
            person_id,
            "Troca aprovada",
            [f"A troca da escala {label(db, assignment)} foi aprovada. Quem serve agora é {_first(db, swap.colleague_person_id)}."],
        )


def open_swap(db: Session, assignment: ScheduleAssignment) -> SwapRequest | None:
    return db.scalar(select(SwapRequest).where(SwapRequest.assignment_id == assignment.id, SwapRequest.status.in_(OPEN_SWAP)))


def pending_swaps(db: Session, scope: set[int] | None) -> list[SwapRequest]:
    stmt = (
        select(SwapRequest)
        .join(ScheduleAssignment, ScheduleAssignment.id == SwapRequest.assignment_id)
        .join(Schedule, Schedule.id == ScheduleAssignment.schedule_id)
        .where(SwapRequest.status == "aguardando_lider")
    )
    if scope is not None:
        stmt = stmt.where(Schedule.ministry_id.in_(scope or {-1}))
    return list(db.scalars(stmt.order_by(SwapRequest.created_at)))


# --- unavailability -------------------------------------------------------------------------


def add_block(db: Session, person_id: int, starts_on: date, ends_on: date, note: str | None) -> AvailabilityBlock:
    today = utcnow().astimezone(local_tz()).date()
    if ends_on < starts_on:
        raise bad_request("invalid_period", "A data final vem depois da inicial.")
    if ends_on < today or (ends_on - starts_on).days > 366:
        raise bad_request("invalid_period", "Use um período futuro de até um ano.")
    block = AvailabilityBlock(person_id=person_id, starts_on=starts_on, ends_on=ends_on, note=(note or "").strip()[:120] or None)
    db.add(block)
    db.flush()
    return block


def remove_block(db: Session, person_id: int, public_id: str) -> None:
    block = _uuid_lookup(db, AvailabilityBlock, public_id, "Período não encontrado.")
    if block.person_id != person_id:
        raise not_found("Período não encontrado.")
    db.delete(block)
    db.flush()


def blocks(db: Session, person_id: int) -> list[AvailabilityBlock]:
    today = utcnow().astimezone(local_tz()).date()
    return list(
        db.scalars(
            select(AvailabilityBlock).where(AvailabilityBlock.person_id == person_id, AvailabilityBlock.ends_on >= today).order_by(AvailabilityBlock.starts_on)
        )
    )


# --- my schedules ---------------------------------------------------------------------------


def my_assignments(db: Session, person_id: int) -> list[tuple[ScheduleAssignment, Schedule]]:
    """Published, upcoming schedules of the person."""
    upcoming = services.service_ids_not_ended(db, utcnow())
    rows = db.execute(
        select(ScheduleAssignment, Schedule)
        .join(Schedule, Schedule.id == ScheduleAssignment.schedule_id)
        .where(
            ScheduleAssignment.person_id == person_id,
            Schedule.status == "publicada",
            Schedule.service_id.in_(upcoming or {-1}),
            ScheduleAssignment.status != "trocado",
        )
    ).all()
    starts = {sid: s.starts_at for sid, s in services.services_by_ids(db, {s.service_id for _, s in rows}).items()}
    return sorted(((a, s) for a, s in rows), key=lambda r: (starts[r[1].service_id], r[0].id))


def swaps_for_me(db: Session, person_id: int) -> list[SwapRequest]:
    return list(
        db.scalars(
            select(SwapRequest).where(SwapRequest.colleague_person_id == person_id, SwapRequest.status == "aguardando_colega").order_by(SwapRequest.created_at)
        )
    )


# --- notifications --------------------------------------------------------------------------


def _first(db: Session, person_id: int) -> str:
    person = people.get_person(db, person_id)
    return person.display_name.split()[0] if person else "Alguém"


def label(db: Session, assignment: ScheduleAssignment) -> str:
    schedule = db.get(Schedule, assignment.schedule_id)
    function = ministries.function_by_id(db, assignment.function_id)
    assert schedule is not None and function is not None
    ministry = ministries.ministry_by_id(db, schedule.ministry_id)
    service = services.service_by_id(db, schedule.service_id)
    assert ministry is not None and service is not None
    return f"{ministry.name} · {function.name} · {service.name}, {when(service.starts_at)}"


def _email(db: Session, person_id: int, subject: str, paragraphs: list[str]) -> None:
    person = people.get_person(db, person_id)
    if person is None or person.anonymized_at is not None:
        return
    # The center and the phone get it too (F1-32), unless the person turned "Escalas" off.
    notifications.notify(db, {person_id}, "escalas", subject, paragraphs[0], "/app/escalas")
    to = person.email or db.scalar(select(UserAccount.email).where(UserAccount.person_id == person_id))
    if to:
        outbox.enqueue(db, EMAIL, {"to": to, "subject": subject, "paragraphs": paragraphs})


def _notify(db: Session, assignment: ScheduleAssignment, kind: str) -> None:
    assignment.notified_at = utcnow()
    _email(
        db,
        assignment.person_id,
        "Você foi escalado(a)",
        [f"Você está na escala: {label(db, assignment)}.", "Abra o app para confirmar ou, se não puder, recusar ou pedir troca."],
    )


def _notify_leaders(db: Session, assignment: ScheduleAssignment, kind: str) -> None:
    schedule = db.get(Schedule, assignment.schedule_id)
    assert schedule is not None
    leaders = ministries.leaders_by_ministry(db, {schedule.ministry_id}).get(schedule.ministry_id, [])
    for _, leader in leaders:
        if kind == "recusa":
            _email(
                db,
                leader.id,
                "Escala recusada",
                [f"{_first(db, assignment.person_id)} não poderá servir: {label(db, assignment)}.", "Abra a escala para escolher outra pessoa."],
            )
        else:
            _email(db, leader.id, "Troca de escala para aprovar", [f"Há uma troca aceita entre colegas esperando sua aprovação: {label(db, assignment)}."])


@outbox.handler(EMAIL)
def _send(db: Session, payload: dict) -> None:
    text, html = render(payload["subject"], payload["paragraphs"], button=("Abrir minhas escalas", f"{get_settings().public_url}/app/escalas"))
    send_email(Email(to=payload["to"], subject=payload["subject"], text=text, html=html))


def send_reminders(db: Session, now: datetime | None = None) -> int:
    """A reminder about 24 h before the service to whoever is still scheduled."""
    now = now or utcnow()
    soon = services.service_ids_starting_between(db, now, now + timedelta(hours=REMINDER_HOURS))
    rows = db.execute(
        select(ScheduleAssignment, Schedule)
        .join(Schedule, Schedule.id == ScheduleAssignment.schedule_id)
        .where(
            Schedule.status == "publicada",
            Schedule.service_id.in_(soon or {-1}),
            ScheduleAssignment.status.in_(ACTIVE),
            ScheduleAssignment.reminded_at.is_(None),
        )
    ).all()
    for assignment, _ in rows:
        assignment.reminded_at = now
        extra = "" if assignment.status == "confirmado" else " Você ainda não confirmou."
        _email(db, assignment.person_id, "Lembrete de escala", [f"Amanhã você serve: {label(db, assignment)}.{extra}"])
    db.flush()
    return len(rows)
