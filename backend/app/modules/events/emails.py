"""E-mails of events: editable texts, the ticket (one QR per person), reminders and the waiting list.

Ported from EVENTMER (messages and broadcasts). Each event may customise subject, heading, body and
button of each e-mail; without a custom text the default applies. Fields in braces are filled in.
"""

import base64
import io
import re
from datetime import datetime, timedelta
from html import escape

import segno
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import Attachment, Email, EmailCapReached, send_email
from app.core.errors import conflict, not_found
from app.core.time import local_tz, utcnow
from app.modules.events import service
from app.modules.events.checkin import attendees
from app.modules.events.models import Event, EventBroadcast, EventMessageTemplate, EventOrder, EventTeamMember, Ticket, WaitlistEntry
from app.modules.events.tokens import sign_qr, sign_waitlist_token
from app.modules.identity.models import UserAccount
from app.modules.outbox import service as outbox
from app.modules.people import service as people

WEEKDAYS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
AGE_LABEL = {"adulto": "Adulto", "crianca": "Criança", "idoso": "Idoso"}
KINDS = ("confirmation", "reminder_confirm", "reminder_tomorrow", "waitlist_joined", "waitlist_invite")
REMINDER_EMAIL = "event_reminder_email"
BROADCAST_KIND = {"confirm": "reminder_confirm", "tomorrow": "reminder_tomorrow"}

INFO = {
    "confirmation": ("Ingresso confirmado", "Enviado na hora da inscrição, com os QR Codes."),
    "reminder_confirm": ("Lembrete: faltam poucos dias", "Botão “Faltam poucos dias” em Números e lembretes."),
    "reminder_tomorrow": ("Lembrete: é amanhã", "Botão “É amanhã!” em Números e lembretes."),
    "waitlist_joined": ("Lista de espera: confirmação", "Quando a pessoa entra na fila."),
    "waitlist_invite": ("Lista de espera: abriu vaga", "Quando a vaga é guardada para a pessoa."),
}

DEFAULTS = {
    "confirmation": {
        "subject": "Seu ingresso · {evento} · {codigo}",
        "heading": "Inscrição confirmada",
        "body": "Olá, {nome}!\n\nSua inscrição para o {evento} está confirmada. Na entrada, mostre o QR Code de cada pessoa. Pode ser na tela do celular."
        "\n\nNão vai poder ir? Cancele pelo botão abaixo para liberar a vaga para outra família.",
        "button_label": "Ver meus ingressos",
    },
    "reminder_confirm": {
        "subject": "Faltam poucos dias · {evento}",
        "heading": "Faltam poucos dias",
        "body": "Olá, {nome}!\n\nO {evento} será {data}, às {hora}. Seus ingressos estão abaixo."
        "\n\nSe não puder ir, cancele pelo botão para liberar a vaga: há famílias esperando.",
        "button_label": "Ver ou cancelar ingressos",
    },
    "reminder_tomorrow": {
        "subject": "É amanhã! · {evento}",
        "heading": "É amanhã!",
        "body": "Olá, {nome}!\n\nO {evento} é amanhã, {data}. As portas abrem às {portas} e começamos às {hora}. Chegue cedo: os lugares são limitados."
        "\n\nTenha os QR Codes abaixo em mãos (pode ser na tela do celular).",
        "button_label": "Ver meus ingressos",
    },
    "waitlist_joined": {
        "subject": "Lista de espera · {evento}",
        "heading": "Você está na lista de espera",
        "body": "Olá, {nome}!\n\nVocê entrou na lista de espera do {evento}. Se abrir vaga, enviaremos um e-mail com um link para você se inscrever. "
        "A vaga fica guardada por 24 horas a partir do aviso.",
        "button_label": "Ver página do evento",
    },
    "waitlist_invite": {
        "subject": "Abriu vaga! · {evento} · inscreva-se até {prazo}",
        "heading": "Abriu vaga para você",
        "body": "Olá, {nome}!\n\nGuardamos {pessoas} lugar(es) para você no {evento} até {prazo}. Faça a inscrição pelo botão abaixo."
        "\n\nDepois desse prazo, a vaga passa para a próxima pessoa da lista.",
        "button_label": "Fazer minha inscrição",
    },
}

COMMON_FIELDS = [
    ("nome", "Primeiro nome"),
    ("nome_completo", "Nome completo"),
    ("evento", "Nome do evento"),
    ("tema", "Tema do evento"),
    ("data", "Data por extenso"),
    ("hora", "Horário de início"),
    ("portas", "Abertura das portas"),
    ("local", "Local"),
    ("igreja", "Nome da igreja"),
]
EXTRA_FIELDS = {
    "confirmation": [("codigo", "Código da inscrição"), ("pessoas", "Nº de pessoas")],
    "reminder_confirm": [("codigo", "Código da inscrição"), ("pessoas", "Nº de pessoas")],
    "reminder_tomorrow": [("codigo", "Código da inscrição"), ("pessoas", "Nº de pessoas")],
    "waitlist_joined": [("posicao", "Posição na fila"), ("pessoas", "Nº de pessoas")],
    "waitlist_invite": [("prazo", "Prazo da vaga guardada"), ("pessoas", "Nº de pessoas")],
}

_FIELD = re.compile(r"\{(\w+)\}")


def fields_for(kind: str) -> list[tuple[str, str]]:
    return COMMON_FIELDS + EXTRA_FIELDS[kind]


def fill(template: str, values: dict[str, str]) -> str:
    return _FIELD.sub(lambda m: values.get(m.group(1), m.group(0)), template)


def ensure_kind(kind: str) -> str:
    if kind not in KINDS:
        raise not_found("Tipo de mensagem desconhecido.")
    return kind


# --- texts ----------------------------------------------------------------------------------


def _custom(db: Session, event: Event, kind: str) -> EventMessageTemplate | None:
    return db.scalar(select(EventMessageTemplate).where(EventMessageTemplate.event_id == event.id, EventMessageTemplate.kind == kind))


def get_texts(db: Session, event: Event, kind: str) -> dict:
    custom = _custom(db, event, kind)
    if custom is None:
        return {**DEFAULTS[kind], "custom": False}
    return {"subject": custom.subject, "heading": custom.heading, "body": custom.body, "button_label": custom.button_label, "custom": True}


def save_texts(db: Session, event: Event, kind: str, data: dict) -> None:
    custom = _custom(db, event, kind)
    if custom is None:
        custom = EventMessageTemplate(event_id=event.id, kind=kind)
        db.add(custom)
    for key in ("subject", "heading", "body", "button_label"):
        setattr(custom, key, data[key].strip())
    db.flush()


def reset_texts(db: Session, event: Event, kind: str) -> None:
    custom = _custom(db, event, kind)
    if custom is not None:
        db.delete(custom)
        db.flush()


# --- values ---------------------------------------------------------------------------------


def hour(value: datetime) -> str:
    local = value.astimezone(local_tz())
    return f"{local:%H}h{local:%M}" if local.minute else f"{local:%H}h"


def when(value: datetime) -> str:
    local = value.astimezone(local_tz())
    return f"{WEEKDAYS[local.weekday()]}, {local.day} de {MONTHS[local.month - 1]} às {hour(value)}"


def event_values(db: Session, event: Event) -> dict[str, str]:
    session = service.main_session(db, event)
    return {
        "evento": event.title,
        "tema": event.subtitle or "",
        "data": when(session.starts_at).split(" às ")[0],
        "hora": hour(session.starts_at),
        "portas": hour(session.doors_open_at) if session.doors_open_at else "",
        "local": ", ".join(filter(None, [event.venue_name, event.venue_address])),
        "igreja": "Ministério Estabelecendo o Reino",
    }


def _info_rows(db: Session, event: Event, code: str | None = None) -> list[tuple[str, str]]:
    session = service.main_session(db, event)
    moment = when(session.starts_at)
    moment = moment[0].upper() + moment[1:]
    if session.doors_open_at:
        moment += f" (portas às {hour(session.doors_open_at)})"
    rows = [("Quando", moment)]
    place = ", ".join(filter(None, [event.venue_name, event.venue_address]))
    if place:
        rows.append(("Onde", place))
    if code:
        rows.append(("Inscrição", code))
    return rows


def qr_png(content: str) -> bytes:
    buffer = io.BytesIO()
    segno.make(content, error="m").save(buffer, kind="png", scale=8, border=2)
    return buffer.getvalue()


# --- layout ---------------------------------------------------------------------------------


def _html(heading: str, body: str, rows: list[tuple[str, str]], highlight: tuple[str, str] | None, cards: str, button: tuple[str, str], footer: str) -> str:
    paragraphs = "".join(f'<p style="margin:0 0 16px;font-size:17px;line-height:1.5;color:#1D1D1F">{escape(p)}</p>' for p in body.split("\n\n") if p.strip())
    info = "".join(
        f'<tr><td style="padding:6px 12px 6px 0;font-size:14px;color:#6E6E73;vertical-align:top">{escape(k)}</td>'
        f'<td style="padding:6px 0;font-size:15px;color:#1D1D1F">{escape(v)}</td></tr>'
        for k, v in rows
    )
    mark = ""
    if highlight:
        mark = (
            f'<div style="background:#F5F5F7;border-radius:12px;padding:12px 16px;margin:0 0 16px">'
            f'<p style="margin:0;font-size:13px;color:#6E6E73">{escape(highlight[0])}</p>'
            f'<p style="margin:2px 0 0;font-size:17px;font-weight:600;color:#1D1D1F">{escape(highlight[1])}</p></div>'
        )
    return (
        '<!doctype html><html lang="pt-BR"><body style="margin:0;background:#F5F5F7;'
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,sans-serif\">"
        '<div style="max-width:560px;margin:0 auto;padding:32px 16px">'
        '<div style="background:#FFFFFF;border-radius:18px;padding:32px 28px">'
        f'<h1 style="margin:0 0 20px;font-size:24px;letter-spacing:-0.3px;color:#1D1D1F">{escape(heading)}</h1>'
        f"{paragraphs}"
        f'<table style="margin:4px 0 20px;border-collapse:collapse">{info}</table>'
        f"{mark}{cards}"
        f'<p style="margin:16px 0 8px"><a href="{escape(button[1])}" style="display:inline-block;background:#C2410C;color:#FFFFFF;'
        f'text-decoration:none;font-weight:600;font-size:17px;padding:12px 22px;border-radius:12px">{escape(button[0])}</a></p>'
        "</div>"
        f'<p style="margin:16px 0 0;font-size:13px;color:#6E6E73;text-align:center">{escape(footer)}</p></div></body></html>'
    )


def _ticket_message(
    db: Session,
    event: Event,
    texts: dict,
    *,
    to: str,
    buyer_name: str,
    code: str,
    tickets: list[tuple[str, str, bool, str]],  # name, age group, priority, QR content
    link: str,
    inline: bool,
) -> Email:
    values = {**event_values(db, event), "nome": buyer_name.split()[0], "nome_completo": buyer_name, "codigo": code, "pessoas": str(len(tickets))}
    attachments = []
    cards = ""
    lines = []
    for n, (name, age_group, priority, qr) in enumerate(tickets, start=1):
        png = qr_png(qr)
        cid = f"qr{n}@mer"
        if inline:
            attachments.append(Attachment(f"ingresso-{n}.png", png, "image/png", cid=cid))
            src = f"cid:{cid}"
        else:
            src = f"data:image/png;base64,{base64.b64encode(png).decode()}"
        detail = f"{AGE_LABEL.get(age_group, '')} · Ingresso {n} de {len(tickets)}" + (" · atendimento prioritário" if priority else "")
        cards += (
            '<div style="border:1px solid #E5E5EA;border-radius:14px;padding:16px;margin:0 0 12px;text-align:center">'
            f'<p style="margin:0;font-size:17px;font-weight:600;color:#1D1D1F">{escape(name)}</p>'
            f'<p style="margin:2px 0 8px;font-size:13px;color:#6E6E73">{escape(detail)}</p>'
            f'<img src="{src}" width="200" height="200" alt="QR Code de {escape(name)}" style="display:block;margin:0 auto"></div>'
        )
        lines.append(f"- {name} ({detail})")
    heading, body, button = fill(texts["heading"], values), fill(texts["body"], values), fill(texts["button_label"], values)
    rows = _info_rows(db, event, code)
    footer = f"Você recebe este e-mail porque fez uma inscrição no {event.title}. Realização: Ministério Estabelecendo o Reino."
    text = "\n".join([heading, "", body, "", *(f"{k}: {v}" for k, v in rows), "", "Ingressos:", *lines, "", f"{button}: {link}", "", footer])
    html = _html(heading, body, rows, ("Responsável pela inscrição", buyer_name), cards, (button, link), footer)
    return Email(to=to, subject=fill(texts["subject"], values), text=text, html=html, attachments=attachments)


def _waitlist_message(
    db: Session, event: Event, texts: dict, kind: str, *, to: str, name: str, quantity: int, position: int | None, deadline: str, link: str
) -> Email:
    values = {
        **event_values(db, event),
        "nome": name.split()[0],
        "nome_completo": name,
        "pessoas": str(quantity),
        "posicao": str(position or ""),
        "prazo": deadline,
    }
    if kind == "waitlist_invite":
        highlight = ("Vaga guardada até", deadline)
    else:
        highlight = ("Sua posição na fila", f"{position}º lugar · {quantity} {'pessoa' if quantity == 1 else 'pessoas'}")
    heading, body, button = fill(texts["heading"], values), fill(texts["body"], values), fill(texts["button_label"], values)
    rows = _info_rows(db, event)
    footer = f"Você recebe este e-mail porque entrou na lista de espera do {event.title}."
    text = "\n".join([heading, "", body, "", *(f"{k}: {v}" for k, v in rows), "", f"{highlight[0]}: {highlight[1]}", "", f"{button}: {link}", "", footer])
    html = _html(heading, body, rows, highlight, "", (button, link), footer)
    return Email(to=to, subject=fill(texts["subject"], values), text=text, html=html)


# --- real messages --------------------------------------------------------------------------


def ticket_email(db: Session, order: EventOrder, kind: str = "confirmation") -> Email:
    event = db.get(Event, order.event_id)
    assert event is not None
    views = [v for v in attendees(db, service.tickets_of(db, order)) if v.ticket.status == "valid"]
    return _ticket_message(
        db,
        event,
        get_texts(db, event, kind),
        to=order.buyer_email,
        buyer_name=order.buyer_name,
        code=order.code,
        tickets=[(v.ticket.attendee_name, v.ticket.age_group, v.priority, sign_qr(str(v.ticket.public_id))) for v in views],
        link=f"{get_settings().public_url}/ingresso/{service.order_token(order)}",
        inline=True,
    )


def waitlist_email(db: Session, entry: WaitlistEntry, kind: str, position: int | None = None) -> Email:
    event = db.get(Event, entry.event_id)
    assert event is not None
    message_kind = "waitlist_joined" if kind == "joined" else "waitlist_invite"
    base = f"{get_settings().public_url}/e/{event.slug}"
    link, deadline = base, ""
    if message_kind == "waitlist_invite" and entry.hold_until:
        local = entry.hold_until.astimezone(local_tz())
        deadline = f"{local:%d/%m} às {local:%H:%M}"
        link = f"{base}?lista={sign_waitlist_token(str(entry.public_id))}"
    return _waitlist_message(
        db,
        event,
        get_texts(db, event, message_kind),
        message_kind,
        to=entry.email,
        name=entry.name,
        quantity=entry.quantity,
        position=position,
        deadline=deadline,
        link=link,
    )


# --- sample messages (preview and test) -----------------------------------------------------


def sample_email(db: Session, event: Event, kind: str, texts: dict, to: str, inline: bool) -> Email:
    """The message with sample data: images as data: for the preview, inline for a test send."""
    if kind in ("waitlist_joined", "waitlist_invite"):
        deadline = (utcnow() + timedelta(hours=24)).astimezone(local_tz())
        return _waitlist_message(
            db,
            event,
            texts,
            kind,
            to=to,
            name="Maria Souza",
            quantity=2,
            position=3,
            deadline=f"{deadline:%d/%m} às {deadline:%H:%M}",
            link=f"{get_settings().public_url}/e/{event.slug}",
        )
    return _ticket_message(
        db,
        event,
        texts,
        to=to,
        buyer_name="Maria Souza",
        code="CAN-EXEMP",
        tickets=[("Maria Souza", "adulto", False, "EVM1.exemplo-a.0000000000000000"), ("Rosa Souza", "idoso", True, "EVM1.exemplo-b.0000000000000000")],
        link=f"{get_settings().public_url}/e/{event.slug}",
        inline=inline,
    )


# --- reminders ------------------------------------------------------------------------------


def recipients(db: Session, event: Event) -> list[int]:
    """Confirmed registrations with at least one valid ticket (test ones never get reminders)."""
    return list(
        db.scalars(
            select(EventOrder.id)
            .join(Ticket, Ticket.order_id == EventOrder.id)
            .where(EventOrder.event_id == event.id, EventOrder.status == "confirmed", EventOrder.is_test.is_(False), Ticket.status == "valid")
            .group_by(EventOrder.id)
            .order_by(EventOrder.id)
        )
    )


def start_broadcast(db: Session, event: Event, kind: str, requested_by: str) -> EventBroadcast:
    """One outbox message per registration: a failure is counted and never stops the others."""
    if kind not in BROADCAST_KIND:
        raise not_found("Tipo de lembrete desconhecido.")
    running = db.scalar(select(EventBroadcast).where(EventBroadcast.event_id == event.id, EventBroadcast.status == "running"))
    if running is not None:
        raise conflict("broadcast_running", "Já existe um envio em andamento. Aguarde terminar.")
    order_ids = recipients(db, event)
    broadcast = EventBroadcast(event_id=event.id, kind=kind, requested_by=requested_by, total=len(order_ids), sent=0, failed=0, status="running")
    db.add(broadcast)
    db.flush()
    for order_id in order_ids:
        outbox.enqueue(db, REMINDER_EMAIL, {"broadcast_id": broadcast.id, "order_id": order_id})
    if not order_ids:
        broadcast.status = "done"
        broadcast.finished_at = utcnow()
    return broadcast


def _count(db: Session, broadcast: EventBroadcast, ok: bool) -> None:
    if ok:
        broadcast.sent += 1
    else:
        broadcast.failed += 1
    if broadcast.sent + broadcast.failed >= broadcast.total:
        broadcast.status = "done"
        broadcast.finished_at = utcnow()


# --- outbox handlers ------------------------------------------------------------------------


@outbox.handler(service.TICKET_EMAIL)
def _send_ticket(db: Session, payload: dict) -> None:
    order = db.get(EventOrder, payload["order_id"])
    if order is None or order.status != "confirmed":
        return
    send_email(ticket_email(db, order))
    order.email_sent_at = utcnow()


@outbox.handler(service.WAITLIST_EMAIL)
def _send_waitlist(db: Session, payload: dict) -> None:
    entry = db.get(WaitlistEntry, payload["entry_id"])
    if entry is None:
        return
    if payload["kind"] == "invite" and entry.status != "notified":
        return
    send_email(waitlist_email(db, entry, payload["kind"], payload.get("position")))


@outbox.handler(REMINDER_EMAIL)
def _send_reminder(db: Session, payload: dict) -> None:
    broadcast = db.get(EventBroadcast, payload["broadcast_id"])
    order = db.get(EventOrder, payload["order_id"])
    if broadcast is None:
        return
    if order is None or order.status != "confirmed":
        _count(db, broadcast, False)
        return
    try:
        message = ticket_email(db, order, BROADCAST_KIND[broadcast.kind])
        message.bulk = True
        send_email(message)
    except EmailCapReached:
        raise  # not a failure: the outbox tries again after the daily window
    except Exception:  # noqa: BLE001 - one bad address never stops the others, as in EVENTMER
        _count(db, broadcast, False)
        return
    _count(db, broadcast, True)


@outbox.handler(service.TEAM_EMAIL)
def _send_team(db: Session, payload: dict) -> None:
    member = db.get(EventTeamMember, payload["member_id"])
    if member is None:
        return
    event = db.get(Event, member.event_id)
    person = people.get_person(db, member.person_id)
    to = db.scalar(select(UserAccount.email).where(UserAccount.person_id == member.person_id))
    if event is None or person is None or not to:
        return
    base = get_settings().public_url
    link = f"{base}/recepcao/evento/{event.slug}" if member.level == "recepcao" else f"{base}/painel/eventos/{event.slug}"
    label = service.LEVEL_LABEL[member.level]
    body = f"Olá, {person.display_name.split()[0]}!\n\nVocê entrou na equipe do {event.title}, em {label.lower()}. Entre com o seu e-mail de sempre, sem senha."
    html = _html(
        "Você está na equipe do evento",
        body,
        _info_rows(db, event),
        ("Seu nível", label),
        "",
        ("Abrir o evento", link),
        "Você recebe este e-mail porque foi adicionado à equipe de um evento da igreja.",
    )
    text = f"Você está na equipe do evento\n\n{body}\n\nSeu nível: {label}\n\nAbrir o evento: {link}"
    send_email(Email(to=to, subject=f"Equipe do {event.title}: seu acesso", text=text, html=html))
