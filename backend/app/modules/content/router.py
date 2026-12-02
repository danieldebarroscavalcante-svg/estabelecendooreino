"""Messages and notes, devotionals, live and reading plans (F1-35 to F1-38).

Matrix row "Conteúdo e site": everyone reads; the secretariat and pastors write. A person's notes and
reading progress are theirs alone and use the own-profile permission.
"""

from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.modules.access.deps import client_ip, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.content import service as content
from app.modules.content import yvp
from app.modules.content.models import Devotional, Message, ReadingPlan

router = APIRouter(prefix="/content", tags=["conteúdo"])
me_router = APIRouter(prefix="/me", tags=["perfil"])

reader = require("content.read")
writer = require("content.write")
own = require("self_profile.write")


class MessageIn(BaseModel):
    title: str | None = Field(default=None, max_length=150)
    preacher: str | None = Field(default=None, max_length=120)
    preached_on: date | None = None
    youtube_url: str | None = Field(default=None, max_length=300)
    audio_url: str | None = Field(default=None, max_length=500)
    outline: str | None = Field(default=None, max_length=20000)
    references: list[str] | None = Field(default=None, max_length=10)
    series_id: str | None = None
    is_published: bool | None = None


class SeriesIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=300)


class DevotionalIn(BaseModel):
    publish_on: date | None = None
    title: str | None = Field(default=None, max_length=150)
    reference: str | None = Field(default=None, max_length=80)
    body: str | None = Field(default=None, max_length=20000)
    author: str | None = Field(default=None, max_length=120)


class PlanIn(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=300)
    is_active: bool | None = None


class DaysIn(BaseModel):
    days: list[list[str]] = Field(max_length=730)


class NoteIn(BaseModel):
    body: str = Field(max_length=20000)


class ReadIn(BaseModel):
    read: bool = True


@router.get("/bible")
def bible_text(ref: str = Query(max_length=80), ctx: AccessContext = Depends(reader)) -> dict:
    """The NVI text of a reference when the license allows it; otherwise `available: false` and the app shows the links."""
    return yvp.read(ref)


# --- output ---------------------------------------------------------------------------------


def _refs(references: list[str]) -> list[dict]:
    return [{"text": r, "links": content.bible_links(r), "inline": yvp.enabled()} for r in references]


def _message_out(db: Session, m: Message, *, full: bool = False, note: str | None = None) -> dict:
    series = db.get(content.Series, m.series_id) if m.series_id else None
    out = {
        "id": str(m.public_id),
        "title": m.title,
        "preacher": m.preacher,
        "preached_on": m.preached_on,
        "youtube_url": m.youtube_url,
        "audio_url": m.audio_url,
        "series": {"id": str(series.public_id), "title": series.title} if series else None,
        "is_published": m.is_published,
        "has_outline": bool(m.outline),
    }
    if full:
        out.update({"outline": m.outline, "references": _refs(m.references or []), "raw_references": m.references or [], "note": note})
    return out


def _devotional_out(d: Devotional) -> dict:
    return {
        "id": str(d.public_id),
        "publish_on": d.publish_on,
        "title": d.title,
        "reference": d.reference,
        "links": content.bible_links(d.reference) if d.reference else None,
        "inline": yvp.enabled(),
        "body": d.body,
        "author": d.author,
    }


def _plan_out(view: content.PlanView) -> dict:
    p = view.plan
    return {
        "id": str(p.public_id),
        "title": p.title,
        "description": p.description,
        "is_active": p.is_active,
        "total_days": view.total_days,
        "enrolled": view.enrollment is not None,
        "done": len(view.done),
        "next_day": view.next_day if view.enrollment else None,
        "finished": bool(view.enrollment and view.enrollment.finished_at),
    }


# --- everyone (read) ------------------------------------------------------------------------


@router.get("/home")
def home(db: Session = Depends(get_db), ctx: AccessContext = Depends(reader)) -> dict:
    """What the start of the app shows: live, today's devotional, the streak and the day of each plan in progress."""
    devotional = content.devotional_for(db)
    views = [v for v in content.my_plans(db, ctx.person_id) if v.enrollment and not v.enrollment.finished_at]
    current = []
    for view in views:
        number = view.next_day
        day = next((d for d in content.plan_days(db, view.plan) if d.day_number == number), None)
        if day is not None:
            current.append({"plan": _plan_out(view), "day": number, "references": _refs(day.references)})
    return {
        "live": content.live(db),
        "devotional": _devotional_out(devotional) if devotional else None,
        "streak": content.streak(db, ctx.person_id),
        "reading": current,
    }


@router.get("/live")
def get_live(db: Session = Depends(get_db), ctx: AccessContext = Depends(reader)) -> dict:
    return content.live(db)


@router.get("/messages")
def list_messages(db: Session = Depends(get_db), ctx: AccessContext = Depends(reader)) -> list[dict]:
    return [_message_out(db, m) for m in content.messages(db)]


@router.get("/messages/{message_id}")
def get_message(message_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(reader)) -> dict:
    message = content.by_public_id(db, message_id, include_draft=ctx.has_any("content.write"))
    note = content.note_of(db, ctx.person_id, message)
    return _message_out(db, message, full=True, note=note.body if note else "")


@router.get("/devotionals")
def list_devotionals(db: Session = Depends(get_db), ctx: AccessContext = Depends(reader)) -> list[dict]:
    return [_devotional_out(d) for d in content.devotionals(db, upcoming=False)]


@router.get("/plans")
def list_plans(db: Session = Depends(get_db), ctx: AccessContext = Depends(reader)) -> dict:
    return {"plans": [_plan_out(v) for v in content.my_plans(db, ctx.person_id)], "streak": content.streak(db, ctx.person_id)}


@router.get("/plans/{plan_id}")
def get_plan(plan_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(reader)) -> dict:
    plan = content.plan_by_public_id(db, plan_id)
    view = content.plan_view(db, ctx.person_id, plan)
    days = [
        {"day": d.day_number, "references": _refs(d.references), "done": d.day_number in view.done, "raw_references": d.references}
        for d in content.plan_days(db, plan)
    ]
    return {**_plan_out(view), "days": days}


# --- the person: notes and plans ------------------------------------------------------------


@me_router.get("/notes")
def my_notes(db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> list[dict]:
    return [{"message": _message_out(db, m), "body": n.body, "updated_at": n.updated_at} for n, m in content.notes_of(db, ctx.person_id)]


@me_router.put("/notes/{message_id}")
def save_note(message_id: str, body: NoteIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    message = content.by_public_id(db, message_id)
    note = content.save_note(db, ctx.person_id, message, body.body)
    db.commit()
    return {"body": note.body if note else ""}


@me_router.post("/plans/{plan_id}/start", status_code=201)
def start_plan(plan_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    plan = content.plan_by_public_id(db, plan_id)
    content.start_plan(db, ctx.person_id, plan)
    db.commit()
    return _plan_out(content.plan_view(db, ctx.person_id, plan))


@me_router.delete("/plans/{plan_id}")
def leave_plan(plan_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    content.leave_plan(db, ctx.person_id, content.plan_by_public_id(db, plan_id))
    db.commit()
    return {"ok": True}


@me_router.post("/plans/{plan_id}/days/{day}")
def mark_day(plan_id: str, day: int, body: ReadIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(own)) -> dict:
    view = content.mark_day(db, ctx.person_id, content.plan_by_public_id(db, plan_id), day, body.read)
    db.commit()
    return {**_plan_out(view), "streak": content.streak(db, ctx.person_id)}


# --- secretariat and pastors (write) --------------------------------------------------------


@router.get("/admin/messages")
def admin_messages(db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    return {
        "messages": [_message_out(db, m) for m in content.messages(db, include_draft=True)],
        "series": [{"id": str(s.public_id), "title": s.title} for s in content.series_list(db)],
    }


@router.post("/series", status_code=201)
def create_series(body: SeriesIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    series = content.save_series(db, body.title, body.description)
    db.commit()
    return {"id": str(series.public_id), "title": series.title}


def _message_data(db: Session, body: MessageIn) -> dict:
    data = body.model_dump(exclude_unset=True)
    if "series_id" in data:
        data["series_id"] = content.series_by_public_id(db, data["series_id"]).id if data["series_id"] else None
    return data


@router.post("/messages", status_code=201)
def create_message(body: MessageIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    message = content.save_message(db, _message_data(db, body))
    audit.record(db, actor_account_id=ctx.account_id, action="content.message_create", entity="message", entity_id=message.id, ip=client_ip(request))
    db.commit()
    return _message_out(db, message, full=True)


@router.patch("/messages/{message_id}")
def update_message(message_id: str, body: MessageIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    message = content.save_message(db, _message_data(db, body), content.by_public_id(db, message_id, include_draft=True))
    db.commit()
    return _message_out(db, message, full=True)


@router.delete("/messages/{message_id}")
def delete_message(message_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    message = content.by_public_id(db, message_id, include_draft=True)
    audit.record(db, actor_account_id=ctx.account_id, action="content.message_delete", entity="message", entity_id=message.id, ip=client_ip(request))
    content.delete_message(db, message)
    db.commit()
    return {"ok": True}


@router.get("/admin/devotionals")
def admin_devotionals(db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> list[dict]:
    return [_devotional_out(d) for d in content.devotionals(db, upcoming=True)]


@router.post("/devotionals", status_code=201)
def create_devotional(body: DevotionalIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    item = content.save_devotional(db, body.model_dump(exclude_unset=True))
    db.commit()
    return _devotional_out(item)


@router.patch("/devotionals/{devotional_id}")
def update_devotional(devotional_id: str, body: DevotionalIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    item = content.save_devotional(db, body.model_dump(exclude_unset=True), content.devotional_by_public_id(db, devotional_id))
    db.commit()
    return _devotional_out(item)


@router.delete("/devotionals/{devotional_id}")
def delete_devotional(devotional_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    db.delete(content.devotional_by_public_id(db, devotional_id))
    db.commit()
    return {"ok": True}


@router.get("/admin/plans")
def admin_plans(db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> list[dict]:
    return [_plan_out(content.plan_view(db, ctx.person_id, p)) for p in content.plans(db, include_inactive=True)]


@router.post("/plans", status_code=201)
def create_plan(body: PlanIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    plan = content.save_plan(db, body.model_dump(exclude_unset=True))
    db.commit()
    return _plan_out(content.plan_view(db, ctx.person_id, plan))


@router.patch("/plans/{plan_id}")
def update_plan(plan_id: str, body: PlanIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    plan: ReadingPlan = content.save_plan(db, body.model_dump(exclude_unset=True), content.plan_by_public_id(db, plan_id))
    db.commit()
    return _plan_out(content.plan_view(db, ctx.person_id, plan))


@router.put("/plans/{plan_id}/days")
def set_plan_days(plan_id: str, body: DaysIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(writer)) -> dict:
    plan = content.plan_by_public_id(db, plan_id)
    total = content.set_days(db, plan, body.days)
    db.commit()
    return {"total_days": total}
