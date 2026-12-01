"""Notification center, push, preferences (F1-32) and segmented announcements (F1-33).

Announcements follow the matrix row "Comunicação segmentada": a cell leader reaches their cell, a
supervisor their supervision or network, a ministry leader their ministry; the secretariat and the
pastors reach any segment, the whole church included.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import not_found
from app.core.time import local_tz
from app.modules.access.deps import client_ip, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.cells import service as cells
from app.modules.ministries import service as ministries
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Announcement, Notification
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import PersonStatus

router = APIRouter(prefix="/announcements", tags=["avisos"])
me_router = APIRouter(prefix="/me", tags=["perfil"])

own = require("self_profile.write")
writer = require("communication.write")


class ReadIn(BaseModel):
    id: str | None = None


class PreferencesIn(BaseModel):
    topics: dict[str, bool]


class SubscriptionIn(BaseModel):
    endpoint: str = Field(max_length=1000)
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class EndpointIn(BaseModel):
    endpoint: str = Field(max_length=1000)


class AudienceIn(BaseModel):
    everyone: bool = False
    cells: list[str] = Field(default_factory=list, max_length=50)
    ministries: list[str] = Field(default_factory=list, max_length=50)
    statuses: list[str] = Field(default_factory=list, max_length=10)
    age_min: int | None = Field(default=None, ge=0, le=120)
    age_max: int | None = Field(default=None, ge=0, le=120)


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    body: str = Field(min_length=3, max_length=4000)
    url: str | None = Field(default=None, max_length=300)
    audience: AudienceIn
    send_email: bool = False
    send_at: datetime | None = None


def _item_out(n: Notification) -> dict:
    return {
        "id": str(n.public_id),
        "topic": n.topic,
        "title": n.title,
        "body": n.body,
        "url": n.url,
        "created_at": n.created_at,
        "read": n.read_at is not None,
        "is_announcement": n.announcement_id is not None,
    }


# --- the person -----------------------------------------------------------------------------


@me_router.get("/notifications")
def my_notifications(db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    return {
        "items": [_item_out(n) for n in notifications.center(db, ctx.person_id)],
        "unread": notifications.unread_count(db, ctx.person_id),
        "preferences": notifications.preferences(db, ctx.person_id),
        "topics": notifications.TOPICS,
        "push_key": get_settings().vapid_public_key or None,
        "devices": notifications.devices(db, ctx.person_id),
    }


@me_router.get("/notifications/count")
def my_unread(db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    return {"unread": notifications.unread_count(db, ctx.person_id)}


@me_router.get("/notifications/{notification_id}")
def my_notification(notification_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    """One item, with the whole text when it is an announcement."""
    uid = records._uuid(notification_id)
    item = db.scalar(select(Notification).where(Notification.public_id == uid, Notification.person_id == ctx.person_id)) if uid else None
    if item is None:
        raise not_found("Notificação não encontrada.")
    out = _item_out(item)
    if item.announcement_id:
        announcement = db.get(Announcement, item.announcement_id)
        author = people.get_person(db, announcement.author_person_id) if announcement and announcement.author_person_id else None
        out.update({"body": announcement.body if announcement else item.body, "author": author.display_name if author else None})
    notifications.mark_read(db, ctx.person_id, notification_id)
    db.commit()
    return out


@me_router.post("/notifications/read")
def read(body: ReadIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    notifications.mark_read(db, ctx.person_id, body.id)
    db.commit()
    return {"unread": notifications.unread_count(db, ctx.person_id)}


@me_router.put("/notifications/preferences")
def save_preferences(body: PreferencesIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    notifications.set_preferences(db, ctx.person_id, body.topics)
    db.commit()
    return notifications.preferences(db, ctx.person_id)


@me_router.post("/push/subscribe", status_code=201)
def subscribe(body: SubscriptionIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    notifications.subscribe(db, ctx.person_id, endpoint=body.endpoint, p256dh=body.p256dh, auth=body.auth, user_agent=request.headers.get("user-agent"))
    db.commit()
    return {"devices": notifications.devices(db, ctx.person_id)}


@me_router.post("/push/unsubscribe")
def unsubscribe(body: EndpointIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    notifications.unsubscribe(db, ctx.person_id, body.endpoint)
    db.commit()
    return {"devices": notifications.devices(db, ctx.person_id)}


@me_router.post("/push/test")
def test_push(db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    """A notification to the person themself, to check the phone shows it."""
    notifications.notify(db, {ctx.person_id}, "avisos", "Notificações ligadas", "Assim chegam os avisos da igreja no seu celular.", "/app/avisos")
    outbox.commit(db)
    return {"ok": True}


# --- announcements --------------------------------------------------------------------------


def _ids(public_ids: list[str], lookup) -> list[int]:
    return [lookup(pid).id for pid in public_ids]


def _audience(db: Session, body: AudienceIn) -> dict:
    return {
        "everyone": body.everyone,
        "cells": _ids(body.cells, lambda pid: cells.by_public_id(db, pid)),
        "ministries": _ids(body.ministries, lambda pid: ministries.by_public_id(db, pid)),
        "statuses": body.statuses,
        "age_min": body.age_min,
        "age_max": body.age_max,
    }


def _announcement_out(db: Session, a: Announcement) -> dict:
    author = people.get_person(db, a.author_person_id) if a.author_person_id else None
    cell_names = [c.name for c in cells.list_cells(db, set(a.audience.get("cells") or []) or {-1})]
    ministry_names = [m.name for m in ministries.list_ministries(db, set(a.audience.get("ministries") or []) or {-1})]
    return {
        "id": str(a.public_id),
        "title": a.title,
        "body": a.body,
        "url": a.url,
        "status": a.status,
        "send_email": a.send_email,
        "send_at": a.send_at,
        "sent_at": a.sent_at,
        "recipients": a.recipients,
        "author": author.display_name if author else None,
        "audience": {
            "everyone": bool(a.audience.get("everyone")),
            "cells": cell_names,
            "ministries": ministry_names,
            "statuses": a.audience.get("statuses") or [],
            "age_min": a.audience.get("age_min"),
            "age_max": a.audience.get("age_max"),
        },
    }


@router.get("/meta")
def meta(db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    """The segments the author can reach."""
    reach = notifications.reach_of(db, ctx)
    cell_list = cells.list_cells(db, None if reach.everyone else reach.cells or {-1}, include_paused=False)
    ministry_list = ministries.list_ministries(db, None if reach.everyone else reach.ministries or {-1})
    return {
        "everyone": reach.everyone,
        "cells": [{"id": str(c.public_id), "name": c.name} for c in cell_list],
        "ministries": [{"id": str(m.public_id), "name": m.name} for m in ministry_list if m.is_active],
        "statuses": [
            {"key": s.key, "name": s.name} for s in db.scalars(select(PersonStatus).where(PersonStatus.key != "falecido").order_by(PersonStatus.sort_order))
        ],
        "email_allowed": True,
    }


@router.post("/count")
def count(body: AudienceIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    """How many people the segment reaches, before sending."""
    audience = notifications.check_audience(notifications.reach_of(db, ctx), _audience(db, body))
    return {"people": len(notifications.audience_ids(db, audience))}


@router.get("")
def list_announcements(db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> list[dict]:
    return [_announcement_out(db, a) for a in notifications.announcements_by(db, ctx)]


@router.post("", status_code=201)
def create(body: AnnouncementIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    send_at = body.send_at
    if send_at is not None and send_at.tzinfo is None:
        send_at = send_at.replace(tzinfo=local_tz())
    announcement = notifications.create_announcement(
        db, ctx, title=body.title, body=body.body, url=body.url, audience=_audience(db, body.audience), send_email=body.send_email, send_at=send_at
    )
    audit.record(db, actor_account_id=ctx.account_id, action="announcement.create", entity="announcement", entity_id=announcement.id, ip=client_ip(request))
    outbox.commit(db)
    return _announcement_out(db, announcement)


@router.post("/{announcement_id}/cancel")
def cancel(announcement_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    announcement = notifications.announcement_by_public_id(db, announcement_id)
    reach = notifications.reach_of(db, ctx)
    if not reach.everyone and announcement.author_account_id != ctx.account_id:
        raise not_found("Aviso não encontrado.")
    notifications.cancel(db, announcement)
    db.commit()
    return _announcement_out(db, announcement)
