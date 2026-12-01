"""Notification center, Web Push, segmented announcements and e-mail bounces (M6: F1-32 to F1-34).

- Other modules call ``notify`` with people and a topic: an item goes to each person's center, and a
  push goes to their devices unless they turned that topic off.
- Announcements reach a segment (cells, ministries, situation, age). A leader reaches only their own
  scope. The center always gets it; push and e-mail only reach who consented to "Avisos e comunicados".
"""

import email as email_lib
import imaplib
import json
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core import email as core_email
from app.core.config import get_settings
from app.core.email import Email, render, send_email
from app.core.errors import bad_request, not_found
from app.core.time import local_tz, utcnow
from app.modules.access.service import AccessContext
from app.modules.cells import service as cells
from app.modules.identity.models import UserAccount
from app.modules.ministries import service as ministries
from app.modules.notifications.models import Announcement, EmailBounce, Notification, NotificationPreference, PushSubscription
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import Person, PersonStatus
from app.modules.privacy import service as privacy

log = logging.getLogger(__name__)

TOPICS = {
    "avisos": "Avisos da igreja e dos grupos",
    "escalas": "Escalas: novas, lembretes e trocas",
    "eventos": "Eventos: ingressos e lembretes",
    "contribuicoes": "Comprovantes de contribuição",
    "cuidado": "Tarefas de cuidado (liderança)",
}
PUSH = "notification_push"
ANNOUNCEMENT_EMAIL = "announcement_email"
CENTER_LIMIT = 100


# --- center and push ------------------------------------------------------------------------


def push_enabled() -> bool:
    settings = get_settings()
    return bool(settings.vapid_public_key and settings.vapid_private_key.get_secret_value())


def _muted(db: Session, person_ids: set[int], topic: str) -> set[int]:
    return set(
        db.scalars(
            select(NotificationPreference.person_id).where(
                NotificationPreference.person_id.in_(person_ids or {-1}), NotificationPreference.topic == topic, NotificationPreference.push.is_(False)
            )
        )
    )


def notify(
    db: Session, person_ids: set[int], topic: str, title: str, body: str, url: str | None = None, *, push: bool = True, announcement_id: int | None = None
) -> int:
    """An item in each person's center, and a push to their devices (unless they muted the topic)."""
    if topic not in TOPICS:
        raise ValueError(f"tema desconhecido: {topic}")
    now = utcnow()
    muted = _muted(db, person_ids, topic) if push else person_ids
    created = 0
    for person_id in person_ids:
        item = Notification(person_id=person_id, topic=topic, title=title[:150], body=body[:600], url=url, created_at=now, announcement_id=announcement_id)
        db.add(item)
        db.flush()
        created += 1
        if push and person_id not in muted and push_enabled():
            outbox.enqueue(db, PUSH, {"notification_id": item.id})
    return created


def center(db: Session, person_id: int) -> list[Notification]:
    return list(db.scalars(select(Notification).where(Notification.person_id == person_id).order_by(Notification.created_at.desc()).limit(CENTER_LIMIT)))


def unread_count(db: Session, person_id: int) -> int:
    return int(db.scalar(select(func.count()).where(Notification.person_id == person_id, Notification.read_at.is_(None))) or 0)


def mark_read(db: Session, person_id: int, public_id: str | None = None) -> None:
    stmt = update(Notification).where(Notification.person_id == person_id, Notification.read_at.is_(None))
    if public_id is not None:
        uid = records._uuid(public_id)
        if uid is None:
            raise not_found("Notificação não encontrada.")
        stmt = stmt.where(Notification.public_id == uid)
    db.execute(stmt.values(read_at=utcnow()))


def preferences(db: Session, person_id: int) -> dict[str, bool]:
    off = set(db.scalars(select(NotificationPreference.topic).where(NotificationPreference.person_id == person_id, NotificationPreference.push.is_(False))))
    return {topic: topic not in off for topic in TOPICS}


def set_preferences(db: Session, person_id: int, values: dict[str, bool]) -> None:
    for topic, on in values.items():
        if topic not in TOPICS:
            raise bad_request("invalid_topic", "Tema desconhecido.")
        row = db.scalar(select(NotificationPreference).where(NotificationPreference.person_id == person_id, NotificationPreference.topic == topic))
        if row is None:
            row = NotificationPreference(person_id=person_id, topic=topic)
            db.add(row)
        row.push = on
    db.flush()


def subscribe(db: Session, person_id: int, *, endpoint: str, p256dh: str, auth: str, user_agent: str | None) -> None:
    if not endpoint.startswith("https://"):
        raise bad_request("invalid_endpoint", "Inscrição inválida.")
    row = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == endpoint))
    if row is None:
        row = PushSubscription(endpoint=endpoint, person_id=person_id, p256dh=p256dh, auth=auth)
        db.add(row)
    # The same browser signed in as someone else now: the device follows who is signed in.
    row.person_id = person_id
    row.p256dh = p256dh
    row.auth = auth
    row.user_agent = (user_agent or "")[:300] or None
    db.flush()


def unsubscribe(db: Session, person_id: int, endpoint: str) -> None:
    db.execute(delete(PushSubscription).where(PushSubscription.person_id == person_id, PushSubscription.endpoint == endpoint))


def devices(db: Session, person_id: int) -> int:
    return int(db.scalar(select(func.count()).where(PushSubscription.person_id == person_id)) or 0)


class PushGone(Exception):
    """The browser dropped the subscription (404/410): forget it."""


def _send_push(subscription: PushSubscription, payload: dict) -> None:
    from pywebpush import WebPushException, webpush

    settings = get_settings()
    try:
        webpush(
            subscription_info={"endpoint": subscription.endpoint, "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth}},
            data=json.dumps(payload),
            vapid_private_key=settings.vapid_private_key.get_secret_value(),
            vapid_claims={"sub": settings.vapid_subject},
            ttl=24 * 3600,
        )
    except WebPushException as exc:
        status = getattr(exc.response, "status_code", None)
        if status in (404, 410):
            raise PushGone from exc
        raise


# Tests replace this to see what would be sent.
push_sender = _send_push


@outbox.handler(PUSH)
def _push(db: Session, payload: dict) -> None:
    item = db.get(Notification, payload["notification_id"])
    if item is None or not push_enabled():
        return
    message = {"title": item.title, "body": item.body, "url": item.url or "/app/avisos", "tag": f"n{item.id}"}
    for subscription in db.scalars(select(PushSubscription).where(PushSubscription.person_id == item.person_id)):
        try:
            push_sender(subscription, message)
            subscription.last_success_at = utcnow()
        except PushGone:
            db.delete(subscription)


# --- announcements --------------------------------------------------------------------------


@dataclass
class Reach:
    everyone: bool  # whole church (secretariat and pastors)
    cells: set[int]
    ministries: set[int]


def reach_of(db: Session, ctx: AccessContext) -> Reach:
    """Where the author may send: the matrix row "Comunicação segmentada"."""
    full = any(
        g.permission == "communication.write" and not g.notes and (g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church"))
        for g in ctx.grants
    )
    if full:
        return Reach(True, set(), set())
    cell_scope = cells.cell_ids_in_scope(db, ctx, "communication.write") or set()
    ministry_scope = ministries.ministry_ids_in_scope(db, ctx, "communication.write", include_own=False) or set()
    return Reach(False, set(cell_scope), set(ministry_scope))


def _age(birth: date | None, today: date) -> int | None:
    if birth is None:
        return None
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


def audience_ids(db: Session, audience: dict) -> set[int]:
    """People of the segment. Cells and ministries add up; situation and age narrow."""
    if audience.get("everyone"):
        ids = set(db.scalars(select(Person.id).where(Person.anonymized_at.is_(None), Person.merged_into_id.is_(None))))
    else:
        ids = set()
        for cell in cells.list_cells(db, set(audience.get("cells") or []) or {-1}, include_paused=False):
            ids |= {m.person.id for m in cells.members(db, cell)}
        for ministry in ministries.list_ministries(db, set(audience.get("ministries") or []) or {-1}):
            ids |= {m.person.id for m in ministries.members(db, ministry)}
    if not ids:
        return set()
    rows = db.execute(
        select(Person.id, Person.birth_date, PersonStatus.key)
        .join(PersonStatus, PersonStatus.id == Person.status_id)
        .where(Person.id.in_(ids), Person.anonymized_at.is_(None))
    ).all()
    statuses = set(audience.get("statuses") or [])
    age_min, age_max = audience.get("age_min"), audience.get("age_max")
    today = utcnow().astimezone(local_tz()).date()
    result = set()
    for person_id, birth, status in rows:
        if status == "falecido" or (statuses and status not in statuses):
            continue  # nobody sends a notice to a deceased person's registration
        if age_min is not None or age_max is not None:
            age = _age(birth, today)
            if age is None or (age_min is not None and age < age_min) or (age_max is not None and age > age_max):
                continue
        result.add(person_id)
    return result


def check_audience(reach: Reach, audience: dict) -> dict:
    chosen_cells, chosen_ministries = set(audience.get("cells") or []), set(audience.get("ministries") or [])
    if audience.get("everyone") and not reach.everyone:
        raise bad_request("out_of_scope", "Avisos para a igreja toda ficam com a secretaria e os pastores.")
    if not reach.everyone and (not chosen_cells <= reach.cells or not chosen_ministries <= reach.ministries):
        raise bad_request("out_of_scope", "Você só alcança os grupos que lidera.")
    if not audience.get("everyone") and not chosen_cells and not chosen_ministries:
        raise bad_request("empty_audience", "Escolha ao menos um grupo ou a igreja toda.")
    for key in ("age_min", "age_max"):
        if audience.get(key) is not None and not 0 <= int(audience[key]) <= 120:
            raise bad_request("invalid_age", "Idade inválida.")
    return {
        "everyone": bool(audience.get("everyone")),
        "cells": sorted(chosen_cells),
        "ministries": sorted(chosen_ministries),
        "statuses": sorted(set(audience.get("statuses") or [])),
        "age_min": audience.get("age_min"),
        "age_max": audience.get("age_max"),
    }


def create_announcement(
    db: Session, ctx: AccessContext, *, title: str, body: str, url: str | None, audience: dict, send_email: bool, send_at: datetime | None
) -> Announcement:
    title, body = " ".join(title.split()), body.strip()
    if len(title) < 3 or len(body) < 3:
        raise bad_request("invalid_text", "Escreva o título e o texto do aviso.")
    if url and not (url.startswith("/") or url.startswith("https://")):
        raise bad_request("invalid_url", "O link precisa começar com https:// ou ser uma página do app.")
    if send_at is not None and send_at < utcnow():
        raise bad_request("past_date", "Escolha um horário no futuro, ou envie agora.")
    announcement = Announcement(
        title=title[:150],
        body=body[:4000],
        url=url or None,
        audience=check_audience(reach_of(db, ctx), audience),
        send_email=send_email,
        send_at=send_at,
        status="agendado",
        author_account_id=ctx.account_id,
        author_person_id=ctx.person_id,
    )
    db.add(announcement)
    db.flush()
    if send_at is None:
        deliver(db, announcement)
    return announcement


def deliver(db: Session, announcement: Announcement) -> int:
    """Center for everyone in the segment; push and e-mail for who consented to "Avisos e comunicados"."""
    if announcement.status != "agendado":
        return 0
    ids = audience_ids(db, announcement.audience)
    consented = {pid for pid in ids if "comunicacao" in privacy.active_consents(db, pid)}
    text = announcement.body if len(announcement.body) <= 600 else announcement.body[:597] + "…"
    url = announcement.url or f"/app/avisos/{announcement.public_id}"
    notify(db, consented, "avisos", announcement.title, text, url, announcement_id=announcement.id)
    notify(db, ids - consented, "avisos", announcement.title, text, url, push=False, announcement_id=announcement.id)
    if announcement.send_email:
        for person_id in consented:
            outbox.enqueue(db, ANNOUNCEMENT_EMAIL, {"announcement_id": announcement.id, "person_id": person_id})
    announcement.status = "enviado"
    announcement.sent_at = utcnow()
    announcement.recipients = len(ids)
    db.flush()
    return len(ids)


def send_due(db: Session, now: datetime | None = None) -> int:
    """Worker: scheduled announcements whose time came."""
    due = list(db.scalars(select(Announcement).where(Announcement.status == "agendado", Announcement.send_at <= (now or utcnow()))))
    for announcement in due:
        deliver(db, announcement)
    return len(due)


def announcements_by(db: Session, ctx: AccessContext) -> list[Announcement]:
    reach = reach_of(db, ctx)
    stmt = select(Announcement).order_by(Announcement.created_at.desc()).limit(100)
    if not reach.everyone:
        stmt = stmt.where(Announcement.author_account_id == ctx.account_id)
    return list(db.scalars(stmt))


def announcement_by_public_id(db: Session, public_id: str) -> Announcement:
    uid = records._uuid(public_id)
    item = db.scalar(select(Announcement).where(Announcement.public_id == uid)) if uid else None
    if item is None:
        raise not_found("Aviso não encontrado.")
    return item


def cancel(db: Session, announcement: Announcement) -> None:
    if announcement.status != "agendado":
        raise bad_request("already_sent", "Esse aviso já foi enviado.")
    announcement.status = "cancelado"
    db.flush()


@outbox.handler(ANNOUNCEMENT_EMAIL)
def _announcement_email(db: Session, payload: dict) -> None:
    announcement = db.get(Announcement, payload["announcement_id"])
    person = people.get_person(db, payload["person_id"])
    if announcement is None or person is None or person.anonymized_at is not None:
        return
    to = person.email or db.scalar(select(UserAccount.email).where(UserAccount.person_id == person.id))
    if not to:
        return
    paragraphs = [p.strip() for p in announcement.body.split("\n\n") if p.strip()]
    link = announcement.url or "/app/avisos"
    if not link.startswith("https://"):
        link = f"{get_settings().public_url}{link}"
    text, html = render(announcement.title, paragraphs, button=("Abrir no app", link))
    send_email(Email(to=to, subject=announcement.title, text=text, html=html, bulk=True))


# --- e-mail bounces -------------------------------------------------------------------------

_ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def bounced_addresses(message: email_lib.message.Message) -> set[str]:
    """Addresses that failed, from a delivery report (Final-Recipient) or the bounce text."""
    found = set()
    for part in message.walk():
        if part.get_content_type() == "message/delivery-status":
            for block in part.get_payload() or []:
                recipient = block.get("Final-Recipient") or block.get("Original-Recipient")
                if recipient:
                    found |= {a.lower() for a in _ADDRESS.findall(str(recipient))}
    if not found:
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                text = part.get_payload(decode=True) or b""
                found |= {a.lower() for a in _ADDRESS.findall(text.decode(errors="ignore"))}
        found = {a for a in found if not a.endswith("@estabelecendooreino.com")}
    return found


def record_bounce(db: Session, address: str, reason: str | None) -> None:
    address = address.strip().lower()
    if db.scalar(select(EmailBounce.id).where(EmailBounce.email == address)) is None:
        db.add(EmailBounce(email=address, reason=(reason or "")[:300] or None, bounced_at=utcnow()))
        db.flush()


def read_bounces(db: Session) -> int:
    """Worker, hourly: the bounces moved to the folder by the mailbox filter (ADR 0010)."""
    settings = get_settings()
    password = settings.smtp_password.get_secret_value()
    if settings.email_backend != "smtp" or not settings.smtp_username or not password:
        return 0
    count = 0
    with imaplib.IMAP4_SSL(settings.imap_host, settings.imap_port) as imap:
        imap.login(settings.smtp_username, password)
        status, _ = imap.select(settings.bounce_folder)
        if status != "OK":
            log.warning("pasta de devoluções não encontrada", extra={"data": {"folder": settings.bounce_folder}})
            return 0
        _, data = imap.search(None, "UNSEEN")
        for number in (data[0] or b"").split():
            _, parts = imap.fetch(number, "(RFC822)")
            raw = parts[0][1] if parts and isinstance(parts[0], tuple) else b""
            message = email_lib.message_from_bytes(raw)
            for address in bounced_addresses(message):
                record_bounce(db, address, message.get("Subject"))
                count += 1
            imap.store(number, "+FLAGS", "\\Seen")
    return count


def is_bounced(db_factory, address: str) -> bool:
    with db_factory() as db:
        return db.scalar(select(EmailBounce.id).where(EmailBounce.email == address)) is not None


def install_suppression() -> None:
    """Plug the bounce list into the core e-mail sender (bulk messages skip bounced addresses)."""
    from app.core.db import new_session

    core_email.set_suppression_check(lambda address: is_bounced(new_session, address))
