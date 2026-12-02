"""Events: settings and quotas, public registration, cancellation and the waiting list.

Ported from EVENTMER (events, tickets and waitlist services) keeping its rules: atomic seat
reservation, priority quota falling back to the general one, one active registration per e-mail,
reserved quotas outside the public registration and a 24 h hold for whoever is called from the list.
"""

import contextlib
import re
import secrets
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError, bad_request, conflict, not_found
from app.core.time import utcnow
from app.modules.access.service import AccessContext
from app.modules.church import service as church
from app.modules.events import people_link
from app.modules.events.models import EVENT_STATUSES, Event, EventOrder, EventSession, EventTeamMember, Ticket, TicketType, WaitlistEntry, registration_limit
from app.modules.events.tokens import sign_order_token, verify_order_token, verify_waitlist_token
from app.modules.ministries import service as ministries
from app.modules.outbox import service as outbox

GENERAL_NAME = "Entrada gratuita"
PRIORITY_NAME = "Prioridade (PCD, idosos, gestantes)"
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I
HOLD_HOURS = 24
WAITLIST_ACTIVE = ("waiting", "notified")
TICKET_EMAIL = "event_ticket_email"
WAITLIST_EMAIL = "event_waitlist_email"

# Levels inside an event, as in EVENTMER. "numeros" only sees totals (treasury and fiscal council, note 5).
RANK = {"numeros": 0, "recepcao": 1, "producao": 2, "admin": 3}
LEVEL_LABEL = {"admin": "Administração", "producao": "Produção", "recepcao": "Recepção", "numeros": "Só números"}


def unprocessable(message: str) -> AppError:
    return AppError(422, "invalid", message)


def normalize_email(email: str) -> str:
    return email.strip().lower()


# --- reach ----------------------------------------------------------------------------------


def _church_wide(ctx: AccessContext, permission: str, *, without_notes: bool = True) -> bool:
    return any(
        g.permission == permission and (not g.notes or not without_notes) and (g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church"))
        for g in ctx.grants
    )


def level_of(db: Session, ctx: AccessContext, event: Event) -> str | None:
    """The caller's level in the event, or None when they do not reach it."""
    if _church_wide(ctx, "event_management.write"):
        return "admin"
    ministry_scope = ministries.ministry_ids_in_scope(db, ctx, "event_management.write", include_own=False)
    if event.ministry_id is not None and ministry_scope and event.ministry_id in ministry_scope:
        return "admin"
    if event.id in ctx.scope_ids("event_management.write", "event"):
        member = db.scalar(select(EventTeamMember).where(EventTeamMember.event_id == event.id, EventTeamMember.person_id == ctx.person_id))
        return member.level if member else "recepcao"
    if _church_wide(ctx, "event_management.read", without_notes=False):
        return "numeros"
    return None


def can(level: str | None, needed: str) -> bool:
    return level is not None and RANK[level] >= RANK[needed]


def events_for(db: Session, ctx: AccessContext) -> list[tuple[Event, str]]:
    result = []
    for event in db.scalars(select(Event).order_by(Event.created_at.desc())):
        level = level_of(db, ctx, event)
        if level is not None:
            result.append((event, level))
    return result


def creatable_ministries(db: Session, ctx: AccessContext) -> set[int] | None:
    """Ministries the caller may create events for. None = any (and events without a ministry)."""
    if _church_wide(ctx, "event_management.write"):
        return None
    return ministries.ministry_ids_in_scope(db, ctx, "event_management.write", include_own=False) or set()


# --- events and settings --------------------------------------------------------------------


def by_slug(db: Session, slug: str) -> Event:
    event = db.scalar(select(Event).where(Event.slug == slug))
    if event is None:
        raise not_found("Evento não encontrado.")
    return event


def slugify(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:70] or "evento"


def _unique_slug(db: Session, base: str) -> str:
    slug, n = base, 2
    while db.scalar(select(Event.id).where(Event.slug == slug)) is not None:
        slug, n = f"{base}-{n}", n + 1
    return slug


def main_session(db: Session, event: Event) -> EventSession:
    """As in EVENTMER: the event has one main session (the first)."""
    session = db.scalar(select(EventSession).where(EventSession.event_id == event.id).order_by(EventSession.starts_at).limit(1))
    if session is None:
        raise conflict("no_session", "Evento sem sessão configurada.")
    return session


def types_of(db: Session, session: EventSession) -> list[TicketType]:
    return list(db.scalars(select(TicketType).where(TicketType.session_id == session.id).order_by(TicketType.sort_order, TicketType.id)))


def _single(types: list[TicketType], kind: str) -> TicketType | None:
    return next((t for t in types if t.kind == kind), None)


@dataclass
class SettingsIn:
    starts_at: datetime
    doors_open_at: datetime | None
    capacity: int
    overbooking_percent: int
    max_tickets_per_order: int
    priority_quota: int
    reserved_quotas: list[dict]  # {"id": public id or None, "name", "quantity"}
    status: str | None = None
    title: str | None = None
    subtitle: str | None = None
    venue_name: str | None = None
    venue_address: str | None = None
    description: str | None = None


def create_event(db: Session, *, title: str, starts_at: datetime, capacity: int, ministry_id: int | None, account_id: int | None) -> Event:
    title = " ".join(title.split())
    if len(title) < 3:
        raise bad_request("invalid_title", "Informe o nome do evento.")
    site = church.primary_site(db)
    event = Event(
        slug=_unique_slug(db, slugify(title)),
        title=title,
        status="draft",
        ministry_id=ministry_id,
        site_id=site.id if site else None,
        venue_name=site.name if site else None,
        checkin_code=new_checkin_code(),
        created_by_account_id=account_id,
    )
    db.add(event)
    db.flush()
    db.add(EventSession(event_id=event.id, name="Principal", starts_at=starts_at, capacity=max(1, capacity)))
    db.flush()
    update_settings(
        db,
        event,
        SettingsIn(
            starts_at=starts_at, doors_open_at=None, capacity=capacity, overbooking_percent=0, max_tickets_per_order=5, priority_quota=0, reserved_quotas=[]
        ),
    )
    return event


def update_settings(db: Session, event: Event, data: SettingsIn) -> None:
    """Apply the settings recalculating the quotas.

    Accepted = seats + margin. Priority and reserved are fixed quotas; the free public entry keeps
    the rest. No quota may go below what was already issued.
    """
    if data.capacity < 1 or not 0 <= data.overbooking_percent <= 100 or not 1 <= data.max_tickets_per_order <= 20 or data.priority_quota < 0:
        raise unprocessable("Confira lotação, margem, limite por inscrição e cota de prioridade.")
    if data.status is not None and data.status not in EVENT_STATUSES:
        raise unprocessable("Situação inválida.")
    if data.doors_open_at is not None and data.doors_open_at >= data.starts_at:
        raise unprocessable("As portas abrem antes do início.")
    session = main_session(db, event)
    types = types_of(db, session)
    limit = registration_limit(data.capacity, data.overbooking_percent)
    if limit < session.reserved_count:
        raise unprocessable(f"Já existem {session.reserved_count} inscrições; o total aceito não pode ficar em {limit}.")
    reserved_total = sum(int(q["quantity"]) for q in data.reserved_quotas)
    general_quantity = limit - data.priority_quota - reserved_total
    if general_quantity < 0:
        raise unprocessable(f"Prioridade ({data.priority_quota}) + reservados ({reserved_total}) ultrapassam o total aceito ({limit}).")

    general = _single(types, "general")
    priority = _single(types, "priority")
    if general is None:
        general = TicketType(session_id=session.id, kind="general", name=GENERAL_NAME, sort_order=1, reserved_count=0)
        db.add(general)
    if priority is None:
        priority = TicketType(session_id=session.id, kind="priority", name=PRIORITY_NAME, is_priority=True, sort_order=2, reserved_count=0)
        db.add(priority)
    for ticket_type, quantity, label in ((general, general_quantity, "entrada gratuita"), (priority, data.priority_quota, "prioridade")):
        if quantity < (ticket_type.reserved_count or 0):
            raise unprocessable(f"A cota de {label} não pode ficar abaixo de {ticket_type.reserved_count} (ingressos já emitidos).")
        ticket_type.quantity = quantity

    existing = {str(t.public_id): t for t in types if t.kind == "reserved"}
    kept: set[str] = set()
    for order, quota in enumerate(data.reserved_quotas, start=10):
        name = " ".join(str(quota.get("name") or "").split())[:100]
        quantity = int(quota["quantity"])
        if len(name) < 2 or quantity < 0:
            raise unprocessable("Dê um nome e uma quantidade a cada cota reservada.")
        if quota.get("id"):
            ticket_type = existing.get(str(quota["id"]))
            if ticket_type is None:
                raise unprocessable(f"Cota reservada '{name}' não encontrada.")
            if quantity < ticket_type.reserved_count:
                raise unprocessable(f"A cota '{name}' não pode ficar abaixo de {ticket_type.reserved_count} (ingressos já emitidos).")
            kept.add(str(quota["id"]))
        else:
            ticket_type = TicketType(session_id=session.id, kind="reserved", reserved_count=0)
            db.add(ticket_type)
        ticket_type.name = name
        ticket_type.quantity = quantity
        ticket_type.is_hidden = True
        ticket_type.sort_order = order
    for public_id, ticket_type in existing.items():
        if public_id not in kept:
            if ticket_type.reserved_count:
                raise unprocessable(f"A cota '{ticket_type.name}' já tem ingressos emitidos e não pode ser removida.")
            db.delete(ticket_type)

    session.capacity = data.capacity
    session.overbooking_percent = data.overbooking_percent
    session.starts_at = data.starts_at
    session.doors_open_at = data.doors_open_at
    event.max_tickets_per_order = data.max_tickets_per_order
    if data.status is not None:
        event.status = data.status
    if data.title is not None and len(data.title.strip()) >= 3:
        event.title = " ".join(data.title.split())[:150]
    for field in ("subtitle", "venue_name", "venue_address", "description"):
        value = getattr(data, field)
        if value is not None:
            setattr(event, field, value.strip() or None)
    db.flush()


def new_checkin_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))


# --- availability and the waiting list -------------------------------------------------------


def _public_types(db: Session, session: EventSession) -> dict[str, TicketType]:
    rows = db.scalars(
        select(TicketType).where(TicketType.session_id == session.id, TicketType.kind.in_(("general", "priority"))).execution_options(populate_existing=True)
    )
    return {t.kind: t for t in rows}


def raw_remaining(db: Session, event: Event) -> int:
    """Seats of the public registration (general + priority), ignoring the waiting list."""
    session = main_session(db, event)
    total = db.execute(
        select(func.coalesce(func.sum(TicketType.quantity - TicketType.reserved_count), 0)).where(
            TicketType.session_id == session.id, TicketType.kind.in_(("general", "priority"))
        )
    ).scalar_one()
    return max(0, int(total))


def active_holds(db: Session, event: Event, exclude_id: int | None = None) -> int:
    stmt = select(func.coalesce(func.sum(WaitlistEntry.quantity), 0)).where(
        WaitlistEntry.event_id == event.id, WaitlistEntry.status == "notified", WaitlistEntry.hold_until > utcnow()
    )
    if exclude_id is not None:
        stmt = stmt.where(WaitlistEntry.id != exclude_id)
    return int(db.execute(stmt).scalar_one())


def available_for_public(db: Session, event: Event, exclude_id: int | None = None) -> int:
    """Seats anyone may take now: held seats belong to whoever was called from the list."""
    return max(0, raw_remaining(db, event) - active_holds(db, event, exclude_id))


def priority_available(db: Session, event: Event) -> int:
    types = _public_types(db, main_session(db, event))
    priority = types.get("priority")
    return max(0, priority.quantity - priority.reserved_count) if priority else 0


def waiting_count(db: Session, event: Event) -> int:
    return int(db.scalar(select(func.count()).where(WaitlistEntry.event_id == event.id, WaitlistEntry.status == "waiting")) or 0)


def expire_holds(db: Session, event: Event) -> int:
    expired = list(
        db.scalars(select(WaitlistEntry).where(WaitlistEntry.event_id == event.id, WaitlistEntry.status == "notified", WaitlistEntry.hold_until <= utcnow()))
    )
    for entry in expired:
        entry.status = "expired"
    db.flush()
    return len(expired)


def position_of(db: Session, entry: WaitlistEntry) -> int:
    return int(
        db.scalar(select(func.count()).where(WaitlistEntry.event_id == entry.event_id, WaitlistEntry.status == "waiting", WaitlistEntry.id <= entry.id)) or 0
    )


def entry_from_token(db: Session, event: Event, token: str | None) -> WaitlistEntry | None:
    public_id = verify_waitlist_token(token) if token else None
    if not public_id:
        return None
    entry = db.scalar(select(WaitlistEntry).where(WaitlistEntry.public_id == public_id))
    if entry is None or entry.event_id != event.id or entry.status != "notified" or entry.hold_until is None or entry.hold_until <= utcnow():
        return None
    return entry


def join_waitlist(db: Session, event: Event, *, name: str, email: str, phone: str | None, quantity: int, consent: bool) -> tuple[WaitlistEntry, int, bool]:
    if event.status != "open":
        raise conflict("closed", "As inscrições não estão abertas.")
    if not consent:
        raise unprocessable("É preciso aceitar os termos de uso e a política de privacidade.")
    if not 1 <= quantity <= event.max_tickets_per_order:
        raise unprocessable(f"Máximo de {event.max_tickets_per_order} pessoas por inscrição.")
    email = normalize_email(email)
    existing = db.scalar(
        select(WaitlistEntry).where(WaitlistEntry.event_id == event.id, WaitlistEntry.email == email, WaitlistEntry.status.in_(WAITLIST_ACTIVE))
    )
    if existing:
        return existing, position_of(db, existing), True
    expire_holds(db, event)
    if available_for_public(db, event) >= quantity:
        raise conflict("seats_left", "Ainda há vagas! Recarregue a página e faça sua inscrição.")
    entry = WaitlistEntry(
        event_id=event.id, name=" ".join(name.split()), email=email, phone=(phone or "").strip() or None, quantity=quantity, consent_at=utcnow()
    )
    db.add(entry)
    db.flush()
    position = position_of(db, entry)
    outbox.enqueue(db, WAITLIST_EMAIL, {"entry_id": entry.id, "kind": "joined", "position": position})
    return entry, position, False


def notify_next(db: Session, event: Event) -> tuple[int, int]:
    """Call the next ones in line for the free seats. Returns (called, seats still free)."""
    expire_holds(db, event)
    free = available_for_public(db, event)
    if event.status != "open" or free <= 0:
        return 0, free
    now = utcnow()
    called = 0
    for entry in db.scalars(select(WaitlistEntry).where(WaitlistEntry.event_id == event.id, WaitlistEntry.status == "waiting").order_by(WaitlistEntry.id)):
        if free <= 0:
            break
        if entry.quantity > free:
            continue  # a group bigger than the free seats waits for the next release
        entry.status = "notified"
        entry.notified_at = now
        entry.hold_until = now + timedelta(hours=HOLD_HOURS)
        free -= entry.quantity
        called += 1
        outbox.enqueue(db, WAITLIST_EMAIL, {"entry_id": entry.id, "kind": "invite"})
    db.flush()
    return called, free


def _mark_registered(db: Session, event: Event, email: str, invited: WaitlistEntry | None) -> None:
    entries = list(
        db.scalars(select(WaitlistEntry).where(WaitlistEntry.event_id == event.id, WaitlistEntry.email == email, WaitlistEntry.status.in_(WAITLIST_ACTIVE)))
    )
    if invited is not None and invited not in entries:
        entries.append(invited)
    for entry in entries:
        entry.status = "registered"


def waitlist_rows(db: Session, event: Event) -> list[tuple[WaitlistEntry, int | None]]:
    position = 0
    rows = []
    for entry in db.scalars(select(WaitlistEntry).where(WaitlistEntry.event_id == event.id).order_by(WaitlistEntry.id)):
        if entry.status == "waiting":
            position += 1
        rows.append((entry, position if entry.status == "waiting" else None))
    return rows


def sweep(db: Session) -> int:
    """Worker: expired holds go to the next in line (EVENTMER only did it when the page opened)."""
    called = 0
    for event in db.scalars(select(Event).where(Event.status == "open")):
        called += notify_next(db, event)[0]
    return called


# --- registration ---------------------------------------------------------------------------


@dataclass
class Attendee:
    name: str
    age_group: str = "adulto"
    priority: bool = False
    accessibility_need: str | None = None


def public_event(db: Session, slug: str) -> Event:
    event = db.scalar(select(Event).where(Event.slug == slug))
    if event is None or event.status == "draft":
        raise not_found("Evento não encontrado.")
    return event


def public_upcoming(db: Session, limit: int = 6) -> list[tuple[Event, EventSession]]:
    """Events the site may show: published or open, with the main session still ahead."""
    first = (
        select(EventSession.event_id, func.min(EventSession.starts_at).label("starts_at"))
        .where(EventSession.starts_at >= utcnow())
        .group_by(EventSession.event_id)
        .subquery()
    )
    rows = db.execute(
        select(Event, EventSession)
        .join(first, first.c.event_id == Event.id)
        .join(EventSession, (EventSession.event_id == Event.id) & (EventSession.starts_at == first.c.starts_at))
        .where(Event.status.in_(("published", "open")))
        .order_by(first.c.starts_at)
        .limit(limit)
    )
    return [(e, s) for e, s in rows]


def _reserve(db: Session, ticket_type: TicketType, quantity: int) -> bool:
    """Atomic: only increments when it fits (no overbooking under simultaneous access)."""
    if quantity <= 0:
        return True
    result = db.execute(
        update(TicketType)
        .where(TicketType.id == ticket_type.id, TicketType.reserved_count + quantity <= TicketType.quantity)
        .values(reserved_count=TicketType.reserved_count + quantity)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def _release(db: Session, ticket_type_id: int, session_id: int, quantity: int) -> None:
    db.execute(
        update(TicketType)
        .where(TicketType.id == ticket_type_id)
        .values(reserved_count=TicketType.reserved_count - quantity)
        .execution_options(synchronize_session=False)
    )
    db.execute(
        update(EventSession)
        .where(EventSession.id == session_id)
        .values(reserved_count=EventSession.reserved_count - quantity)
        .execution_options(synchronize_session=False)
    )


def _new_code(db: Session, event: Event) -> str:
    prefix = "".join(ch for ch in event.slug.upper() if ch.isalpha())[:3] or "EVT"
    for _ in range(10):
        code = f"{prefix}-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(5))
        if db.scalar(select(EventOrder.id).where(EventOrder.code == code)) is None:
            return code
    raise RuntimeError("Não foi possível gerar um código de inscrição único.")


def _sold_out(left: int) -> AppError:
    if left <= 0:
        return conflict("sold_out", "Inscrições esgotadas.")
    return conflict("few_left", f"Restam apenas {left} vaga(s). Reduza o número de pessoas e tente de novo.")


def create_order(
    db: Session,
    event: Event,
    *,
    buyer_name: str,
    buyer_email: str,
    buyer_phone: str | None,
    attendees: list[Attendee],
    consent: bool,
    source: str | None = None,
    waitlist_token: str | None = None,
    is_test: bool = False,
) -> EventOrder:
    """Create a registration. A test one ("Teste geral") works in any status and skips the one-per-e-mail rule."""
    if event.status != "open" and not is_test:
        raise conflict("closed", "As inscrições não estão abertas.")
    if not consent:
        raise unprocessable("É preciso aceitar os termos de uso e a política de privacidade.")
    if not attendees:
        raise unprocessable("Informe ao menos uma pessoa.")
    if len(attendees) > event.max_tickets_per_order:
        raise unprocessable(f"Cada inscrição pode ter no máximo {event.max_tickets_per_order} pessoas.")
    email = normalize_email(buyer_email)
    if not is_test:
        existing = db.scalar(
            select(EventOrder.id).where(
                EventOrder.event_id == event.id, EventOrder.buyer_email == email, EventOrder.status == "confirmed", EventOrder.is_test.is_(False)
            )
        )
        if existing is not None:
            raise conflict("already_registered", "Já existe uma inscrição com este e-mail. Use “Reenviar meu ingresso” para recebê-lo de novo.")

    session = main_session(db, event)
    types = _public_types(db, session)
    general, priority = types.get("general"), types.get("priority")
    if general is None:
        raise conflict("no_tickets", "Evento sem ingressos configurados.")
    invited = None if is_test else entry_from_token(db, event, waitlist_token)
    available = available_for_public(db, event, invited.id if invited else None)
    if len(attendees) > available:
        raise _sold_out(available)

    # Priority uses its own quota; if it does not fit the group, those people go to the general
    # quota (the priority care stays marked on the ticket).
    wanting = [i for i, a in enumerate(attendees) if a.priority]
    in_priority: set[int] = set()
    savepoint = db.begin_nested()
    if wanting and priority is not None and _reserve(db, priority, len(wanting)):
        in_priority = set(wanting)
    if not _reserve(db, general, len(attendees) - len(in_priority)):
        savepoint.rollback()
        db.refresh(general)
        raise _sold_out(general.quantity - general.reserved_count)
    savepoint.commit()

    db.execute(
        update(EventSession)
        .where(EventSession.id == session.id)
        .values(reserved_count=EventSession.reserved_count + len(attendees))
        .execution_options(synchronize_session=False)
    )
    order = EventOrder(
        code=_new_code(db, event),
        event_id=event.id,
        buyer_name=" ".join(buyer_name.split())[:150],
        buyer_email=email,
        buyer_phone=(buyer_phone or "").strip()[:30] or None,
        status="confirmed",
        source=(source or "").strip()[:80] or None,
        consent_at=utcnow(),
        is_test=is_test,
    )
    db.add(order)
    db.flush()
    for i, attendee in enumerate(attendees):  # keeps the order given in the form
        db.add(
            Ticket(
                order_id=order.id,
                ticket_type_id=(priority if i in in_priority else general).id,
                session_id=session.id,
                attendee_name=" ".join(attendee.name.split())[:150],
                age_group=attendee.age_group if attendee.age_group in ("adulto", "crianca", "idoso") else "adulto",
                accessibility_need=(attendee.accessibility_need or "").strip()[:200] or ("Atendimento prioritário" if attendee.priority else None),
                status="valid",
            )
        )
    if not is_test:
        _mark_registered(db, event, email, invited)
    db.flush()
    if not is_test:
        people_link.link_order(db, order)  # F1-28: registrations become people
    send_ticket(db, order)
    return order


def send_ticket(db: Session, order: EventOrder) -> None:
    outbox.enqueue(db, TICKET_EMAIL, {"order_id": order.id})


def tickets_of(db: Session, order: EventOrder) -> list[Ticket]:
    return list(db.scalars(select(Ticket).where(Ticket.order_id == order.id).order_by(Ticket.id).execution_options(populate_existing=True)))


def order_from_token(db: Session, token: str) -> EventOrder:
    public_id = verify_order_token(token)
    order = None
    if public_id:
        try:
            order = db.scalar(select(EventOrder).where(EventOrder.public_id == uuid.UUID(public_id)))
        except ValueError:
            order = None
    if order is None:
        raise not_found("Inscrição não encontrada. Confira o link.")
    return order


def order_token(order: EventOrder) -> str:
    return sign_order_token(str(order.public_id))


def find_active_order(db: Session, event: Event, email: str) -> EventOrder | None:
    return db.scalar(
        select(EventOrder).where(
            EventOrder.event_id == event.id, EventOrder.buyer_email == normalize_email(email), EventOrder.status == "confirmed", EventOrder.is_test.is_(False)
        )
    )


def cancel(db: Session, order: EventOrder, ticket_ids: list[str]) -> None:
    """Cancel some tickets (or all with an empty list). The seats go back, and the list is called."""
    if order.status != "confirmed":
        raise conflict("cancelled", "Esta inscrição já foi cancelada.")
    tickets = tickets_of(db, order)
    targets = [t for t in tickets if not ticket_ids or str(t.public_id) in ticket_ids]
    if ticket_ids and len(targets) != len(set(ticket_ids)):
        raise not_found("Ingresso não encontrado nesta inscrição.")
    if any(t.status == "used" for t in targets):
        raise conflict("used", "Ingresso já utilizado na entrada não pode ser cancelado.")
    now = utcnow()
    for ticket in targets:
        if ticket.status != "valid":
            continue
        ticket.status = "cancelled"
        ticket.cancelled_at = now
        _release(db, ticket.ticket_type_id, ticket.session_id, 1)
    if all(t.status == "cancelled" for t in tickets):
        order.status = "cancelled"
        order.cancelled_at = now
    db.flush()
    event = db.get(Event, order.event_id)
    assert event is not None
    notify_next(db, event)


def delete_test_orders(db: Session, event: Event) -> int:
    """Remove the "Teste geral" registrations and their entries, giving the seats back."""
    from app.modules.events.models import EventCheckin

    orders = list(db.scalars(select(EventOrder).where(EventOrder.event_id == event.id, EventOrder.is_test.is_(True))))
    for order in orders:
        for ticket in tickets_of(db, order):
            if ticket.status in ("valid", "used"):
                _release(db, ticket.ticket_type_id, ticket.session_id, 1)
            for checkin in db.scalars(select(EventCheckin).where(EventCheckin.ticket_id == ticket.id)):
                db.delete(checkin)
            db.delete(ticket)
        db.flush()  # tickets first: the order's cascade would otherwise remove them under SQLAlchemy's feet
        db.delete(order)
    db.flush()
    return len(orders)


def orders_of(db: Session, event: Event) -> list[EventOrder]:
    """Registrations, newest first (the "Inscritos" screen)."""
    return list(db.scalars(select(EventOrder).where(EventOrder.event_id == event.id).order_by(EventOrder.created_at.desc(), EventOrder.id.desc())))


def order_by_code(db: Session, event: Event, code: str) -> EventOrder:
    order = db.scalar(select(EventOrder).where(EventOrder.event_id == event.id, EventOrder.code == code.strip().upper()))
    if order is None:
        raise not_found("Inscrição não encontrada.")
    return order


def fix_order(db: Session, order: EventOrder, *, buyer_name: str, buyer_email: str, buyer_phone: str | None, names: dict[str, str]) -> None:
    """Fix contact and names typed wrong. The new e-mail still follows one registration per e-mail."""
    email = normalize_email(buyer_email)
    if email != order.buyer_email and order.status == "confirmed" and not order.is_test:
        clash = db.scalar(
            select(EventOrder.code).where(
                EventOrder.event_id == order.event_id,
                EventOrder.buyer_email == email,
                EventOrder.status == "confirmed",
                EventOrder.is_test.is_(False),
                EventOrder.id != order.id,
            )
        )
        if clash:
            raise conflict("email_in_use", f"Este e-mail já está na inscrição {clash}.")
    clean = " ".join(buyer_name.split())
    if len(clean) < 2:
        raise unprocessable("Informe o nome do responsável.")
    order.buyer_name = clean[:150]
    order.buyer_email = email
    order.buyer_phone = (buyer_phone or "").strip()[:30] or None
    tickets = {str(t.public_id): t for t in tickets_of(db, order)}
    for ticket_id, name in names.items():
        ticket = tickets.get(ticket_id)
        if ticket is None:
            raise not_found("Ingresso não encontrado nesta inscrição.")
        if len(" ".join(name.split())) < 2:
            raise unprocessable("Informe o nome de cada pessoa.")
        ticket.attendee_name = " ".join(name.split())[:150]
    db.flush()


# --- "Teste geral" --------------------------------------------------------------------------

TEST_PEOPLE = [Attendee("Responsável"), Attendee("Criança", age_group="crianca"), Attendee("Idosa", age_group="idoso", priority=True)]


def create_test_order(db: Session, event: Event, *, email: str, name: str) -> EventOrder:
    """A whole registration for the team to rehearse: ticket e-mail, QR at the door and removal."""
    return create_order(
        db,
        event,
        buyer_name=f"TESTE · {name}",
        buyer_email=email,
        buyer_phone=None,
        attendees=[Attendee(f"TESTE · {a.name}", a.age_group, a.priority) for a in TEST_PEOPLE],
        consent=True,
        source="teste geral",
        is_test=True,
    )


def test_orders(db: Session, event: Event) -> list[tuple[EventOrder, int, int]]:
    """(order, people, present) of each test registration."""
    result = []
    for order in db.scalars(select(EventOrder).where(EventOrder.event_id == event.id, EventOrder.is_test.is_(True)).order_by(EventOrder.id)):
        tickets = tickets_of(db, order)
        result.append((order, sum(1 for t in tickets if t.status != "cancelled"), sum(1 for t in tickets if t.status == "used")))
    return result


# --- numbers --------------------------------------------------------------------------------

AGE_GROUPS = {"adulto": "Adultos", "crianca": "Crianças", "idoso": "Idosos"}
WAITLIST_LABEL = {
    "waiting": "Aguardando",
    "notified": "Avisados (vaga guardada)",
    "registered": "Inscritos pela lista",
    "expired": "Não usaram a vaga",
    "left": "Saíram",
}


def stats(db: Session, event: Event) -> dict:
    """Totals of the event, without names (what treasury and fiscal council also see, note 5)."""
    from collections import Counter

    from app.core.time import local_tz

    session = main_session(db, event)
    rows = db.execute(
        select(Ticket, EventOrder, TicketType.kind)
        .join(EventOrder, EventOrder.id == Ticket.order_id)
        .join(TicketType, TicketType.id == Ticket.ticket_type_id)
        .where(EventOrder.event_id == event.id, EventOrder.is_test.is_(False))
    ).all()
    active = [(t, o, k) for t, o, k in rows if t.status in ("valid", "used")]
    by_age = Counter(t.age_group for t, _, _ in active)
    by_day = Counter(o.created_at.astimezone(local_tz()).date() for _, o, _ in rows)
    by_source = Counter((o.source or "Link direto") for _, o, _ in active)
    waitlist = Counter(db.scalars(select(WaitlistEntry.status).where(WaitlistEntry.event_id == event.id)))
    orders = {o.id: o for _, o, _ in rows}
    return {
        "capacity": session.capacity,
        "registration_limit": session.registration_limit,
        "registered": len(active),
        "present": sum(1 for t, _, _ in active if t.status == "used"),
        "cancelled": sum(1 for t, _, _ in rows if t.status == "cancelled"),
        "orders": sum(1 for o in orders.values() if o.status == "confirmed"),
        "priority": sum(1 for t, _, k in active if k == "priority" or t.accessibility_need),
        "by_age": [{"label": label, "people": by_age.get(key, 0)} for key, label in AGE_GROUPS.items()],
        "by_day": [{"label": f"{day:%d/%m}", "people": n} for day, n in sorted(by_day.items())],
        "by_source": [{"label": label, "people": n} for label, n in by_source.most_common()],
        "waitlist": [{"label": WAITLIST_LABEL[k], "people": waitlist[k]} for k in WAITLIST_LABEL if waitlist.get(k)],
        "emails_not_sent": sum(1 for o in orders.values() if o.status == "confirmed" and o.email_sent_at is None),
    }


# --- event team -----------------------------------------------------------------------------

TEAM_EMAIL = "event_team_email"
TEAM_LEVELS = ("admin", "producao", "recepcao")


def team(db: Session, event: Event) -> list[EventTeamMember]:
    return list(db.scalars(select(EventTeamMember).where(EventTeamMember.event_id == event.id).order_by(EventTeamMember.id)))


def add_team_member(db: Session, ctx: AccessContext, event: Event, *, person_id: int, account_id: int | None, level: str, ip: str | None) -> EventTeamMember:
    """Access comes from the volunteer role scoped to the event; the level says what they do there."""
    from app.modules.access import service as access

    if level not in TEAM_LEVELS:
        raise unprocessable("Nível inválido.")
    if account_id is None:
        raise bad_request("no_account", "Essa pessoa ainda não entrou no app. Peça para ela entrar uma vez e tente de novo.")
    if db.scalar(select(EventTeamMember.id).where(EventTeamMember.event_id == event.id, EventTeamMember.person_id == person_id)) is not None:
        raise conflict("already_in_team", "Essa pessoa já está na equipe do evento.")
    assignment = access.assign_role(db, ctx, account_id=account_id, role_key="volunteer", scope_type="event", scope_id=event.id, ip=ip)
    member = EventTeamMember(event_id=event.id, person_id=person_id, level=level, role_assignment_id=assignment.id)
    db.add(member)
    db.flush()
    outbox.enqueue(db, TEAM_EMAIL, {"member_id": member.id})
    return member


def team_member(db: Session, event: Event, person_id: int) -> EventTeamMember:
    member = db.scalar(select(EventTeamMember).where(EventTeamMember.event_id == event.id, EventTeamMember.person_id == person_id))
    if member is None:
        raise not_found("Essa pessoa não está na equipe do evento.")
    return member


def change_level(db: Session, member: EventTeamMember, level: str) -> None:
    if level not in TEAM_LEVELS:
        raise unprocessable("Nível inválido.")
    member.level = level
    db.flush()


def remove_team_member(db: Session, ctx: AccessContext, member: EventTeamMember, ip: str | None) -> None:
    from app.modules.access import service as access

    if member.role_assignment_id is not None:
        # Already revoked elsewhere (Papéis e acesso)? The team row goes anyway.
        with contextlib.suppress(AppError):
            access.revoke_assignment(db, ctx, member.role_assignment_id, ip=ip)
    db.delete(member)
    db.flush()


# --- data retention (LGPD, 12 months) ---------------------------------------------------------

ANON_NAME = "Pessoa anonimizada"


def people_active_since(db: Session, cutoff: datetime) -> set[int]:
    """People registered, or registering others, for an event happening since ``cutoff``."""
    last = select(EventSession.event_id).group_by(EventSession.event_id).having(func.max(EventSession.starts_at) >= cutoff)
    orders = select(EventOrder.buyer_person_id).where(EventOrder.event_id.in_(last), EventOrder.buyer_person_id.is_not(None))
    tickets = select(Ticket.person_id).join(EventOrder, EventOrder.id == Ticket.order_id).where(EventOrder.event_id.in_(last), Ticket.person_id.is_not(None))
    return set(db.scalars(orders)) | set(db.scalars(tickets))


def purge_old_registrations(db: Session, cutoff: datetime, keep_person_ids: set[int]) -> int:
    """Erase the identification of registrations for events that ended before ``cutoff``.

    Registrations of people who stay in the church record (``keep_person_ids``: members and people with an
    account) are kept. The count of tickets and checkins stays for the event numbers.
    """
    ended = select(EventSession.event_id).group_by(EventSession.event_id).having(func.max(EventSession.starts_at) < cutoff)
    orders = list(db.scalars(select(EventOrder).where(EventOrder.event_id.in_(ended), EventOrder.buyer_name != ANON_NAME, EventOrder.is_test.is_(False))))
    erased = 0
    for order in orders:
        if order.buyer_person_id in keep_person_ids:
            continue
        order.buyer_name = ANON_NAME
        order.buyer_email = f"anonimizado-{order.id}@invalid.local"
        order.buyer_phone = None
        order.buyer_person_id = None
        for ticket in db.scalars(select(Ticket).where(Ticket.order_id == order.id)):
            if ticket.person_id in keep_person_ids:
                continue
            ticket.attendee_name = ANON_NAME
            ticket.accessibility_need = None
            ticket.person_id = None
        erased += 1
    waiting = list(db.scalars(select(WaitlistEntry).where(WaitlistEntry.event_id.in_(ended), WaitlistEntry.name != ANON_NAME)))
    for entry in waiting:
        entry.name = ANON_NAME
        entry.email = f"anonimizado-{entry.id}@invalid.local"
        entry.phone = None
        erased += 1
    db.flush()
    return erased
