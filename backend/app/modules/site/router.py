"""Public site data (F1-41): services, upcoming events, latest messages and the live card.

Open to anyone, so it only carries what the church already shows publicly: never notes, outlines
of drafts, addresses of groups or anything about people.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.modules.church import service as church
from app.modules.content import service as content
from app.modules.events import service as events
from app.modules.services import service as services

router = APIRouter(prefix="/public", tags=["site"])


def _message(m, series_title: str | None) -> dict:
    return {
        "id": str(m.public_id),
        "title": m.title,
        "preacher": m.preacher,
        "preached_on": m.preached_on,
        "series": series_title,
        "youtube_url": m.youtube_url,
        "audio_url": m.audio_url,
    }


@router.get("/site")
def site(db: Session = Depends(get_db)) -> dict:
    info = church.get_church(db)
    place = church.primary_site(db)
    return {
        "name": info.name if info else "Ministério Estabelecendo o Reino",
        "address": f"{place.street}, {place.number} · {place.district}, {place.city}/{place.state}" if place else None,
        "services": [
            {
                "id": str(t.public_id),
                "name": t.name,
                "weekday": t.weekday,
                "weekday_label": services.weekday_label(t.weekday),
                "time": t.start_time.strftime("%H:%M"),
            }
            for t in services.list_templates(db)
            if t.is_active
        ],
        "events": [
            {"slug": e.slug, "title": e.title, "subtitle": e.subtitle, "venue": e.venue_name, "starts_at": s.starts_at} for e, s in events.public_upcoming(db)
        ],
        "messages": [_message(m, series) for m, series in content.published_with_series(db, 6)],
        "live": content.live(db),
    }


@router.get("/messages")
def messages(db: Session = Depends(get_db)) -> dict:
    return {"items": [_message(m, series) for m, series in content.published_with_series(db, 60)]}


@router.get("/messages/{message_id}")
def message(message_id: str, db: Session = Depends(get_db)) -> dict:
    found = content.by_public_id(db, message_id)
    series = next((title for m, title in content.published_with_series(db, 500) if m.id == found.id), None)
    return _message(found, series)
