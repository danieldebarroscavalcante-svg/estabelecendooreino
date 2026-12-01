"""Public site data: only what the church shows publicly (M7: F1-41)."""

from datetime import date, timedelta

from app.core.time import utcnow
from app.modules.content import service as content
from app.modules.events import service as events
from app.modules.services import service as presence


def test_site_shows_services_events_and_published_messages_without_signing_in(client, db):
    presence.ensure_templates(db)
    from app.modules.church import service as church

    church.ensure_church(db)
    published = content.save_message(
        db, {"title": "Confiança", "preacher": "Pastor", "preached_on": date.today(), "is_published": True, "references": ["Salmos 23"]}
    )
    content.save_message(db, {"title": "Rascunho", "preacher": "Pastor", "preached_on": date.today(), "is_published": False})
    event = events.create_event(db, title="Conferência", starts_at=utcnow() + timedelta(days=20), capacity=50, ministry_id=None, account_id=None)
    hidden = events.create_event(db, title="Evento interno", starts_at=utcnow() + timedelta(days=10), capacity=50, ministry_id=None, account_id=None)
    event.status = "open"
    hidden.status = "draft"
    db.flush()

    data = client.get("/api/v1/public/site").json()
    assert [s["name"] for s in data["services"]][:1] == ["Estudo Bíblico"]
    assert [e["title"] for e in data["events"]] == ["Conferência"]
    assert [m["title"] for m in data["messages"]] == ["Confiança"]
    assert "outline" not in data["messages"][0] and "note" not in data["messages"][0]

    listed = client.get("/api/v1/public/messages").json()["items"]
    assert [m["title"] for m in listed] == ["Confiança"]
    assert client.get(f"/api/v1/public/messages/{published.public_id}").json()["title"] == "Confiança"
    draft = next(m for m in content.messages(db, include_draft=True) if m.title == "Rascunho")
    assert client.get(f"/api/v1/public/messages/{draft.public_id}").status_code == 404
    assert client.get("/api/v1/public/messages/not-an-id").status_code == 404
