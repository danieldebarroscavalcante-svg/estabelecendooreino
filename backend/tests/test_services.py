"""Services, attendance, check-in, headcount and membership card (M2: F1-15 to F1-19)."""

import logging
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select, text

from app.core.time import local_tz, utcnow
from app.modules.church import service as church
from app.modules.people import records
from app.modules.people import service as people
from app.modules.privacy import service as privacy
from app.modules.services import service as services
from app.modules.services.models import Attendance, Service, ServiceTemplate
from tests.conftest import make_account, sign_in

# A point inside the temple and one about 1 km away (coordinates of the test, not of the church).
TEMPLE = (-23.540000, -46.400000)
INSIDE = (-23.540300, -46.400200)  # ~39 m
FAR = (-23.549000, -46.400000)  # ~1 km


@pytest.fixture
def temple(db):
    services.set_temple_location(db, *TEMPLE, radius_m=80)
    services.ensure_templates(db)
    return church.primary_site(db)


def open_service(db, *, minutes_from_now=10, attendance=True, name="Culto"):
    site = church.primary_site(db)
    start = utcnow() + timedelta(minutes=minutes_from_now)
    service = Service(site_id=site.id, name=name, starts_at=start, ends_at=start + timedelta(hours=2), takes_attendance=attendance, checkin_opens_min=30)
    db.add(service)
    db.flush()
    return service


def member(client, db, email="membro@exemplo.com", *, location=True):
    account = make_account(db, email, "Maria Souza")
    if location:
        privacy.set_consent(db, person_id=account.person_id, purpose="localizacao", granted=True, given_by_person_id=account.person_id, actor_account_id=None)
    sign_in(client, db, account)
    return account


def staff(client, db, role, email):
    account = make_account(db, email, f"Equipe {role}", roles=[(role, "church", None)])
    sign_in(client, db, account)
    return account


def checkin(client, service, point, confirm=True, accuracy=10):
    return client.post(
        f"/api/v1/services/{service.public_id}/checkin", json={"latitude": point[0], "longitude": point[1], "accuracy": accuracy, "confirm": confirm}
    )


# --- schedule --------------------------------------------------------------------------------


def test_sunday_schedule_generates_eight_weeks_once(db, temple):
    sunday = date(2027, 1, 3)
    assert sunday.weekday() == 6
    db.execute(text("delete from service"))
    created = services.generate(db, today=sunday)
    assert created == 24
    assert services.generate(db, today=sunday) == 0
    first = db.scalars(select(Service).order_by(Service.starts_at).limit(3)).all()
    assert [(s.name, s.starts_at.astimezone(local_tz()).strftime("%a %H:%M"), s.takes_attendance) for s in first] == [
        ("Estudo Bíblico", "Sun 08:00", True),
        ("Café", "Sun 09:00", False),
        ("Culto", "Sun 10:00", True),
    ]
    assert first[2].ends_at - first[2].starts_at == timedelta(hours=2)
    # On a Monday, the first occurrence is the next Sunday.
    db.execute(text("delete from service"))
    services.generate(db, today=date(2027, 1, 4))
    assert db.scalars(select(Service).order_by(Service.starts_at)).first().starts_at.astimezone(local_tz()).date() == date(2027, 1, 10)


def test_member_sees_the_agenda(client, db, temple):
    services.generate(db)
    member(client, db)
    items = client.get("/api/v1/services").json()
    assert {i["name"] for i in items} >= {"Estudo Bíblico", "Café", "Culto"}
    assert all(i["attendance_count"] is None for i in items)
    cafe = next(i for i in items if i["name"] == "Café")
    assert cafe["takes_attendance"] is False and cafe["checked_in"] is None


def test_secretary_manages_templates_and_occurrences(client, db, temple):
    staff(client, db, "secretary", "sec@exemplo.com")
    templates = client.get("/api/v1/services/templates").json()
    assert [(t["name"], t["weekday_label"], t["start_time"]) for t in templates] == [
        ("Estudo Bíblico", "domingo", "08:00:00"),
        ("Café", "domingo", "09:00:00"),
        ("Culto", "domingo", "10:00:00"),
    ]
    created = client.post("/api/v1/services/templates", json={"name": "Culto de oração", "weekday": 2, "start_time": "20:00", "duration_min": 90})
    assert created.status_code == 201
    assert db.scalar(select(Service).where(Service.name == "Culto de oração")) is not None
    assert client.post("/api/v1/services/templates", json={"name": "Sem dia"}).status_code == 400
    assert client.patch(f"/api/v1/services/templates/{created.json()['id']}", json={"duration_min": 5}).status_code == 400
    assert client.patch("/api/v1/services/templates/00000000-0000-0000-0000-000000000000", json={"name": "X"}).status_code == 404

    service = open_service(db, minutes_from_now=60 * 24)
    url = f"/api/v1/services/{service.public_id}"
    assert client.patch(url, json={"youtube_url": "https://www.youtube.com/live/abc"}).json()["youtube_url"] == "https://www.youtube.com/live/abc"
    assert client.patch(url, json={"youtube_url": "https://exemplo.com/video"}).json()["detail"]["code"] == "invalid_youtube"
    moved = (service.starts_at + timedelta(hours=1)).isoformat()
    body = client.patch(url, json={"starts_at": moved}).json()
    assert datetime.fromisoformat(body["ends_at"]) - datetime.fromisoformat(body["starts_at"]) == timedelta(hours=2)
    assert client.patch(url, json={"status": "cancelado"}).json()["status"] == "cancelado"
    assert client.patch(url, json={"status": "adiado"}).status_code == 400


def test_reception_volunteer_cannot_set_up_services(client, db, temple):
    staff(client, db, "volunteer", "vol@exemplo.com")
    assert client.get("/api/v1/services/templates").status_code == 403
    assert client.put("/api/v1/services/location", json={"latitude": 0, "longitude": 0}).status_code == 403
    service = open_service(db)
    assert client.patch(f"/api/v1/services/{service.public_id}", json={"status": "cancelado"}).status_code == 403


def test_temple_location_is_set_by_the_secretariat(client, db):
    staff(client, db, "secretary", "sec@exemplo.com")
    response = client.put("/api/v1/services/location", json={"latitude": -23.5, "longitude": -46.4, "radius_m": 100})
    assert response.json() == {"latitude": -23.5, "longitude": -46.4, "radius_m": 100}
    assert client.get("/api/v1/services/location").json()["radius_m"] == 100
    assert client.put("/api/v1/services/location", json={"latitude": -23.5, "longitude": -46.4, "radius_m": 5}).status_code == 400
    assert client.put("/api/v1/services/location", json={"latitude": 123, "longitude": -46.4}).status_code == 400


# --- one-tap check-in (F1-17) ---------------------------------------------------------------


def test_distance():
    assert services.distance_m(*TEMPLE, *TEMPLE) == 0
    assert 30 < services.distance_m(*TEMPLE, *INSIDE) < 50
    assert 950 < services.distance_m(*TEMPLE, *FAR) < 1050


def test_checkin_inside_the_temple_and_the_window(client, db, temple):
    account = member(client, db)
    service = open_service(db)
    status = client.get("/api/v1/services/checkin").json()
    assert status["location_consent"] is True and status["temple_ready"] is True
    assert [s["id"] for s in status["services"]] == [str(service.public_id)]

    assert checkin(client, service, FAR, confirm=False).json() == {"inside": False}
    assert checkin(client, service, FAR).json()["detail"]["code"] == "outside_temple"
    assert checkin(client, service, INSIDE, confirm=False).json() == {"inside": True}
    assert db.scalar(select(Attendance)) is None
    assert checkin(client, service, INSIDE).json() == {"inside": True, "status": "registrado"}
    assert checkin(client, service, INSIDE).json()["status"] == "ja_registrado"
    attendance = db.scalar(select(Attendance).where(Attendance.person_id == account.person_id))
    assert attendance.source == "toque"
    titles = [e.title for e in records.timeline(db, account.person_id, include_pastoral=False)]
    assert titles[0].startswith("Presença: Culto de ")
    assert client.get("/api/v1/services/checkin").json()["services"][0]["checked_in"] is True


def test_gps_accuracy_widens_the_radius_only_a_little(db, temple):
    site = church.primary_site(db)
    point_120m = (-23.541080, -46.400000)
    assert not services.inside_temple(site, *point_120m, accuracy=0)
    assert services.inside_temple(site, *point_120m, accuracy=50)
    assert not services.inside_temple(site, *FAR, accuracy=5000)


def test_checkin_rules(client, db, temple):
    member(client, db, location=False)
    service = open_service(db)
    # Location is asked only after the specific consent.
    assert checkin(client, service, INSIDE).status_code == 403
    member(client, db, email="outra@exemplo.com")
    assert checkin(client, open_service(db, minutes_from_now=60), INSIDE).status_code == 400  # opens 30 min before
    assert checkin(client, open_service(db, attendance=False, name="Café"), INSIDE).status_code == 400
    cancelled = open_service(db)
    cancelled.status = "cancelado"
    db.flush()
    assert checkin(client, cancelled, INSIDE).json()["detail"]["code"] == "checkin_closed"
    # A visitor has no check-in in the matrix; the reception registers them.
    visitor = make_account(db, "visitante@exemplo.com", "Visitante Novo", status="visitante")
    sign_in(client, db, visitor)
    assert checkin(client, service, INSIDE).status_code == 403
    assert client.get("/api/v1/services/checkin").status_code == 403


def test_checkin_needs_the_temple_location(client, db):
    services.ensure_templates(db)
    member(client, db)
    service = open_service(db)
    assert client.get("/api/v1/services/checkin").json()["temple_ready"] is False
    assert checkin(client, service, INSIDE).json()["detail"]["code"] == "temple_location_missing"


def test_coordinates_are_never_stored_or_logged(client, db, temple, caplog):
    """The position is compared with the temple and discarded: no table and no log line keeps it."""
    member(client, db)
    service = open_service(db)
    caplog.set_level(logging.DEBUG)
    lat, lon = "-23.5403", "-46.4002"
    checkin(client, service, INSIDE)
    client.post(f"/api/v1/services/{service.public_id}/checkin", json={"latitude": -23.5403, "longitude": "não é número"})
    assert lat not in caplog.text and lon not in caplog.text
    db.flush()
    dump = db.execute(
        text(
            "select string_agg(t::text, ' ') from ("
            "select row_to_json(a)::text as t from attendance a union all "
            "select row_to_json(l)::text from audit_log l union all "
            "select row_to_json(e)::text from timeline_entry e union all "
            "select row_to_json(o)::text from outbox o) x"
        )
    ).scalar()
    assert lat not in (dump or "") and lon not in (dump or "")


# --- reception: QR, name search, manual, corrections (F1-16) --------------------------------


def card_code(client, db, account):
    sign_in(client, db, account)
    response = client.get("/api/v1/me/card")
    assert response.status_code == 200
    token = services.card_token(db, people.get_person(db, account.person_id), None)
    return response.json(), token


def test_member_card_has_an_opaque_qr(client, db, temple):
    account = member(client, db)
    card, token = card_code(client, db, account)
    assert card["name"] == "Maria Souza" and card["status"] == "Membro"
    assert card["qr"].startswith("data:image/svg+xml")
    assert token.startswith("MER1.") and "Maria" not in token and str(account.person_id) not in token
    # The same card shows every time.
    assert client.get("/api/v1/me/card").json()["qr"] == card["qr"]
    visitor = make_account(db, "visitante@exemplo.com", "Visitante Novo", status="visitante")
    sign_in(client, db, visitor)
    assert client.get("/api/v1/me/card").status_code == 403


def test_reception_reads_cards_green_amber_red(client, db, temple):
    account = member(client, db)
    _, token = card_code(client, db, account)
    service = open_service(db)
    staff(client, db, "volunteer", "vol@exemplo.com")
    url = f"/api/v1/services/{service.public_id}/scan"
    assert client.post(url, json={"code": token}).json() == {"result": "green", "name": "Maria Souza", "message": "Presença registrada"}
    assert client.post(url, json={"code": token}).json()["result"] == "amber"
    assert client.post(url, json={"code": "MER1.inventado"}).json()["result"] == "red"
    assert client.post(url, json={"code": "https://exemplo.com"}).json()["result"] == "red"
    closed = open_service(db, minutes_from_now=60 * 5)
    assert client.post(f"/api/v1/services/{closed.public_id}/scan", json={"code": token}).json()["result"] == "red"
    assert db.scalar(select(Attendance).where(Attendance.person_id == account.person_id)).source == "qr"


def test_reissued_card_invalidates_the_old_qr(client, db, temple):
    account = member(client, db)
    _, old = card_code(client, db, account)
    staff(client, db, "secretary", "sec@exemplo.com")
    person_id = str(people.get_person(db, account.person_id).public_id)
    assert client.get(f"/api/v1/cards/{person_id}").json()["issued_at"] is not None
    assert client.post(f"/api/v1/cards/{person_id}/reissue").status_code == 200
    service = open_service(db)
    assert client.post(f"/api/v1/services/{service.public_id}/scan", json={"code": old}).json()["result"] == "red"
    staff(client, db, "volunteer", "vol@exemplo.com")
    assert client.post(f"/api/v1/cards/{person_id}/reissue").status_code == 403


def test_name_search_and_manual_presence(client, db, temple):
    account = member(client, db)
    service = open_service(db)
    staff(client, db, "volunteer", "vol@exemplo.com")
    found = client.get(f"/api/v1/services/{service.public_id}/search", params={"q": "maria"}).json()
    assert found == [{"id": found[0]["id"], "name": "Maria Souza", "present": False}]
    assert client.get(f"/api/v1/services/{service.public_id}/search", params={"q": "m"}).json() == []
    assert client.post(f"/api/v1/services/{service.public_id}/attendance", json={"person_id": found[0]["id"]}).json()["result"] == "green"
    assert client.get(f"/api/v1/services/{service.public_id}/search", params={"q": "maria"}).json()[0]["present"] is True
    assert db.scalar(select(Attendance).where(Attendance.person_id == account.person_id)).source == "manual"
    # The volunteer sees no attendance list (note 7) and cannot remove presences.
    assert client.get(f"/api/v1/services/{service.public_id}/attendance").status_code == 403


def test_secretary_lists_and_fixes_presences(client, db, temple):
    account = member(client, db)
    service = open_service(db)
    checkin(client, service, INSIDE)
    staff(client, db, "secretary", "sec@exemplo.com")
    listing = client.get(f"/api/v1/services/{service.public_id}/attendance").json()
    assert [(i["name"], i["source"]) for i in listing["items"]] == [("Maria Souza", "toque")]
    item_id = listing["items"][0]["id"]
    assert client.delete(f"/api/v1/services/{service.public_id}/attendance/{item_id}").json() == {"ok": True}
    assert client.delete(f"/api/v1/services/{service.public_id}/attendance/{item_id}").status_code == 409
    assert client.get(f"/api/v1/services/{service.public_id}/attendance").json()["items"] == []
    # After the correction the person can be registered again.
    person_id = str(people.get_person(db, account.person_id).public_id)
    assert client.post(f"/api/v1/services/{service.public_id}/attendance", json={"person_id": person_id}).json()["result"] == "green"
    other = open_service(db, minutes_from_now=-20)
    assert client.delete(f"/api/v1/services/{other.public_id}/attendance/{item_id}").status_code == 404


# --- headcount (F1-18) ----------------------------------------------------------------------


def test_headcount(client, db, temple):
    service = open_service(db)
    staff(client, db, "volunteer", "vol@exemplo.com")
    url = f"/api/v1/services/{service.public_id}/headcount"
    assert client.get(url).json() == {"adults": 0, "children": 0, "checked_in": 0}
    assert client.put(url, json={"adults": 120, "children": 18}).json() == {"adults": 120, "children": 18, "checked_in": 0}
    assert client.put(url, json={"adults": 121, "children": 18}).json()["adults"] == 121
    assert client.put(url, json={"adults": -1, "children": 0}).status_code == 422
    staff(client, db, "secretary", "sec@exemplo.com")
    agenda = {i["id"]: i for i in client.get("/api/v1/services").json()}
    assert agenda[str(service.public_id)]["headcount"] == {"adults": 121, "children": 18}
    member(client, db)
    assert client.put(url, json={"adults": 1, "children": 0}).status_code == 403


def test_task_generates_services(db, temple, monkeypatch):
    from app.workers import tasks

    class Session:
        def __enter__(self):
            return db

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(tasks, "new_session", Session)
    monkeypatch.setattr(db, "commit", lambda: None)
    db.execute(text("delete from service"))
    assert tasks.generate_services() == 24
    assert db.scalar(select(ServiceTemplate.id)) is not None
