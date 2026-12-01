"""Messages and notes, devotionals, live and reading plans (M6: F1-35 to F1-38)."""

from datetime import timedelta

from sqlalchemy import select

from app.core.time import utcnow
from app.modules.church import service as church
from app.modules.content import service as content
from app.modules.content.models import ReadingProgress
from app.modules.identity.models import UserAccount
from tests.conftest import make_account, sign_in

CONTENT = "/api/v1/content"
ME = "/api/v1/me"


def secretary(client, db):
    account = db.scalar(select(UserAccount).where(UserAccount.email == "sec@exemplo.com"))
    account = account or make_account(db, "sec@exemplo.com", "Secretaria", roles=[("secretary", "church", None)])
    sign_in(client, db, account)
    return account


def member(client, db, email="maria@exemplo.com", name="Maria"):
    account = make_account(db, email, name)
    sign_in(client, db, account)
    return account


def test_bible_links_open_on_youversion():
    links = content.bible_links("João 3.16-21")
    assert links["nvi"] == "https://www.bible.com/search/bible?q=Jo%C3%A3o+3.16-21&version_id=129"
    assert "version_id" not in links["any"]


def test_message_with_series_and_the_notes_stay_private(client, db):
    secretary(client, db)
    series = client.post(f"{CONTENT}/series", json={"title": "Fé que move"}).json()
    created = client.post(
        f"{CONTENT}/messages",
        json={
            "title": "Confiança",
            "preacher": "Pastor Daniel",
            "youtube_url": "https://youtu.be/abc",
            "audio_url": "https://exemplo.com/a.mp3",
            "outline": "1. Confie\n\n2. Espere",
            "references": ["Salmos 23", "João 3.16"],
            "series_id": series["id"],
        },
    ).json()
    assert created["series"]["title"] == "Fé que move" and created["references"][0]["links"]["nvi"].endswith("version_id=129")
    draft = client.post(f"{CONTENT}/messages", json={"title": "Rascunho", "is_published": False}).json()
    assert client.post(f"{CONTENT}/messages", json={"title": "Ruim", "youtube_url": "http://inseguro"}).status_code == 400

    maria = member(client, db)
    assert [m["title"] for m in client.get(f"{CONTENT}/messages").json()] == ["Confiança"]
    assert client.get(f"{CONTENT}/messages/{draft['id']}").status_code == 404
    assert client.get(f"{CONTENT}/messages/{created['id']}").json()["note"] == ""
    assert client.put(f"{ME}/notes/{created['id']}", json={"body": "Confiar mesmo sem entender."}).json() == {"body": "Confiar mesmo sem entender."}
    assert client.get(f"{CONTENT}/messages/{created['id']}").json()["note"] == "Confiar mesmo sem entender."
    assert [n["body"] for n in client.get(f"{ME}/notes").json()] == ["Confiar mesmo sem entender."]

    # Nobody else sees the note, not even the secretariat.
    secretary(client, db)
    assert client.get(f"{CONTENT}/messages/{created['id']}").json()["note"] == ""
    assert client.get(f"{ME}/notes").json() == []
    # An empty text removes it.
    sign_in(client, db, maria)
    assert client.put(f"{ME}/notes/{created['id']}", json={"body": "  "}).json() == {"body": ""}
    assert client.get(f"{ME}/notes").json() == []
    # A member does not publish.
    assert client.post(f"{CONTENT}/messages", json={"title": "Minha"}).status_code == 403


def test_devotional_shows_on_its_day_only(client, db):
    secretary(client, db)
    today = str(content.today())
    tomorrow = str(content.today() + timedelta(days=1))
    client.post(f"{CONTENT}/devotionals", json={"publish_on": today, "title": "Hoje", "reference": "Salmos 1", "body": "Bem-aventurado o homem..."})
    client.post(f"{CONTENT}/devotionals", json={"publish_on": tomorrow, "title": "Amanhã", "body": "Texto do devocional de amanhã."})
    assert client.post(f"{CONTENT}/devotionals", json={"publish_on": today, "title": "Repetido", "body": "Outro texto qualquer."}).status_code == 409
    assert [d["title"] for d in client.get(f"{CONTENT}/admin/devotionals").json()] == ["Hoje", "Amanhã"]
    member(client, db)
    home = client.get(f"{CONTENT}/home").json()
    assert home["devotional"]["title"] == "Hoje" and home["devotional"]["links"]["nvi"].endswith("version_id=129")
    assert [d["title"] for d in client.get(f"{CONTENT}/devotionals").json()] == ["Hoje"]  # tomorrow's stays hidden


def test_live_card_follows_the_service_window(client, db):
    from app.modules.services.models import Service

    member(client, db)
    assert client.get(f"{CONTENT}/live").json()["live_now"] is False
    site = church.primary_site(db)
    now = utcnow()
    db.add(Service(site_id=site.id, name="Culto de Domingo", starts_at=now - timedelta(minutes=10), ends_at=now + timedelta(hours=1), takes_attendance=True))
    db.flush()
    live = client.get(f"{CONTENT}/live").json()
    assert live["live_now"] is True and live["service"] == "Culto de Domingo" and live["live_url"].endswith("/live")


def test_reading_plan_progress_and_streak(client, db):
    secretary(client, db)
    plan = client.post(f"{CONTENT}/plans", json={"title": "Salmos em 3 dias", "description": "Um começo"}).json()
    assert client.put(f"{CONTENT}/plans/{plan['id']}/days", json={"days": [["Salmos 1"], ["Salmos 2", "Salmos 3"], ["Salmos 4"]]}).json() == {"total_days": 3}
    assert client.put(f"{CONTENT}/plans/{plan['id']}/days", json={"days": [["Salmos 1"], []]}).status_code == 400

    maria = member(client, db)
    listed = client.get(f"{CONTENT}/plans").json()
    assert [(p["title"], p["total_days"], p["enrolled"]) for p in listed["plans"]] == [("Salmos em 3 dias", 3, False)] and listed["streak"] == 0
    assert client.post(f"{ME}/plans/{plan['id']}/days/1", json={"read": True}).status_code == 400  # start first
    started = client.post(f"{ME}/plans/{plan['id']}/start").json()
    assert started["enrolled"] and started["next_day"] == 1
    home = client.get(f"{CONTENT}/home").json()
    assert home["reading"][0]["day"] == 1 and home["reading"][0]["references"][0]["text"] == "Salmos 1"

    marked = client.post(f"{ME}/plans/{plan['id']}/days/1", json={"read": True}).json()
    assert (marked["done"], marked["next_day"], marked["streak"]) == (1, 2, 1)
    detail = client.get(f"{CONTENT}/plans/{plan['id']}").json()
    assert [d["done"] for d in detail["days"]] == [True, False, False]
    # Reading yesterday and today makes a streak of 2; a gap breaks it.
    enrollment = content.enrollment_of(db, maria.person_id, content.plan_by_public_id(db, plan["id"]))
    row = db.scalar(select(ReadingProgress).where(ReadingProgress.enrollment_id == enrollment.id))
    row.read_on = content.today() - timedelta(days=1)
    db.flush()
    assert client.post(f"{ME}/plans/{plan['id']}/days/2", json={"read": True}).json()["streak"] == 2
    row.read_on = content.today() - timedelta(days=3)
    db.flush()
    assert content.streak(db, maria.person_id) == 1
    # Undo a day, finish the plan, leave it.
    assert client.post(f"{ME}/plans/{plan['id']}/days/2", json={"read": False}).json()["done"] == 1
    client.post(f"{ME}/plans/{plan['id']}/days/2", json={"read": True})
    done = client.post(f"{ME}/plans/{plan['id']}/days/3", json={"read": True}).json()
    assert done["finished"] is True and done["next_day"] is None
    assert client.get(f"{CONTENT}/home").json()["reading"] == []  # a finished plan leaves the start of the app
    assert client.delete(f"{ME}/plans/{plan['id']}").json() == {"ok": True}
    assert client.get(f"{CONTENT}/plans/{plan['id']}").json()["enrolled"] is False
    assert client.post(f"{ME}/plans/{plan['id']}/days/9", json={"read": True}).status_code == 400
