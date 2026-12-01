"""Event reception: QR reading, search by name, the whole family at once and the counters.

Ported from EVENTMER (checkin service). Entries are atomic (valid -> used), so two phones reading
the same QR never let the same ticket in twice.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError, conflict, forbidden, not_found
from app.core.time import local_tz, utcnow
from app.modules.events import people_link
from app.modules.events.models import Event, EventCheckin, EventOrder, Ticket, TicketType
from app.modules.events.service import main_session
from app.modules.events.tokens import code_fingerprint, verify_qr


@dataclass
class Operator:
    event: Event
    name: str
    account_id: int | None
    can_undo_any: bool  # production and above undo any entry; reception only their own


@dataclass
class AttendeeView:
    ticket: Ticket
    type_name: str
    priority: bool
    checked_in_by: str | None


@dataclass
class OrderView:
    order: EventOrder
    attendees: list[AttendeeView] = field(default_factory=list)


@dataclass
class Summary:
    capacity: int
    registration_limit: int
    registered: int
    present: int
    priority_present: int


@dataclass
class Result:
    result: str  # ok, already, cancelled, invalid, other_event
    message: str
    summary: Summary
    attendee: AttendeeView | None = None
    order: OrderView | None = None


def operator_from_code_token(db: Session, event: Event, claims: dict | None) -> Operator:
    if claims is None or claims.get("event") != event.id or not event.checkin_code or claims.get("cv") != code_fingerprint(event.checkin_code):
        raise AppError(401, "reception_expired", "Acesso da recepção expirado. Entre novamente.")
    return Operator(event=event, name=str(claims["name"]), account_id=None, can_undo_any=False)


def summary(db: Session, event: Event) -> Summary:
    session = main_session(db, event)
    rows = db.execute(
        select(Ticket.status, TicketType.kind, Ticket.accessibility_need, func.count())
        .join(TicketType, TicketType.id == Ticket.ticket_type_id)
        .join(EventOrder, EventOrder.id == Ticket.order_id)
        .where(Ticket.session_id == session.id)
        .group_by(Ticket.status, TicketType.kind, Ticket.accessibility_need)
    ).all()
    registered = sum(n for st, _, _, n in rows if st in ("valid", "used"))
    present = sum(n for st, _, _, n in rows if st == "used")
    priority_present = sum(n for st, kind, need, n in rows if st == "used" and (kind == "priority" or need))
    return Summary(session.capacity, session.registration_limit, registered, present, priority_present)


def _last_operator(db: Session, ticket_ids: list[int]) -> dict[int, str]:
    if not ticket_ids:
        return {}
    rows = db.execute(
        select(EventCheckin.ticket_id, EventCheckin.operator_name)
        .where(EventCheckin.ticket_id.in_(ticket_ids), EventCheckin.undone_at.is_(None))
        .order_by(EventCheckin.id)
    ).all()
    return {ticket_id: name or "" for ticket_id, name in rows}


def attendees(db: Session, tickets: list[Ticket]) -> list[AttendeeView]:
    if not tickets:
        return []
    types = {t.id: t for t in db.scalars(select(TicketType).where(TicketType.id.in_({t.ticket_type_id for t in tickets})))}
    operators = _last_operator(db, [t.id for t in tickets if t.status == "used"])
    return [
        AttendeeView(
            ticket=t,
            type_name=types[t.ticket_type_id].name,
            priority=types[t.ticket_type_id].kind == "priority" or bool(t.accessibility_need),
            checked_in_by=operators.get(t.id),
        )
        for t in tickets
    ]


def order_view(db: Session, order: EventOrder) -> OrderView:
    # populate_existing: the atomic UPDATE does not refresh objects already in the session.
    tickets = list(db.scalars(select(Ticket).where(Ticket.order_id == order.id).order_by(Ticket.id).execution_options(populate_existing=True)))
    return OrderView(order, attendees(db, tickets))


def search(db: Session, event: Event, query: str, limit: int = 15) -> list[OrderView]:
    q = " ".join(query.split())
    if len(q) < 2:
        return []
    like = f"%{q}%"
    order_ids = list(
        db.scalars(
            select(EventOrder.id)
            .outerjoin(Ticket, Ticket.order_id == EventOrder.id)
            .where(
                EventOrder.event_id == event.id,
                or_(
                    func.unaccent(Ticket.attendee_name).ilike(func.unaccent(like)),
                    func.unaccent(EventOrder.buyer_name).ilike(func.unaccent(like)),
                    EventOrder.code.ilike(like),
                    EventOrder.buyer_email.ilike(like),
                ),
            )
            .group_by(EventOrder.id)
            .order_by(func.min(EventOrder.buyer_name))
            .limit(limit)
        )
    )
    orders = db.scalars(select(EventOrder).where(EventOrder.id.in_(order_ids or [-1])))
    return sorted((order_view(db, o) for o in orders), key=lambda v: v.order.buyer_name.lower())


def _check_in(db: Session, op: Operator, ticket: Ticket, method: str, device_id: str | None, client_uuid: str | None = None) -> bool:
    now = utcnow()
    result = db.execute(
        update(Ticket)
        .where(Ticket.id == ticket.id, Ticket.status == "valid")
        .values(status="used", checked_in_at=now)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        return False
    db.add(
        EventCheckin(
            ticket_id=ticket.id,
            session_id=ticket.session_id,
            operator_account_id=op.account_id,
            operator_name=op.name,
            method=method,
            device_id=(device_id or "")[:64] or None,
            client_uuid=client_uuid,
            checked_in_at=now,
        )
    )
    db.flush()
    people_link.attended(db, ticket)
    return True


def _time(value: datetime | None) -> str:
    return value.astimezone(local_tz()).strftime("%H:%M") if value else ""


def _result_for(db: Session, op: Operator, ticket: Ticket, done: bool) -> Result:
    order = db.get(EventOrder, ticket.order_id)
    assert order is not None
    view = order_view(db, order)
    me = next(a for a in view.attendees if a.ticket.id == ticket.id)
    if done:
        result, message = "ok", "Entrada liberada"
    elif me.ticket.status == "used":
        by = f" por {me.checked_in_by}" if me.checked_in_by else ""
        result, message = "already", f"Já entrou às {_time(me.ticket.checked_in_at)}{by}"
    else:
        result, message = "cancelled", "Ingresso cancelado"
    return Result(result, message, summary(db, op.event), me, view)


def _ticket_of_event(db: Session, op: Operator, public_id: str) -> Ticket | None:
    try:
        uid = uuid.UUID(public_id)
    except ValueError:
        return None
    ticket = db.scalar(select(Ticket).where(Ticket.public_id == uid))
    if ticket is None or ticket.session_id != main_session(db, op.event).id:
        return None
    return ticket


def scan(db: Session, op: Operator, qr: str, device_id: str | None) -> Result:
    public_id = verify_qr(qr)
    if public_id is None:
        return Result("invalid", "QR Code inválido", summary(db, op.event))
    ticket = _ticket_of_event(db, op, public_id)
    if ticket is None:
        return Result("other_event", "Ingresso de outro evento", summary(db, op.event))
    return _result_for(db, op, ticket, _check_in(db, op, ticket, "qr", device_id))


def manual(db: Session, op: Operator, ticket_public_id: str) -> Result:
    ticket = _ticket_of_event(db, op, ticket_public_id)
    if ticket is None:
        raise not_found("Ingresso não encontrado.")
    return _result_for(db, op, ticket, _check_in(db, op, ticket, "manual", None))


def check_in_order(db: Session, op: Operator, code: str) -> OrderView:
    order = db.scalar(select(EventOrder).where(EventOrder.code == code.strip().upper(), EventOrder.event_id == op.event.id))
    if order is None:
        raise not_found("Inscrição não encontrada.")
    for ticket in db.scalars(select(Ticket).where(Ticket.order_id == order.id)):
        _check_in(db, op, ticket, "manual", None)
    return order_view(db, order)


def undo(db: Session, op: Operator, ticket_public_id: str) -> OrderView:
    ticket = _ticket_of_event(db, op, ticket_public_id)
    if ticket is None:
        raise not_found("Ingresso não encontrado.")
    last = db.scalar(
        select(EventCheckin).where(EventCheckin.ticket_id == ticket.id, EventCheckin.undone_at.is_(None)).order_by(EventCheckin.id.desc()).limit(1)
    )
    if ticket.status != "used" or last is None:
        raise conflict("no_entry", "Este ingresso não tem entrada registrada.")
    # A volunteer undoes only their own reading (a mistake at the door); production undoes any.
    if not op.can_undo_any and last.operator_name != op.name:
        raise forbidden("Só quem registrou a entrada (ou a coordenação) pode desfazer.")
    last.undone_at = utcnow()
    last.undone_by_account_id = op.account_id
    last.undone_by_name = op.name
    ticket.status = "valid"
    ticket.checked_in_at = None
    db.flush()
    order = db.get(EventOrder, ticket.order_id)
    assert order is not None
    return order_view(db, order)
