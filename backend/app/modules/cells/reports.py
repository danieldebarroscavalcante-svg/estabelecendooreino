"""Weekly MER HOME report in under a minute (F1-21).

The phone opens a draft with the participants pre-marked as in the previous meeting, the leader
fixes the few who changed, adds visitors and sends. The report carries an id made by the phone,
so a report sent twice after a connection drop is stored once; sending again for the same date
corrects the presences.
"""

import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict
from app.core.time import local_tz, utcnow
from app.modules.cells import service as cells
from app.modules.cells.models import Cell, CellMeeting
from app.modules.people import records, reviews
from app.modules.people.models import Person
from app.modules.services import service as presence

CONTEXT = "cell_meeting"
SOURCE = "relatorio"
MAX_VISITORS = 30


def suggested_date(cell: Cell, today: date | None = None) -> date:
    """The most recent meeting day up to today (the report is usually sent the same night)."""
    today = today or utcnow().astimezone(local_tz()).date()
    return today - timedelta(days=(today.weekday() - cell.meeting_weekday) % 7)


def meeting_on(db: Session, cell: Cell, held_on: date) -> CellMeeting | None:
    return db.scalar(select(CellMeeting).where(CellMeeting.cell_id == cell.id, CellMeeting.held_on == held_on))


def previous_meeting(db: Session, cell: Cell, before: date) -> CellMeeting | None:
    return db.scalar(select(CellMeeting).where(CellMeeting.cell_id == cell.id, CellMeeting.held_on < before).order_by(CellMeeting.held_on.desc()).limit(1))


@dataclass
class Draft:
    held_on: date
    already_sent: bool
    people: list[tuple[Person, str, bool]]  # person, role, pre-marked
    visitors_count: int = 0
    offering_amount: Decimal | None = None
    notes: str | None = None


def draft(db: Session, cell: Cell, held_on: date | None = None) -> Draft:
    held_on = held_on or suggested_date(cell)
    existing = meeting_on(db, cell, held_on)
    if existing is not None:
        marked = presence.present_in(db, CONTEXT, existing.id)
    else:
        previous = previous_meeting(db, cell, held_on)
        # First report: everyone marked, the leader unmarks who missed. Afterwards, as last week.
        marked = presence.present_in(db, CONTEXT, previous.id) if previous else None
    rows = []
    for row in cells.members(db, cell):
        pre = True if marked is None else row.person.id in marked
        rows.append((row.person, row.membership.role, pre))
    result = Draft(held_on=held_on, already_sent=existing is not None, people=rows)
    if existing is not None:
        result.visitors_count = existing.visitors_count
        result.offering_amount = existing.offering_amount
        result.notes = existing.notes
    return result


@dataclass
class VisitorIn:
    full_name: str
    phone: str | None = None
    contact_consent: bool = False


@dataclass
class Submitted:
    meeting: CellMeeting
    created: bool
    new_people: list[Person] = field(default_factory=list)


def submit(
    db: Session,
    cell: Cell,
    *,
    client_id: uuid.UUID,
    held_on: date,
    present: set[int],
    visitors: list[VisitorIn],
    offering_amount: Decimal | None,
    notes: str | None,
    actor_account_id: int | None,
) -> Submitted:
    same = db.scalar(select(CellMeeting).where(CellMeeting.client_id == client_id))
    if same is not None:
        if same.cell_id != cell.id:
            raise conflict("client_id_taken", "Relatório inválido. Abra o relatório de novo.")
        return Submitted(same, False)
    today = utcnow().astimezone(local_tz()).date()
    if held_on > today or held_on < today - timedelta(days=60):
        raise bad_request("invalid_date", "A data do encontro precisa ser dos últimos 60 dias.")
    if len(visitors) > MAX_VISITORS:
        raise bad_request("too_many_visitors", "Informe no máximo 30 visitantes por relatório.")
    if offering_amount is not None and (offering_amount < 0 or offering_amount > Decimal("100000")):
        raise bad_request("invalid_offering", "Confira o valor da oferta.")
    members = {row.person.id for row in cells.members(db, cell)}
    unknown = present - members
    if unknown:
        raise bad_request("not_member", "Há pessoas marcadas que não participam do grupo. Atualize a lista.")

    new_people: list[Person] = []
    for visitor in visitors:
        name = " ".join(visitor.full_name.split())
        if len(name) < 3:
            raise bad_request("invalid_visitor", "Informe o nome completo de cada visitante.")
        if visitor.phone and not visitor.contact_consent:
            raise bad_request("visitor_consent", "Para guardar o telefone do visitante, confirme que ele autorizou o contato.")
        if visitor.phone:
            person = reviews.create_visitor(
                db,
                full_name=name,
                phone=visitor.phone,
                email=None,
                source="mer_home_relatorio",
                title=f"Visitou o {cells.label(db)} {cell.name}",
                details={"cell": cell.name},
                ip=None,
            )
        else:
            person = records.create(
                db,
                {"full_name": name, "status_key": "visitante"},
                allowed=records.STAFF_FIELDS,
                actor_account_id=actor_account_id,
                title=f"Visitou o {cells.label(db)} {cell.name}",
            )
            reviews.enqueue(db, person, "visitante", "mer_home_relatorio", {"cell": cell.name})
        cells.add_member(db, cell, person, "visitante", actor_account_id)
        new_people.append(person)
        present.add(person.id)

    meeting = meeting_on(db, cell, held_on)
    created = meeting is None
    if meeting is None:
        meeting = CellMeeting(cell_id=cell.id, held_on=held_on, client_id=client_id)
        db.add(meeting)
    else:
        meeting.client_id = client_id
    meeting.visitors_count = (meeting.visitors_count if not created else 0) + len(visitors)
    meeting.offering_amount = offering_amount
    meeting.notes = (notes or "").strip()[:1000] or None
    meeting.submitted_by_account_id = actor_account_id
    db.flush()

    added, _ = presence.set_presence(db, CONTEXT, meeting.id, present, SOURCE, actor_account_id)
    title = f"Presença no {cells.label(db)} {cell.name} de {held_on:%d/%m/%Y}"
    for person_id in added:
        records.add_timeline(db, person_id, "presenca", title, ref_type=CONTEXT, ref_id=meeting.id, actor_account_id=actor_account_id)
    return Submitted(meeting, created, new_people)


@dataclass
class MeetingRow:
    meeting: CellMeeting
    present: int


def history(db: Session, cell: Cell, limit: int = 12) -> list[MeetingRow]:
    meetings = db.scalars(select(CellMeeting).where(CellMeeting.cell_id == cell.id).order_by(CellMeeting.held_on.desc()).limit(limit))
    return [MeetingRow(m, len(presence.present_in(db, CONTEXT, m.id))) for m in meetings]


@dataclass
class Overview:
    cell: Cell
    last: CellMeeting | None
    last_present: int | None
    missing_last_week: bool


def overview(db: Session, scope: set[int] | None) -> list[Overview]:
    """For supervisors and pastors: which groups sent the report of the last meeting."""
    result = []
    for cell in cells.list_cells(db, scope, include_paused=False):
        last = db.scalar(select(CellMeeting).where(CellMeeting.cell_id == cell.id).order_by(CellMeeting.held_on.desc()).limit(1))
        expected = suggested_date(cell)
        result.append(Overview(cell, last, len(presence.present_in(db, CONTEXT, last.id)) if last else None, last is None or last.held_on < expected))
    return result
