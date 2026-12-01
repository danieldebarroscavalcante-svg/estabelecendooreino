"""Events (F1-27): public page and registration, "my tickets", the panel and the reception.

Reach comes from the matrix row "Eventos: gestão" (see service.level_of):
- secretariat and pastors administer every event; a ministry leader, the events of the ministry;
- a volunteer assigned to an event works there at the level the event team gave them;
- treasury and fiscal council see totals only (note 5).
Reception volunteers without an account enter with the event's reception code (note 7).
"""

import csv
import io
from datetime import datetime

import segno
from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import ratelimit
from app.core.db import get_db
from app.core.errors import AppError, bad_request, forbidden, not_found
from app.core.time import local_tz
from app.modules.access.deps import client_ip, get_access, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.events import checkin as reception
from app.modules.events import emails as messages
from app.modules.events import service as events
from app.modules.events.models import Event, EventBroadcast, EventOrder, Ticket, TicketType, WaitlistEntry
from app.modules.events.tokens import read_reception_token, reception_token, sign_qr
from app.modules.identity.models import UserAccount
from app.modules.ministries import service as ministries
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people import service as people

router = APIRouter(prefix="/events", tags=["eventos"])
public_router = APIRouter(prefix="/public", tags=["público"])
reception_router = APIRouter(prefix="/event-reception/{slug}", tags=["recepção de eventos"])

# Generous per IP: at a service, many families register over the same Wi-Fi.
ORDERS_PER_MINUTE = 60
RESENDS_PER_10_MIN = 5
WAITLIST_PER_10_MIN = 20
RECEPTION_LOGINS_PER_10_MIN = 10


def _limit(key: str, limit: int, seconds: int) -> None:
    if not ratelimit.allow(key, limit, seconds):
        raise AppError(429, "too_many", "Muitas tentativas. Espere alguns minutos e tente de novo.")


# --- shapes ---------------------------------------------------------------------------------


class AttendeeIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    age_group: str = Field(default="adulto", pattern="^(adulto|crianca|idoso)$")
    priority: bool = False
    accessibility_need: str | None = Field(default=None, max_length=200)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Informe o nome.")
        return value


class OrderIn(BaseModel):
    buyer_name: str = Field(min_length=2, max_length=150)
    buyer_email: EmailStr
    buyer_phone: str | None = Field(default=None, max_length=30)
    attendees: list[AttendeeIn] = Field(min_length=1, max_length=50)
    consent: bool
    source: str | None = Field(default=None, max_length=80)
    website: str | None = Field(default=None, description="Honeypot: must stay empty")
    waitlist_token: str | None = Field(default=None, max_length=120)


class CancelIn(BaseModel):
    ticket_ids: list[str] = Field(default_factory=list, description="Empty cancels the whole registration")


class ResendIn(BaseModel):
    email: EmailStr


class WaitlistIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    quantity: int = Field(ge=1, le=20)
    consent: bool
    website: str | None = None


class QuotaIn(BaseModel):
    id: str | None = None
    name: str = Field(min_length=2, max_length=100)
    quantity: int = Field(ge=0, le=100000)


class SettingsBody(BaseModel):
    title: str | None = Field(default=None, max_length=150)
    subtitle: str | None = Field(default=None, max_length=255)
    status: str | None = None
    starts_at: datetime
    doors_open_at: datetime | None = None
    capacity: int = Field(ge=1, le=100000)
    overbooking_percent: int = Field(ge=0, le=100)
    max_tickets_per_order: int = Field(ge=1, le=20)
    priority_quota: int = Field(ge=0, le=100000)
    reserved_quotas: list[QuotaIn] = Field(default_factory=list, max_length=20)
    venue_name: str | None = Field(default=None, max_length=150)
    venue_address: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=5000)


class CreateIn(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    starts_at: datetime
    capacity: int = Field(ge=1, le=100000)
    ministry_id: str | None = None


class ReceptionLoginIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    code: str = Field(min_length=4, max_length=12)


class ScanIn(BaseModel):
    qr: str = Field(max_length=200)
    device_id: str | None = Field(default=None, max_length=64)


# --- output helpers -------------------------------------------------------------------------


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=local_tz())


def _public_event(db: Session, event: Event, invited: WaitlistEntry | None = None) -> dict:
    session = events.main_session(db, event)
    available = events.available_for_public(db, event, invited.id if invited else None)
    return {
        "slug": event.slug,
        "title": event.title,
        "subtitle": event.subtitle,
        "description": event.description,
        "venue_name": event.venue_name,
        "venue_address": event.venue_address,
        "status": event.status,
        "starts_at": session.starts_at,
        "doors_open_at": session.doors_open_at,
        "max_tickets_per_order": event.max_tickets_per_order,
        "available": available,
        "priority_available": min(available, events.priority_available(db, event)),
        "waitlist_waiting": events.waiting_count(db, event),
        "invite": {"name": invited.name, "quantity": invited.quantity, "hold_until": invited.hold_until} if invited else None,
    }


def _order_out(db: Session, order: EventOrder) -> dict:
    event = db.get(Event, order.event_id)
    assert event is not None
    return {
        "code": order.code,
        "token": events.order_token(order),
        "status": order.status,
        "buyer_name": order.buyer_name,
        "buyer_email": order.buyer_email,
        "created_at": order.created_at,
        "email_sent": order.email_sent_at is not None,
        "event": _public_event(db, event),
        "tickets": [
            {
                "id": str(v.ticket.public_id),
                "attendee_name": v.ticket.attendee_name,
                "age_group": v.ticket.age_group,
                "type_name": v.type_name,
                "priority": v.priority,
                "accessibility_need": v.ticket.accessibility_need,
                "status": v.ticket.status,
                "qr": sign_qr(str(v.ticket.public_id)) if v.ticket.status == "valid" else None,
                "qr_image": segno.make(sign_qr(str(v.ticket.public_id)), error="m").svg_data_uri(scale=6, border=2) if v.ticket.status == "valid" else None,
            }
            for v in reception.attendees(db, events.tickets_of(db, order))
        ],
    }


def _attendee_out(view: reception.AttendeeView) -> dict:
    t = view.ticket
    return {
        "id": str(t.public_id),
        "name": t.attendee_name,
        "age_group": t.age_group,
        "type_name": view.type_name,
        "priority": view.priority,
        "accessibility_need": t.accessibility_need,
        "status": t.status,
        "checked_in_at": t.checked_in_at,
        "checked_in_by": view.checked_in_by,
    }


def _order_brief(view: reception.OrderView) -> dict:
    return {"code": view.order.code, "buyer_name": view.order.buyer_name, "tickets": [_attendee_out(a) for a in view.attendees]}


def _summary_out(summary: reception.Summary) -> dict:
    return summary.__dict__


def _result_out(result: reception.Result) -> dict:
    return {
        "result": result.result,
        "message": result.message,
        "summary": _summary_out(result.summary),
        "ticket": _attendee_out(result.attendee) if result.attendee else None,
        "order": _order_brief(result.order) if result.order else None,
    }


# --- public ---------------------------------------------------------------------------------


@public_router.get("/events/{slug}")
def get_public_event(slug: str, lista: str | None = Query(default=None, max_length=120), db: Session = Depends(get_db)) -> dict:
    event = events.public_event(db, slug)
    # Expired holds go to the next in line also when someone opens the page.
    if events.expire_holds(db, event):
        events.notify_next(db, event)
    outbox.commit(db)
    return _public_event(db, event, events.entry_from_token(db, event, lista))


@public_router.post("/events/{slug}/orders", status_code=201)
def create_order(slug: str, body: OrderIn, request: Request, db: Session = Depends(get_db)) -> dict:
    _limit(f"event-order:{client_ip(request)}", ORDERS_PER_MINUTE, 60)
    if body.website:  # a robot filled the invisible field
        raise bad_request("bot", "Não foi possível concluir a inscrição.")
    event = events.public_event(db, slug)
    order = events.create_order(
        db,
        event,
        buyer_name=body.buyer_name,
        buyer_email=str(body.buyer_email),
        buyer_phone=body.buyer_phone,
        attendees=[events.Attendee(a.name, a.age_group, a.priority, a.accessibility_need) for a in body.attendees],
        consent=body.consent,
        source=body.source,
        waitlist_token=body.waitlist_token,
    )
    outbox.commit(db)
    db.refresh(order)
    return _order_out(db, order)


@public_router.post("/events/{slug}/resend", status_code=202)
def resend(slug: str, body: ResendIn, request: Request, db: Session = Depends(get_db)) -> dict:
    """Resend the ticket. The answer is always the same, so it never reveals who registered."""
    _limit(f"event-resend:{client_ip(request)}:{str(body.email).lower()}", RESENDS_PER_10_MIN, 600)
    order = events.find_active_order(db, events.public_event(db, slug), str(body.email))
    if order is not None:
        events.send_ticket(db, order)
        outbox.commit(db)
    return {"detail": "Se houver uma inscrição com este e-mail, enviaremos o ingresso em instantes."}


@public_router.post("/events/{slug}/waitlist", status_code=201)
def join_waitlist(slug: str, body: WaitlistIn, request: Request, db: Session = Depends(get_db)) -> dict:
    _limit(f"event-waitlist:{client_ip(request)}", WAITLIST_PER_10_MIN, 600)
    if body.website:
        raise bad_request("bot", "Não foi possível concluir.")
    entry, position, already = events.join_waitlist(
        db, events.public_event(db, slug), name=body.name, email=str(body.email), phone=body.phone, quantity=body.quantity, consent=body.consent
    )
    outbox.commit(db)
    return {"position": position, "quantity": entry.quantity, "already": already}


@public_router.get("/event-orders/{token}")
def get_order(token: str, db: Session = Depends(get_db)) -> dict:
    return _order_out(db, events.order_from_token(db, token))


@public_router.post("/event-orders/{token}/cancel")
def cancel_order(token: str, body: CancelIn, db: Session = Depends(get_db)) -> dict:
    order = events.order_from_token(db, token)
    events.cancel(db, order, body.ticket_ids)
    outbox.commit(db)
    return _order_out(db, order)


# --- panel ----------------------------------------------------------------------------------


event_writer = require("event_management.write")


def event_reader(ctx: AccessContext = Depends(get_access)) -> AccessContext:
    """Read access to the panel: "event_management.read" or ".write". A volunteer on an event team
    has only write (E·t) and still needs to see the event; the level then decides what they see."""
    if ctx.legal_pending:
        raise AppError(428, "legal_pending", "Leia e aceite os termos para continuar.")
    if not (ctx.has_any("event_management.read") or ctx.has_any("event_management.write")):
        raise forbidden()
    return ctx


def _event_for(db: Session, ctx: AccessContext, slug: str, needed: str) -> tuple[Event, str]:
    event = db.scalar(select(Event).where(Event.slug == slug))
    level = events.level_of(db, ctx, event) if event else None
    if event is None or level is None:
        raise not_found("Evento não encontrado.")
    if not events.can(level, needed):
        raise forbidden()
    return event, level


def _summary(db: Session, event: Event, level: str) -> dict:
    session = events.main_session(db, event)
    ministry = ministries.ministry_by_id(db, event.ministry_id) if event.ministry_id else None
    return {
        "slug": event.slug,
        "title": event.title,
        "status": event.status,
        "starts_at": session.starts_at,
        "capacity": session.capacity,
        "registration_limit": session.registration_limit,
        "registered": session.reserved_count,
        "ministry": ministry.name if ministry else None,
        "level": level,
        "level_label": events.LEVEL_LABEL[level],
    }


def _settings_out(db: Session, event: Event, level: str) -> dict:
    session = events.main_session(db, event)
    types = events.types_of(db, session)
    general = next((t for t in types if t.kind == "general"), None)
    priority = next((t for t in types if t.kind == "priority"), None)
    return {
        **_summary(db, event, level),
        "subtitle": event.subtitle,
        "venue_name": event.venue_name,
        "venue_address": event.venue_address,
        "description": event.description,
        "doors_open_at": session.doors_open_at,
        "overbooking_percent": session.overbooking_percent,
        "max_tickets_per_order": event.max_tickets_per_order,
        "priority_quota": priority.quantity if priority else 0,
        "reserved_quotas": [
            {"id": str(t.public_id), "name": t.name, "quantity": t.quantity, "issued": t.reserved_count} for t in types if t.kind == "reserved"
        ],
        "general": {"quantity": general.quantity if general else 0, "issued": general.reserved_count if general else 0},
        "priority": {"quantity": priority.quantity if priority else 0, "issued": priority.reserved_count if priority else 0},
        "can_edit": events.can(level, "admin"),
        "can_view_people": events.can(level, "producao"),
    }


@router.get("")
def list_events(db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> dict:
    allowed = events.creatable_ministries(db, ctx)
    can_create = allowed is None or bool(allowed)
    options = []
    if can_create:
        options = [{"id": str(m.public_id), "name": m.name} for m in ministries.list_ministries(db, allowed) if m.is_active]
    return {
        "can_create": can_create,
        "ministry_required": allowed is not None,
        "ministries": options,
        "items": [_summary(db, event, level) for event, level in events.events_for(db, ctx)],
    }


@router.post("", status_code=201)
def create_event(body: CreateIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    allowed = events.creatable_ministries(db, ctx)
    ministry_id = ministries.by_public_id(db, body.ministry_id).id if body.ministry_id else None
    if allowed is not None and (ministry_id is None or ministry_id not in allowed):
        raise forbidden("Escolha um ministério que você lidera.")
    event = events.create_event(
        db, title=body.title, starts_at=_aware(body.starts_at), capacity=body.capacity, ministry_id=ministry_id, account_id=ctx.account_id
    )
    audit.record(db, actor_account_id=ctx.account_id, action="event.create", entity="event", entity_id=event.id, ip=client_ip(request))
    db.commit()
    return _settings_out(db, event, "admin")


@router.get("/{slug}")
def get_settings(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> dict:
    event, level = _event_for(db, ctx, slug, "numeros")
    return _settings_out(db, event, level)


@router.put("/{slug}")
def update_settings(slug: str, body: SettingsBody, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    event, level = _event_for(db, ctx, slug, "admin")
    events.update_settings(
        db,
        event,
        events.SettingsIn(
            starts_at=_aware(body.starts_at),
            doors_open_at=_aware(body.doors_open_at) if body.doors_open_at else None,
            capacity=body.capacity,
            overbooking_percent=body.overbooking_percent,
            max_tickets_per_order=body.max_tickets_per_order,
            priority_quota=body.priority_quota,
            reserved_quotas=[q.model_dump() for q in body.reserved_quotas],
            status=body.status,
            title=body.title,
            subtitle=body.subtitle,
            venue_name=body.venue_name,
            venue_address=body.venue_address,
            description=body.description,
        ),
    )
    # More seats or registration reopened: call the waiting list.
    events.notify_next(db, event)
    audit.record(db, actor_account_id=ctx.account_id, action="event.update", entity="event", entity_id=event.id, ip=client_ip(request))
    outbox.commit(db)
    return _settings_out(db, event, level)


@router.get("/{slug}/reception")
def reception_info(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> dict:
    event, _ = _event_for(db, ctx, slug, "producao")
    return {"code": event.checkin_code, "path": f"/recepcao/evento/{event.slug}"}


@router.post("/{slug}/reception/code")
def new_reception_code(slug: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    """A new code: whoever entered with the old one must enter again."""
    event, _ = _event_for(db, ctx, slug, "admin")
    event.checkin_code = events.new_checkin_code()
    audit.record(db, actor_account_id=ctx.account_id, action="event.reception_code", entity="event", entity_id=event.id, ip=client_ip(request))
    db.commit()
    return {"code": event.checkin_code, "path": f"/recepcao/evento/{event.slug}"}


def _rows(db: Session, event: Event) -> list[dict]:
    rows = db.execute(
        select(EventOrder, Ticket, TicketType)
        .join(Ticket, Ticket.order_id == EventOrder.id)
        .join(TicketType, TicketType.id == Ticket.ticket_type_id)
        .where(EventOrder.event_id == event.id)
        .order_by(EventOrder.buyer_name, EventOrder.id, Ticket.id)
    ).all()
    return [
        {
            "code": o.code,
            "buyer_name": o.buyer_name,
            "buyer_email": o.buyer_email,
            "buyer_phone": o.buyer_phone,
            "attendee_name": t.attendee_name,
            "age_group": t.age_group,
            "ticket_type": tt.name,
            "priority": tt.kind == "priority" or bool(t.accessibility_need),
            "accessibility_need": t.accessibility_need,
            "status": t.status,
            "checked_in_at": t.checked_in_at,
            "registered_at": o.created_at,
            "source": o.source,
            "is_test": o.is_test,
        }
        for o, t, tt in rows
    ]


@router.get("/{slug}/attendees")
def list_attendees(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> list[dict]:
    event, _ = _event_for(db, ctx, slug, "producao")
    return _rows(db, event)


@router.get("/{slug}/attendees.csv")
def attendees_csv(slug: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> StreamingResponse:
    event, _ = _event_for(db, ctx, slug, "producao")
    # Matrix: exporting (⤓) is for the secretariat and the senior pastor; the event team reads on screen.
    if not ctx.has_any("event_management.export"):
        raise forbidden("A planilha fica com a secretaria e o pastor presidente.")
    labels = {
        "code": "Inscrição", "buyer_name": "Responsável", "buyer_email": "E-mail", "buyer_phone": "Telefone",
        "attendee_name": "Participante", "age_group": "Faixa etária", "ticket_type": "Tipo", "priority": "Prioridade",
        "accessibility_need": "Necessidade", "status": "Situação", "checked_in_at": "Entrada", "registered_at": "Inscrito em", "source": "Origem",
    }  # fmt: skip
    status_pt = {"valid": "Inscrito", "used": "Presente", "cancelled": "Cancelado"}
    buffer = io.StringIO()
    buffer.write("﻿")  # BOM: accents show right in Excel
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(labels.values())
    for row in _rows(db, event):
        if row["is_test"]:
            continue
        row["priority"] = "Sim" if row["priority"] else ""
        row["status"] = status_pt.get(row["status"], row["status"])
        row["checked_in_at"] = row["checked_in_at"].astimezone(local_tz()).strftime("%d/%m %H:%M") if row["checked_in_at"] else ""
        row["registered_at"] = row["registered_at"].astimezone(local_tz()).strftime("%d/%m/%Y %H:%M")
        writer.writerow(row[key] or "" for key in labels)
    audit.record(db, actor_account_id=ctx.account_id, action="event.export", entity="event", entity_id=event.id, ip=client_ip(request))
    db.commit()
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="inscritos-{slug}.csv"'},
    )


class FixAttendeeIn(BaseModel):
    id: str
    name: str = Field(min_length=2, max_length=150)


class FixOrderIn(BaseModel):
    buyer_name: str = Field(min_length=2, max_length=150)
    buyer_email: EmailStr
    buyer_phone: str | None = Field(default=None, max_length=30)
    attendees: list[FixAttendeeIn] = Field(default_factory=list, max_length=50)


def _registration_out(db: Session, order: EventOrder) -> dict:
    return {
        "code": order.code,
        "buyer_name": order.buyer_name,
        "buyer_email": order.buyer_email,
        "buyer_phone": order.buyer_phone,
        "status": order.status,
        "is_test": order.is_test,
        "source": order.source,
        "created_at": order.created_at,
        "email_sent": order.email_sent_at is not None,
        "tickets": [
            {
                "id": str(v.ticket.public_id),
                "attendee_name": v.ticket.attendee_name,
                "age_group": v.ticket.age_group,
                "type_name": v.type_name,
                "priority": v.priority,
                "accessibility_need": v.ticket.accessibility_need,
                "status": v.ticket.status,
                "checked_in_at": v.ticket.checked_in_at,
            }
            for v in reception.attendees(db, events.tickets_of(db, order))
        ],
    }


@router.get("/{slug}/registrations")
def list_registrations(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> list[dict]:
    """Registrations grouped by family, with contacts: production and above (reception does not see contacts)."""
    event, _ = _event_for(db, ctx, slug, "producao")
    return [_registration_out(db, o) for o in events.orders_of(db, event)]


@router.put("/{slug}/registrations/{code}")
def fix_registration(
    slug: str, code: str, body: FixOrderIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)
) -> dict:
    event, _ = _event_for(db, ctx, slug, "producao")
    order = events.order_by_code(db, event, code)
    events.fix_order(
        db, order, buyer_name=body.buyer_name, buyer_email=str(body.buyer_email), buyer_phone=body.buyer_phone, names={a.id: a.name for a in body.attendees}
    )
    audit.record(db, actor_account_id=ctx.account_id, action="event.fix_registration", entity="event_order", entity_id=order.id, ip=client_ip(request))
    db.commit()
    return _registration_out(db, order)


@router.post("/{slug}/registrations/{code}/resend")
def resend_registration(slug: str, code: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    event, _ = _event_for(db, ctx, slug, "producao")
    order = events.order_by_code(db, event, code)
    if order.status != "confirmed":
        raise AppError(409, "cancelled", "Inscrição cancelada: não há ingresso para reenviar.")
    events.send_ticket(db, order)
    outbox.commit(db)
    return {"ok": True}


@router.post("/{slug}/registrations/{code}/cancel")
def cancel_registration(
    slug: str, code: str, body: CancelIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)
) -> dict:
    event, _ = _event_for(db, ctx, slug, "admin")
    order = events.order_by_code(db, event, code)
    events.cancel(db, order, body.ticket_ids)
    audit.record(db, actor_account_id=ctx.account_id, action="event.cancel_registration", entity="event_order", entity_id=order.id, ip=client_ip(request))
    outbox.commit(db)
    return _registration_out(db, order)


@router.get("/{slug}/waitlist")
def list_waitlist(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> list[dict]:
    event, _ = _event_for(db, ctx, slug, "producao")
    return [
        {
            "id": str(e.public_id),
            "position": position,
            "name": e.name,
            "email": e.email,
            "phone": e.phone,
            "quantity": e.quantity,
            "status": e.status,
            "created_at": e.created_at,
            "hold_until": e.hold_until,
        }
        for e, position in events.waitlist_rows(db, event)
    ]


@router.post("/{slug}/waitlist/notify")
def notify_waitlist(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    event, _ = _event_for(db, ctx, slug, "admin")
    called, free = events.notify_next(db, event)
    outbox.commit(db)
    return {"notified": called, "free_seats": free}


# --- messages (texts of the e-mails) -------------------------------------------------------


class TextsIn(BaseModel):
    subject: str = Field(min_length=2, max_length=200)
    heading: str = Field(min_length=2, max_length=200)
    body: str = Field(min_length=2, max_length=5000)
    button_label: str = Field(min_length=2, max_length=60)


def _message_out(db: Session, event: Event, kind: str) -> dict:
    title, description = messages.INFO[kind]
    return {
        "kind": kind,
        "title": title,
        "description": description,
        "fields": [{"key": k, "label": label} for k, label in messages.fields_for(kind)],
        **messages.get_texts(db, event, kind),
    }


@router.get("/{slug}/messages")
def list_messages(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> list[dict]:
    event, _ = _event_for(db, ctx, slug, "producao")
    return [_message_out(db, event, kind) for kind in messages.KINDS]


@router.put("/{slug}/messages/{kind}")
def save_message(slug: str, kind: str, body: TextsIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    event, _ = _event_for(db, ctx, slug, "admin")
    messages.save_texts(db, event, messages.ensure_kind(kind), body.model_dump())
    db.commit()
    return _message_out(db, event, kind)


@router.delete("/{slug}/messages/{kind}")
def reset_message(slug: str, kind: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    event, _ = _event_for(db, ctx, slug, "admin")
    messages.reset_texts(db, event, messages.ensure_kind(kind))
    db.commit()
    return _message_out(db, event, kind)


@router.post("/{slug}/messages/{kind}/preview")
def preview_message(slug: str, kind: str, body: TextsIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> dict:
    """The draft with sample data (images embedded), for the preview in the panel."""
    event, _ = _event_for(db, ctx, slug, "producao")
    email = messages.sample_email(db, event, messages.ensure_kind(kind), body.model_dump(), to="exemplo@exemplo.com", inline=False)
    return {"subject": email.subject, "html": email.html}


def _my_email(db: Session, ctx: AccessContext) -> str:
    email = db.scalar(select(UserAccount.email).where(UserAccount.id == ctx.account_id))
    if not email:
        raise bad_request("no_email", "Sua conta não tem e-mail.")
    return email


@router.post("/{slug}/messages/{kind}/test")
def send_test_message(slug: str, kind: str, body: TextsIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    """The message with sample data, to the e-mail of whoever is in the panel."""
    event, _ = _event_for(db, ctx, slug, "admin")
    to = _my_email(db, ctx)
    email = messages.sample_email(db, event, messages.ensure_kind(kind), body.model_dump(), to=to, inline=True)
    email.subject = f"[TESTE] {email.subject}"
    if not messages.send_email(email):
        raise AppError(409, "not_allowed", "Na homologação, só os e-mails da lista de teste recebem mensagens.")
    return {"sent_to": to}


# --- reminders and numbers ------------------------------------------------------------------


class BroadcastIn(BaseModel):
    kind: str = Field(pattern="^(confirm|tomorrow)$")


def _broadcast_out(b: EventBroadcast) -> dict:
    return {
        "id": b.id,
        "kind": b.kind,
        "status": b.status,
        "requested_by": b.requested_by,
        "total": b.total,
        "sent": b.sent,
        "failed": b.failed,
        "created_at": b.created_at,
        "finished_at": b.finished_at,
    }


@router.get("/{slug}/broadcasts")
def list_broadcasts(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> dict:
    event, _ = _event_for(db, ctx, slug, "producao")
    items = db.scalars(
        select(EventBroadcast).where(EventBroadcast.event_id == event.id).order_by(EventBroadcast.id.desc()).limit(10).execution_options(populate_existing=True)
    )
    return {"recipients": len(messages.recipients(db, event)), "items": [_broadcast_out(b) for b in items]}


@router.post("/{slug}/broadcasts", status_code=202)
def send_broadcast(slug: str, body: BroadcastIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    event, _ = _event_for(db, ctx, slug, "admin")
    person = people.get_person(db, ctx.person_id)
    broadcast = messages.start_broadcast(db, event, body.kind, person.display_name if person else "Equipe")
    audit.record(db, actor_account_id=ctx.account_id, action="event.broadcast", entity="event", entity_id=event.id, ip=client_ip(request))
    outbox.commit(db)
    db.refresh(broadcast)
    return _broadcast_out(broadcast)


@router.get("/{slug}/stats")
def get_stats(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> dict:
    event, _ = _event_for(db, ctx, slug, "numeros")
    return events.stats(db, event)


# --- "Teste geral" --------------------------------------------------------------------------


@router.post("/{slug}/test-registration", status_code=201)
def create_test_registration(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    """A whole registration to rehearse, even with the event in draft. The ticket goes to whoever asked."""
    event, _ = _event_for(db, ctx, slug, "admin")
    person = people.get_person(db, ctx.person_id)
    order = events.create_test_order(db, event, email=_my_email(db, ctx), name=person.display_name if person else "Equipe")
    outbox.commit(db)
    db.refresh(order)
    return {"code": order.code, "token": events.order_token(order), "email": order.buyer_email, "people": 3, "email_sent": order.email_sent_at is not None}


@router.get("/{slug}/test-registrations")
def list_test_registrations(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> list[dict]:
    event, _ = _event_for(db, ctx, slug, "producao")
    return [
        {"code": o.code, "token": events.order_token(o), "email": o.buyer_email, "people": n, "present": present, "created_at": o.created_at}
        for o, n, present in events.test_orders(db, event)
    ]


@router.delete("/{slug}/test-registrations")
def delete_test_registrations(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> dict:
    event, _ = _event_for(db, ctx, slug, "admin")
    removed = events.delete_test_orders(db, event)
    db.commit()
    return {"removed": removed}


# --- event team -----------------------------------------------------------------------------


class TeamIn(BaseModel):
    person_id: str
    level: str = Field(pattern="^(admin|producao|recepcao)$")


class LevelIn(BaseModel):
    level: str = Field(pattern="^(admin|producao|recepcao)$")


def _team_out(db: Session, event: Event) -> list[dict]:
    result = []
    for member in events.team(db, event):
        person = people.get_person(db, member.person_id)
        if person is None:
            continue
        result.append(
            {
                "id": str(person.public_id),
                "name": person.display_name,
                "level": member.level,
                "level_label": events.LEVEL_LABEL[member.level],
                "added_at": member.created_at,
            }
        )
    return result


@router.get("/{slug}/team")
def get_team(slug: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_reader)) -> list[dict]:
    event, _ = _event_for(db, ctx, slug, "admin")
    return _team_out(db, event)


@router.get("/{slug}/team/candidates")
def team_candidates(slug: str, q: str = "", db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> list[dict]:
    """Find someone with an account. Shows only the name, like the reception search."""
    event, _ = _event_for(db, ctx, slug, "admin")
    if len(q.strip()) < 2:
        return []
    current = {m.person_id for m in events.team(db, event)}
    rows, _ = records.search(db, q, limit=10)
    with_account = set(db.scalars(select(UserAccount.person_id).where(UserAccount.person_id.in_([p.id for p, _ in rows] or [-1]))))
    return [{"id": str(p.public_id), "name": p.display_name, "has_account": p.id in with_account, "in_team": p.id in current} for p, _ in rows]


@router.post("/{slug}/team", status_code=201)
def add_team_member(slug: str, body: TeamIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> list[dict]:
    event, _ = _event_for(db, ctx, slug, "admin")
    person = records.by_public_id(db, body.person_id)
    account_id = db.scalar(select(UserAccount.id).where(UserAccount.person_id == person.id))
    events.add_team_member(db, ctx, event, person_id=person.id, account_id=account_id, level=body.level, ip=client_ip(request))
    outbox.commit(db)
    return _team_out(db, event)


@router.put("/{slug}/team/{person_id}")
def change_team_level(slug: str, person_id: str, body: LevelIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> list[dict]:
    event, _ = _event_for(db, ctx, slug, "admin")
    events.change_level(db, events.team_member(db, event, records.by_public_id(db, person_id).id), body.level)
    db.commit()
    return _team_out(db, event)


@router.delete("/{slug}/team/{person_id}")
def remove_team_member(slug: str, person_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(event_writer)) -> list[dict]:
    event, _ = _event_for(db, ctx, slug, "admin")
    events.remove_team_member(db, ctx, events.team_member(db, event, records.by_public_id(db, person_id).id), client_ip(request))
    db.commit()
    return _team_out(db, event)


# --- reception ------------------------------------------------------------------------------


def operator(slug: str, request: Request, x_reception_token: str | None = Header(default=None), db: Session = Depends(get_db)) -> reception.Operator:
    """A volunteer with the reception code (header X-Reception-Token) or the team signed in."""
    event = events.by_slug(db, slug)
    if x_reception_token:
        return reception.operator_from_code_token(db, event, read_reception_token(x_reception_token))
    ctx = get_access(request, db)
    level = events.level_of(db, ctx, event)
    if not events.can(level, "recepcao"):
        raise forbidden("Sem acesso à recepção deste evento.")
    person = people.get_person(db, ctx.person_id)
    return reception.Operator(event, person.display_name if person else "Equipe", ctx.account_id, events.can(level, "producao"))


@reception_router.post("/login")
def reception_login(slug: str, body: ReceptionLoginIn, request: Request, db: Session = Depends(get_db)) -> dict:
    _limit(f"event-reception:{client_ip(request)}:{slug}", RECEPTION_LOGINS_PER_10_MIN, 600)
    event = events.by_slug(db, slug)
    if not event.checkin_code or body.code.strip().upper() != event.checkin_code:
        raise AppError(401, "wrong_code", "Código da recepção incorreto.")
    name = " ".join(body.name.split())
    return {"token": reception_token(event.id, name, event.checkin_code), "event_slug": event.slug, "event_title": event.title, "operator_name": name}


@reception_router.get("/me")
def whoami(op: reception.Operator = Depends(operator)) -> dict:
    return {"name": op.name, "event_slug": op.event.slug, "event_title": op.event.title, "can_undo_any": op.can_undo_any}


@reception_router.get("/summary")
def get_summary(op: reception.Operator = Depends(operator), db: Session = Depends(get_db)) -> dict:
    return _summary_out(reception.summary(db, op.event))


@reception_router.post("/scan")
def scan(body: ScanIn, op: reception.Operator = Depends(operator), db: Session = Depends(get_db)) -> dict:
    result = reception.scan(db, op, body.qr, body.device_id)
    db.commit()
    return _result_out(result)


@reception_router.get("/search")
def search(q: str = Query(min_length=1, max_length=100), op: reception.Operator = Depends(operator), db: Session = Depends(get_db)) -> list[dict]:
    return [_order_brief(v) for v in reception.search(db, op.event, q)]


@reception_router.post("/tickets/{ticket_id}/checkin")
def manual_checkin(ticket_id: str, op: reception.Operator = Depends(operator), db: Session = Depends(get_db)) -> dict:
    result = reception.manual(db, op, ticket_id)
    db.commit()
    return _result_out(result)


@reception_router.post("/tickets/{ticket_id}/undo")
def undo_checkin(ticket_id: str, op: reception.Operator = Depends(operator), db: Session = Depends(get_db)) -> dict:
    view = reception.undo(db, op, ticket_id)
    db.commit()
    return _order_brief(view)


@reception_router.post("/orders/{code}/checkin")
def order_checkin(code: str, op: reception.Operator = Depends(operator), db: Session = Depends(get_db)) -> dict:
    view = reception.check_in_order(db, op, code)
    db.commit()
    return _order_brief(view)
