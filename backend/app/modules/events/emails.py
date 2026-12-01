"""E-mails of events: the ticket (one QR per person) and the waiting list.

The texts are EVENTMER's defaults. Editing them per event arrives in the second delivery of M5.
"""

import io
import re
from datetime import datetime
from html import escape

import segno
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import Attachment, Email, send_email
from app.core.time import local_tz, utcnow
from app.modules.events import service
from app.modules.events.checkin import attendees
from app.modules.events.models import Event, EventOrder, WaitlistEntry
from app.modules.events.tokens import sign_qr, sign_waitlist_token
from app.modules.outbox import service as outbox

WEEKDAYS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
AGE_LABEL = {"adulto": "Adulto", "crianca": "Criança", "idoso": "Idoso"}

DEFAULTS = {
    "confirmation": {
        "subject": "Seu ingresso · {evento} · {codigo}",
        "heading": "Inscrição confirmada",
        "body": "Olá, {nome}!\n\nSua inscrição para o {evento} está confirmada. Na entrada, mostre o QR Code de cada pessoa. Pode ser na tela do celular."
        "\n\nNão vai poder ir? Cancele pelo botão abaixo para liberar a vaga para outra família.",
        "button_label": "Ver meus ingressos",
    },
    "waitlist_joined": {
        "subject": "Lista de espera · {evento}",
        "heading": "Você está na lista de espera",
        "body": "Olá, {nome}!\n\nVocê entrou na lista de espera do {evento} ({posicao}º da fila). Se abrir vaga, enviaremos um e-mail com um link "
        "para você se inscrever. A vaga fica guardada por 24 horas a partir do aviso.",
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

_FIELD = re.compile(r"\{(\w+)\}")


def fill(template: str, values: dict[str, str]) -> str:
    return _FIELD.sub(lambda m: values.get(m.group(1), m.group(0)), template)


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


def _html(heading: str, body: str, rows: list[tuple[str, str]], cards: str, button: tuple[str, str], footer: str) -> str:
    paragraphs = "".join(f'<p style="margin:0 0 16px;font-size:17px;line-height:1.5;color:#1D1D1F">{escape(p)}</p>' for p in body.split("\n\n") if p.strip())
    info = "".join(
        f'<tr><td style="padding:6px 12px 6px 0;font-size:14px;color:#6E6E73;vertical-align:top">{escape(k)}</td>'
        f'<td style="padding:6px 0;font-size:15px;color:#1D1D1F">{escape(v)}</td></tr>'
        for k, v in rows
    )
    return (
        '<!doctype html><html lang="pt-BR"><body style="margin:0;background:#F5F5F7;'
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,sans-serif\">"
        '<div style="max-width:560px;margin:0 auto;padding:32px 16px">'
        '<div style="background:#FFFFFF;border-radius:18px;padding:32px 28px">'
        f'<h1 style="margin:0 0 20px;font-size:24px;letter-spacing:-0.3px;color:#1D1D1F">{escape(heading)}</h1>'
        f"{paragraphs}"
        f'<table style="margin:4px 0 20px;border-collapse:collapse">{info}</table>'
        f"{cards}"
        f'<p style="margin:16px 0 8px"><a href="{escape(button[1])}" style="display:inline-block;background:#C2410C;color:#FFFFFF;'
        f'text-decoration:none;font-weight:600;font-size:17px;padding:12px 22px;border-radius:12px">{escape(button[0])}</a></p>'
        "</div>"
        f'<p style="margin:16px 0 0;font-size:13px;color:#6E6E73;text-align:center">{escape(footer)}</p></div></body></html>'
    )


def ticket_email(db: Session, order: EventOrder) -> Email:
    event = db.get(Event, order.event_id)
    assert event is not None
    texts = DEFAULTS["confirmation"]
    views = [v for v in attendees(db, service.tickets_of(db, order)) if v.ticket.status == "valid"]
    values = {
        **event_values(db, event),
        "nome": order.buyer_name.split()[0],
        "nome_completo": order.buyer_name,
        "codigo": order.code,
        "pessoas": str(len(views)),
    }
    link = f"{get_settings().public_url}/ingresso/{service.order_token(order)}"
    attachments = []
    cards = ""
    lines = []
    for n, view in enumerate(views, start=1):
        cid = f"qr{n}@mer"
        attachments.append(Attachment(f"ingresso-{n}.png", qr_png(sign_qr(str(view.ticket.public_id))), "image/png", cid=cid))
        detail = AGE_LABEL.get(view.ticket.age_group, "") + (" · atendimento prioritário" if view.priority else "")
        cards += (
            '<div style="border:1px solid #E5E5EA;border-radius:14px;padding:16px;margin:0 0 12px;text-align:center">'
            f'<p style="margin:0;font-size:17px;font-weight:600;color:#1D1D1F">{escape(view.ticket.attendee_name)}</p>'
            f'<p style="margin:2px 0 8px;font-size:13px;color:#6E6E73">{escape(detail)}</p>'
            f'<img src="cid:{cid}" width="200" height="200" alt="QR Code de {escape(view.ticket.attendee_name)}" style="display:block;margin:0 auto"></div>'
        )
        lines.append(f"- {view.ticket.attendee_name} ({detail})")
    body = fill(texts["body"], values)
    rows = _info_rows(db, event, order.code)
    footer = f"Você recebe este e-mail porque fez uma inscrição no {event.title}. Realização: Ministério Estabelecendo o Reino."
    text = "\n".join(
        [
            fill(texts["heading"], values),
            "",
            body,
            "",
            *(f"{k}: {v}" for k, v in rows),
            "",
            "Ingressos:",
            *lines,
            "",
            f"{fill(texts['button_label'], values)}: {link}",
            "",
            footer,
        ]
    )
    html = _html(fill(texts["heading"], values), body, rows, cards, (fill(texts["button_label"], values), link), footer)
    return Email(to=order.buyer_email, subject=fill(texts["subject"], values), text=text, html=html, attachments=attachments)


def waitlist_email(db: Session, entry: WaitlistEntry, kind: str, position: int | None = None) -> Email:
    event = db.get(Event, entry.event_id)
    assert event is not None
    texts = DEFAULTS["waitlist_joined" if kind == "joined" else "waitlist_invite"]
    base = f"{get_settings().public_url}/e/{event.slug}"
    link = base
    deadline = ""
    if kind == "invite" and entry.hold_until:
        local = entry.hold_until.astimezone(local_tz())
        deadline = f"{local:%d/%m} às {local:%H:%M}"
        link = f"{base}?lista={sign_waitlist_token(str(entry.public_id))}"
    values = {
        **event_values(db, event),
        "nome": entry.name.split()[0],
        "nome_completo": entry.name,
        "pessoas": str(entry.quantity),
        "posicao": str(position or ""),
        "prazo": deadline,
    }
    body = fill(texts["body"], values)
    rows = _info_rows(db, event)
    footer = f"Você recebe este e-mail porque entrou na lista de espera do {event.title}."
    text = "\n".join(
        [fill(texts["heading"], values), "", body, "", *(f"{k}: {v}" for k, v in rows), "", f"{fill(texts['button_label'], values)}: {link}", "", footer]
    )
    html = _html(fill(texts["heading"], values), body, rows, "", (fill(texts["button_label"], values), link), footer)
    return Email(to=entry.email, subject=fill(texts["subject"], values), text=text, html=html)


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
