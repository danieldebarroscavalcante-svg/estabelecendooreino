"""Journey tracks, consolidation and absence alerts (milestone M3: F1-13, F1-14, F1-23).

A periodic sweep does the work nobody should have to remember: it enrolls new visitors in the
default track and opens their first-contact task, completes the automatic steps when a presence
shows up, escalates tasks past their deadline and opens alerts for members who stopped coming.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import Email, render, send_email
from app.core.errors import bad_request, conflict, not_found
from app.core.time import utcnow
from app.modules.access import service as access
from app.modules.care.models import AbsenceAlert, FollowUpTask, JourneyEnrollment, JourneyStep, JourneyStepProgress, JourneyTrack
from app.modules.cells import service as cells
from app.modules.church import service as church
from app.modules.identity.models import UserAccount
from app.modules.ministries import service as ministries
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import Person, PersonStatus, RegistrationReview
from app.modules.services import service as presence

# Proposal of Phase 0 (docs/fase-0/10-dados-iniciais.md), editable in the panel.
CONEXAO = [
    ("Boas-vindas: primeiro contato", 48, "contato"),
    ("Convite para o Café de domingo", 168, "manual"),
    ("Participar de um MER HOME", 720, "celula"),
    ("Estudo Bíblico de domingo", 720, "culto:Estudo Bíblico"),
    ("Batismo", None, "batismo"),
    ("Membresia", None, "membresia"),
    ("Servir num ministério", None, "ministerio"),
]
COMPLETIONS = {
    "manual": "Marcada por quem acompanha",
    "contato": "Primeiro contato registrado",
    "celula": "Primeira presença num MER HOME",
    "batismo": "Data de batismo no cadastro",
    "membresia": "Situação Membro ou data de membresia",
    "ministerio": "Entrada num ministério",
}
FIRST_CONTACT_HOURS = 48
TO_LEADER_HOURS = 72
TO_PASTOR_HOURS = 5 * 24
TASK_OUTCOMES = {
    "contato_feito": "Falei com a pessoa",
    "nao_atendeu": "Não atendeu",
    "numero_errado": "Número errado",
    "nao_quer_contato": "Pediu para não ser procurada",
}
ALERT_OUTCOMES = {"contato_feito": "Falei com a pessoa", "nao_atendeu": "Não atendeu", "voltou": "Voltou a participar"}
PASTORS = {"pastor", "senior_pastor"}
TASK_EMAIL = "care_task"
DEFAULT_ABSENCE_WEEKS = 3
# Where visitors come from (see people.reviews.SOURCES): the site card, the QR, the MER HOME map and report.
VISITOR_SOURCES = ("visitante_site", "visitante_qr", "mer_home", "mer_home_relatorio")


def completion_label(completion: str) -> str:
    if completion.startswith("culto:"):
        return f"Primeira presença no {completion.split(':', 1)[1]}"
    return COMPLETIONS.get(completion, completion)


# --- settings -------------------------------------------------------------------------------


def settings(db: Session) -> dict:
    info = church.get_church(db)
    data = (info.settings or {}) if info else {}
    return {"consolidators": list(data.get("consolidators", [])), "absence_weeks": int(data.get("absence_weeks", DEFAULT_ABSENCE_WEEKS))}


def save_settings(db: Session, consolidators: list[int] | None, absence_weeks: int | None) -> dict:
    info = church.get_church(db)
    assert info is not None
    data = dict(info.settings or {})
    if consolidators is not None:
        data["consolidators"] = list(dict.fromkeys(consolidators))
    if absence_weeks is not None:
        if not 1 <= absence_weeks <= 12:
            raise bad_request("invalid_weeks", "Use de 1 a 12 semanas.")
        data["absence_weeks"] = absence_weeks
    info.settings = data
    db.flush()
    return settings(db)


# --- tracks ---------------------------------------------------------------------------------


def ensure_default_track(db: Session) -> None:
    if db.scalar(select(JourneyTrack.id).limit(1)) is not None:
        return
    track = JourneyTrack(name="Conexão", description="Do primeiro contato ao serviço num ministério.", is_default=True)
    db.add(track)
    db.flush()
    for position, (name, sla, completion) in enumerate(CONEXAO, start=1):
        db.add(JourneyStep(track_id=track.id, position=position, name=name, sla_hours=sla, completion=completion))
    db.flush()


def tracks(db: Session) -> list[JourneyTrack]:
    return list(db.scalars(select(JourneyTrack).order_by(JourneyTrack.is_default.desc(), JourneyTrack.name)))


def steps(db: Session, track_id: int, active_only: bool = True) -> list[JourneyStep]:
    stmt = select(JourneyStep).where(JourneyStep.track_id == track_id)
    if active_only:
        stmt = stmt.where(JourneyStep.is_active.is_(True))
    return list(db.scalars(stmt.order_by(JourneyStep.position)))


def track_by_public_id(db: Session, public_id: str) -> JourneyTrack:
    uid = records._uuid(public_id)
    track = db.scalar(select(JourneyTrack).where(JourneyTrack.public_id == uid)) if uid else None
    if track is None:
        raise not_found("Trilha não encontrada.")
    return track


def step_by_public_id(db: Session, public_id: str) -> JourneyStep:
    uid = records._uuid(public_id)
    step = db.scalar(select(JourneyStep).where(JourneyStep.public_id == uid)) if uid else None
    if step is None:
        raise not_found("Etapa não encontrada.")
    return step


def _valid_completion(completion: str) -> bool:
    return completion in COMPLETIONS or (completion.startswith("culto:") and len(completion) > 6)


def save_track(db: Session, data: dict, track: JourneyTrack | None = None) -> JourneyTrack:
    if track is None:
        name = " ".join((data.get("name") or "").split())[:80]
        if len(name) < 2:
            raise bad_request("invalid_name", "Informe o nome da trilha.")
        track = JourneyTrack(name=name, is_default=False, is_active=True)
        db.add(track)
    if data.get("name"):
        track.name = " ".join(data["name"].split())[:80]
    if "description" in data:
        track.description = (data["description"] or "").strip()[:500] or None
    if data.get("is_active") is not None:
        track.is_active = data["is_active"]
    if data.get("is_default"):
        for other in tracks(db):
            other.is_default = False
        track.is_default = True
    db.flush()
    return track


def save_step(db: Session, track: JourneyTrack, data: dict, step: JourneyStep | None = None) -> JourneyStep:
    if step is None:
        name = " ".join((data.get("name") or "").split())[:80]
        if len(name) < 2:
            raise bad_request("invalid_name", "Informe o nome da etapa.")
        position = (db.scalar(select(func.max(JourneyStep.position)).where(JourneyStep.track_id == track.id)) or 0) + 1
        step = JourneyStep(track_id=track.id, position=position, name=name, completion="manual", is_active=True)
        db.add(step)
    if data.get("name"):
        step.name = " ".join(data["name"].split())[:80]
    if "sla_hours" in data:
        if data["sla_hours"] is not None and not 1 <= data["sla_hours"] <= 24 * 365:
            raise bad_request("invalid_sla", "Prazo inválido.")
        step.sla_hours = data["sla_hours"]
    if data.get("completion") is not None:
        if not _valid_completion(data["completion"]):
            raise bad_request("invalid_completion", "Forma de conclusão inválida.")
        step.completion = data["completion"]
    if data.get("is_active") is not None:
        step.is_active = data["is_active"]
    if data.get("position") is not None:
        step.position = data["position"]
    db.flush()
    return step


# --- enrollments ----------------------------------------------------------------------------


def enroll(db: Session, person: Person, track: JourneyTrack, actor_account_id: int | None = None) -> JourneyEnrollment:
    existing = db.scalar(
        select(JourneyEnrollment).where(JourneyEnrollment.person_id == person.id, JourneyEnrollment.track_id == track.id, JourneyEnrollment.status == "ativo")
    )
    if existing is not None:
        return existing
    enrollment = JourneyEnrollment(person_id=person.id, track_id=track.id, status="ativo")
    db.add(enrollment)
    db.flush()
    records.add_timeline(
        db, person.id, "jornada", f"Começou a trilha {track.name}", ref_type="journey_track", ref_id=track.id, actor_account_id=actor_account_id
    )
    if any(s.completion == "contato" for s in steps(db, track.id)):
        open_task(db, person, enrollment)
    return enrollment


def done_steps(db: Session, enrollment_id: int) -> dict[int, JourneyStepProgress]:
    return {p.step_id: p for p in db.scalars(select(JourneyStepProgress).where(JourneyStepProgress.enrollment_id == enrollment_id))}


def mark_step(db: Session, enrollment: JourneyEnrollment, step: JourneyStep, actor_account_id: int | None, automatic: bool = False) -> bool:
    """Complete a step once. Returns False when it was already done."""
    if step.track_id != enrollment.track_id:
        raise bad_request("wrong_track", "A etapa não é desta trilha.")
    if step.id in done_steps(db, enrollment.id):
        return False
    db.add(JourneyStepProgress(enrollment_id=enrollment.id, step_id=step.id, done_by_account_id=actor_account_id, automatic=automatic))
    db.flush()
    records.add_timeline(
        db, enrollment.person_id, "jornada", f"Etapa concluída: {step.name}", ref_type="journey_step", ref_id=step.id, actor_account_id=actor_account_id
    )
    remaining = [s for s in steps(db, enrollment.track_id) if s.id not in done_steps(db, enrollment.id)]
    if not remaining and enrollment.status == "ativo":
        enrollment.status = "concluido"
        enrollment.completed_at = utcnow()
        track = db.get(JourneyTrack, enrollment.track_id)
        records.add_timeline(db, enrollment.person_id, "jornada", f"Concluiu a trilha {track.name if track else ''}".strip(), actor_account_id=actor_account_id)
    db.flush()
    return True


def unmark_step(db: Session, enrollment: JourneyEnrollment, step: JourneyStep) -> None:
    progress = done_steps(db, enrollment.id).get(step.id)
    if progress is None:
        raise not_found("Essa etapa não estava concluída.")
    db.delete(progress)
    if enrollment.status == "concluido":
        enrollment.status = "ativo"
        enrollment.completed_at = None
    db.flush()


def enrollments_of(db: Session, person_id: int) -> list[JourneyEnrollment]:
    return list(db.scalars(select(JourneyEnrollment).where(JourneyEnrollment.person_id == person_id).order_by(JourneyEnrollment.created_at)))


def enrollment_by_public_id(db: Session, public_id: str) -> JourneyEnrollment:
    uid = records._uuid(public_id)
    found = db.scalar(select(JourneyEnrollment).where(JourneyEnrollment.public_id == uid)) if uid else None
    if found is None:
        raise not_found("Inscrição não encontrada.")
    return found


# --- who takes care -------------------------------------------------------------------------


def _person_of_account(db: Session, account_id: int) -> Person | None:
    account = db.get(UserAccount, account_id)
    return people.get_person(db, account.person_id) if account else None


def pastors(db: Session) -> list[Person]:
    result = []
    for account_id in access.church_holders(db, PASTORS):
        person = _person_of_account(db, account_id)
        if person is not None and person.anonymized_at is None:
            result.append(person)
    return result


def leaders_of(db: Session, person_id: int) -> list[Person]:
    mine = cells.cells_of(db, person_id)
    by_cell = cells.leaders_by_cell(db, {c.id for c, _ in mine})
    result: dict[int, Person] = {}
    for cell, _ in mine:
        for leader in by_cell.get(cell.id, []):
            if leader.id != person_id:
                result[leader.id] = leader
    return list(result.values())


def _least_busy(db: Session, candidates: list[Person]) -> Person | None:
    if not candidates:
        return None
    ids = [c.id for c in candidates]
    open_counts = dict(
        db.execute(
            select(FollowUpTask.assignee_person_id, func.count())
            .where(FollowUpTask.done_at.is_(None), FollowUpTask.assignee_person_id.in_(ids))
            .group_by(FollowUpTask.assignee_person_id)
        ).all()
    )
    return min(candidates, key=lambda c: (open_counts.get(c.id, 0), ids.index(c.id)))


def assignee_for(db: Session, person: Person, level: int) -> tuple[Person | None, int]:
    """Who answers for the task at a level, skipping levels nobody fills."""
    if level == 0:
        team = [
            p for p in (people.get_person(db, pid) for pid in settings(db)["consolidators"]) if p is not None and p.anonymized_at is None and p.id != person.id
        ]
        chosen = _least_busy(db, team)
        if chosen is not None:
            return chosen, 0
        level = 1
    if level == 1:
        chosen = _least_busy(db, leaders_of(db, person.id))
        if chosen is not None:
            return chosen, 1
        level = 2
    return _least_busy(db, [p for p in pastors(db) if p.id != person.id]), 2


# --- consolidation tasks (F1-14) ------------------------------------------------------------


def open_task(db: Session, person: Person, enrollment: JourneyEnrollment | None) -> FollowUpTask:
    assignee, level = assignee_for(db, person, 0)
    task = FollowUpTask(
        person_id=person.id,
        enrollment_id=enrollment.id if enrollment else None,
        assignee_person_id=assignee.id if assignee else None,
        escalation_level=level,
        due_at=utcnow() + timedelta(hours=FIRST_CONTACT_HOURS),
    )
    db.add(task)
    db.flush()
    _notify(db, task, assignee)
    return task


def _notify(db: Session, task: FollowUpTask, assignee: Person | None) -> None:
    if assignee is None:
        return
    email = assignee.email or db.scalar(select(UserAccount.email).where(UserAccount.person_id == assignee.id))
    if email:
        outbox.enqueue(db, TASK_EMAIL, {"to": email, "task_id": task.id})


def task_by_public_id(db: Session, public_id: str) -> FollowUpTask:
    uid = records._uuid(public_id)
    task = db.scalar(select(FollowUpTask).where(FollowUpTask.public_id == uid)) if uid else None
    if task is None:
        raise not_found("Tarefa não encontrada.")
    return task


def register_task(db: Session, task: FollowUpTask, outcome: str, actor_account_id: int | None) -> None:
    """Two taps: open the task, choose what happened."""
    from app.modules.privacy import service as privacy  # privacy imports people at module level

    if task.done_at is not None:
        raise conflict("already_done", "Essa tarefa já foi concluída.")
    if outcome not in TASK_OUTCOMES:
        raise bad_request("invalid_outcome", "Resultado inválido.")
    now = utcnow()
    task.attempts += 1
    task.last_attempt_at = now
    records.add_timeline(
        db,
        task.person_id,
        "cuidado",
        f"Primeiro contato: {TASK_OUTCOMES[outcome].lower()}",
        ref_type="follow_up_task",
        ref_id=task.id,
        actor_account_id=actor_account_id,
    )
    if outcome == "nao_atendeu":
        db.flush()
        return
    task.done_at = now
    task.done_by_account_id = actor_account_id
    task.outcome = outcome
    enrollment = db.get(JourneyEnrollment, task.enrollment_id) if task.enrollment_id else None
    if outcome == "contato_feito" and enrollment is not None:
        contact = next((s for s in steps(db, enrollment.track_id) if s.completion == "contato"), None)
        if contact is not None:
            mark_step(db, enrollment, contact, actor_account_id)
    if outcome == "nao_quer_contato":
        privacy.set_consent(
            db, person_id=task.person_id, purpose="contato", granted=False, given_by_person_id=task.person_id, actor_account_id=actor_account_id
        )
        if enrollment is not None and enrollment.status == "ativo":
            enrollment.status = "encerrado"
    db.flush()


def escalate(db: Session, now: datetime | None = None) -> int:
    """Move open tasks up: to the leader at 72 h and to a pastor at 5 days."""
    now = now or utcnow()
    moved = 0
    for task in db.scalars(select(FollowUpTask).where(FollowUpTask.done_at.is_(None), FollowUpTask.escalation_level < 2)):
        age = now - task.created_at
        target = 2 if age >= timedelta(hours=TO_PASTOR_HOURS) else 1 if age >= timedelta(hours=TO_LEADER_HOURS) else 0
        if target <= task.escalation_level:
            continue
        person = people.get_person(db, task.person_id)
        assert person is not None
        assignee, level = assignee_for(db, person, target)
        task.escalation_level = level
        task.assignee_person_id = assignee.id if assignee else None
        records.add_timeline(
            db,
            task.person_id,
            "cuidado",
            "Primeiro contato atrasado: " + ("enviado ao líder" if level == 1 else "enviado ao pastor"),
            ref_type="follow_up_task",
            ref_id=task.id,
        )
        _notify(db, task, assignee)
        moved += 1
    db.flush()
    return moved


@outbox.handler(TASK_EMAIL)
def _send_task_email(db: Session, payload: dict) -> None:
    task = db.get(FollowUpTask, payload["task_id"])
    if task is None or task.done_at is not None:
        return
    person = people.get_person(db, task.person_id)
    if person is None or person.anonymized_at is not None:
        return
    first = person.display_name.split()[0]
    late = task.escalation_level > 0 and task.created_at < utcnow() - timedelta(hours=FIRST_CONTACT_HOURS)
    paragraphs = [
        f"{first} visitou a igreja e ainda não recebeu o primeiro contato." if late else f"{first} visitou a igreja e espera um contato de boas-vindas.",
        "Abra a tarefa, faça a ligação ou mande uma mensagem e registre o resultado em dois toques.",
    ]
    text, html = render("Tarefa de cuidado", paragraphs, button=("Abrir tarefas", f"{get_settings().public_url}/painel/cuidado"))
    send_email(Email(to=payload["to"], subject=f"Primeiro contato com {first}" + (" (atrasado)" if late else ""), text=text, html=html))


# --- absence alerts (F1-23) -----------------------------------------------------------------


def check_absences(db: Session, now: datetime | None = None) -> tuple[int, int]:
    """Open alerts for members without presence for N weeks; close those whose person returned."""
    now = now or utcnow()
    weeks = settings(db)["absence_weeks"]
    opened = closed = 0
    for alert in db.scalars(select(AbsenceAlert).where(AbsenceAlert.status == "aberto")):
        last = presence.last_presence(db, {alert.person_id}).get(alert.person_id)
        if last is not None and (alert.last_presence_at is None or last > alert.last_presence_at):
            alert.status = "voltou"
            alert.outcome = "voltou"
            alert.closed_at = now
            records.add_timeline(db, alert.person_id, "cuidado", "Voltou a participar depois de um tempo afastado", ref_type="absence_alert", ref_id=alert.id)
            closed += 1
    members = db.scalars(
        select(Person.id)
        .join(PersonStatus, PersonStatus.id == Person.status_id)
        .where(PersonStatus.counts_as_member.is_(True), PersonStatus.is_active.is_(True), Person.anonymized_at.is_(None), Person.deceased_at.is_(None))
    ).all()
    last_by_person = presence.last_presence(db, set(members))
    already = set(db.scalars(select(AbsenceAlert.person_id).where(AbsenceAlert.status == "aberto")))
    # Only people who have come at least once: at go-live nobody has presence, and nobody is "away".
    for person_id, last in last_by_person.items():
        if person_id in already or now - last < timedelta(weeks=weeks):
            continue
        recent = db.scalar(select(AbsenceAlert.id).where(AbsenceAlert.person_id == person_id, AbsenceAlert.last_presence_at == last))
        if recent is not None:  # already handled for this same absence
            continue
        mine = cells.cells_of(db, person_id)
        alert = AbsenceAlert(person_id=person_id, cell_id=mine[0][0].id if mine else None, weeks_absent=(now - last).days // 7, last_presence_at=last)
        db.add(alert)
        db.flush()
        records.add_timeline(db, person_id, "cuidado", f"Alerta: {alert.weeks_absent} semanas sem presença", ref_type="absence_alert", ref_id=alert.id)
        opened += 1
    db.flush()
    return opened, closed


def alert_by_public_id(db: Session, public_id: str) -> AbsenceAlert:
    uid = records._uuid(public_id)
    alert = db.scalar(select(AbsenceAlert).where(AbsenceAlert.public_id == uid)) if uid else None
    if alert is None:
        raise not_found("Alerta não encontrado.")
    return alert


def register_alert(db: Session, alert: AbsenceAlert, outcome: str, actor_account_id: int | None) -> None:
    if alert.status != "aberto":
        raise conflict("already_closed", "Esse alerta já foi fechado.")
    if outcome not in ALERT_OUTCOMES:
        raise bad_request("invalid_outcome", "Resultado inválido.")
    records.add_timeline(
        db,
        alert.person_id,
        "cuidado",
        f"Contato de cuidado: {ALERT_OUTCOMES[outcome].lower()}",
        ref_type="absence_alert",
        ref_id=alert.id,
        actor_account_id=actor_account_id,
    )
    if outcome == "nao_atendeu":
        db.flush()
        return
    alert.status = "contatado" if outcome == "contato_feito" else "voltou"
    alert.outcome = outcome
    alert.closed_at = utcnow()
    alert.closed_by_account_id = actor_account_id
    db.flush()


# --- sweep ----------------------------------------------------------------------------------


def auto_complete(db: Session) -> int:
    """Complete the automatic steps of active enrollments."""
    done = 0
    for enrollment in db.scalars(select(JourneyEnrollment).where(JourneyEnrollment.status == "ativo")).all():
        person = people.get_person(db, enrollment.person_id)
        if person is None or person.anonymized_at is not None:
            continue
        finished = done_steps(db, enrollment.id)
        for step in steps(db, enrollment.track_id):
            if step.id in finished or step.completion in {"manual", "contato"}:
                continue
            ok = False
            if step.completion == "celula":
                ok = bool(presence.people_with_presence(db, {person.id}, "cell_meeting"))
            elif step.completion.startswith("culto:"):
                ok = bool(presence.people_with_presence(db, {person.id}, "service", step.completion.split(":", 1)[1]))
            elif step.completion == "batismo":
                ok = person.baptism_date is not None
            elif step.completion == "ministerio":
                ok = bool(ministries.serving(db, {person.id}))
            elif step.completion == "membresia":
                ok = person.membership_date is not None or people.get_status(db, person).key == "membro"
            if ok and mark_step(db, enrollment, step, None, automatic=True):
                done += 1
            if enrollment.status != "ativo":
                break
    return done


def enroll_new_visitors(db: Session) -> int:
    track = db.scalar(select(JourneyTrack).where(JourneyTrack.is_default.is_(True), JourneyTrack.is_active.is_(True)))
    if track is None:
        return 0
    enrolled_any = select(JourneyEnrollment.person_id)
    # Only people who arrived through a visitor channel. Members registering themselves in the
    # signup campaign also start as "visitante", and must not get a welcome call each.
    arrived_as_visitor = select(RegistrationReview.person_id).where(RegistrationReview.source.in_(VISITOR_SOURCES))
    visitors = db.scalars(
        select(Person)
        .join(PersonStatus, PersonStatus.id == Person.status_id)
        .where(PersonStatus.key == "visitante", Person.anonymized_at.is_(None), Person.id.not_in(enrolled_any), Person.id.in_(arrived_as_visitor))
        .order_by(Person.id)
    ).all()
    for person in visitors:
        enroll(db, person, track)
    return len(visitors)


@dataclass
class SweepResult:
    enrolled: int
    steps: int
    escalated: int
    alerts_opened: int
    alerts_closed: int


def sweep(db: Session, now: datetime | None = None) -> SweepResult:
    enrolled = enroll_new_visitors(db)
    completed = auto_complete(db)
    escalated = escalate(db, now)
    opened, closed = check_absences(db, now)
    return SweepResult(enrolled, completed, escalated, opened, closed)


# --- numbers for the health dashboard (F1-40) -----------------------------------------------


def _default_track(db: Session) -> JourneyTrack | None:
    return db.scalar(select(JourneyTrack).where(JourneyTrack.is_default.is_(True), JourneyTrack.is_active.is_(True)).limit(1))


def _enrollments(db: Session, track: JourneyTrack, person_ids: set[int] | None, since: datetime | None) -> list[tuple[int, int]]:
    query = select(JourneyEnrollment.id, JourneyEnrollment.person_id).where(JourneyEnrollment.track_id == track.id)
    if person_ids is not None:
        query = query.where(JourneyEnrollment.person_id.in_(person_ids))
    if since is not None:
        query = query.where(JourneyEnrollment.created_at >= since)
    return [(e, p) for e, p in db.execute(query)]


def funnel(db: Session, person_ids: set[int] | None, since: datetime | None = None) -> dict | None:
    """Conversion by step of the default track: of the people enrolled, how many finished each step."""
    track = _default_track(db)
    if track is None:
        return None
    enrolled = [e for e, _ in _enrollments(db, track, person_ids, since)]
    steps = list(db.scalars(select(JourneyStep).where(JourneyStep.track_id == track.id, JourneyStep.is_active.is_(True)).order_by(JourneyStep.position)))
    out = []
    for step in steps:
        done = 0
        if enrolled:
            done = (
                db.scalar(
                    select(func.count())
                    .select_from(JourneyStepProgress)
                    .where(JourneyStepProgress.step_id == step.id, JourneyStepProgress.enrollment_id.in_(enrolled))
                )
                or 0
            )
        out.append({"id": str(step.public_id), "name": step.name, "enrolled": len(enrolled), "done": done})
    return {"track": track.name, "steps": out}


def step_people(db: Session, step_public_id: str, done: bool, person_ids: set[int] | None) -> set[int]:
    """People enrolled in the default track who did (or did not yet) finish the step."""
    track = _default_track(db)
    step = db.scalar(select(JourneyStep).where(JourneyStep.public_id == step_public_id))
    if track is None or step is None or step.track_id != track.id:
        return set()
    rows = _enrollments(db, track, person_ids, None)
    finished = set(
        db.scalars(
            select(JourneyStepProgress.enrollment_id).where(JourneyStepProgress.step_id == step.id, JourneyStepProgress.enrollment_id.in_([e for e, _ in rows]))
        )
    )
    return {p for e, p in rows if (e in finished) == done}


# --- data retention (LGPD, 12 months) ---------------------------------------------------------


def people_active_since(db: Session, cutoff: datetime) -> set[int]:
    """People with journey or consolidation activity since ``cutoff``."""
    enrolled = select(JourneyEnrollment.person_id).where(JourneyEnrollment.updated_at >= cutoff)
    tasks = select(FollowUpTask.person_id).where((FollowUpTask.created_at >= cutoff) | (FollowUpTask.done_at >= cutoff))
    return set(db.scalars(enrolled)) | set(db.scalars(tasks))
