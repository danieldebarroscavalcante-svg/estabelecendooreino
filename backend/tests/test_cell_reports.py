"""Weekly MER HOME report (M3: F1-21)."""

import uuid
from datetime import date, time, timedelta

from sqlalchemy import select

from app.core.time import local_tz, utcnow
from app.modules.cells import reports
from app.modules.cells import service as cells
from app.modules.cells.models import Cell, CellMeeting
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import Person, RegistrationReview
from app.modules.privacy import service as privacy
from app.modules.services import service as presence
from tests.conftest import make_account, sign_in

TODAY = utcnow().astimezone(local_tz()).date()


def setup_group(db, size=12):
    """A group meeting today's weekday, a leader with an account and ``size`` participants in all."""
    cell = cells.save_cell(db, {"name": "Família Souza", "meeting_weekday": TODAY.weekday(), "meeting_time": time(20, 0)})
    leader = make_account(db, "lider@exemplo.com", "Líder Souza", roles=[("cell_leader", "cell", cell.id)])
    cells.add_member(db, cell, people.get_person(db, leader.person_id))
    for i in range(size - 1):
        person = records.create(db, {"full_name": f"Participante Número {i:02d}"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
        cells.add_member(db, cell, person)
    db.flush()
    return cell, leader


def send(client, cell, held_on=TODAY, present=None, visitors=(), client_id=None, **extra):
    body = {"client_id": str(client_id or uuid.uuid4()), "held_on": held_on.isoformat(), "present": present or [], "visitors": list(visitors), **extra}
    return client.post(f"/api/v1/cells/{cell.public_id}/reports", json=body)


def test_twelve_people_and_one_visitor(client, db):
    cell, leader = setup_group(db)
    sign_in(client, db, leader)
    draft = client.get(f"/api/v1/cells/{cell.public_id}/report").json()
    assert draft["held_on"] == TODAY.isoformat() and draft["already_sent"] is False
    assert len(draft["people"]) == 12 and all(p["present"] for p in draft["people"])  # first report: everyone marked

    present = [p["id"] for p in draft["people"]]
    response = send(client, cell, present=present, visitors=[{"full_name": "Visitante Novo da Silva"}], offering_amount="52.50")
    assert response.json() == {"ok": True, "held_on": TODAY.isoformat(), "created": True, "present": 13}

    meeting = db.scalar(select(CellMeeting))
    assert meeting.visitors_count == 1 and str(meeting.offering_amount) == "52.50"
    assert len(presence.present_in(db, reports.CONTEXT, meeting.id)) == 13
    visitor = db.scalar(select(Person).where(Person.full_name == "Visitante Novo da Silva"))
    assert people.get_status(db, visitor).key == "visitante"
    assert db.scalar(select(RegistrationReview).where(RegistrationReview.person_id == visitor.id)).source == "mer_home_relatorio"
    assert cells.active_membership(db, cell, visitor.id).role == "visitante"
    titles = [e.title for e in records.timeline(db, visitor.id, include_pastoral=False)]
    assert titles[0] == f"Presença no MER HOME Família Souza de {TODAY:%d/%m/%Y}"


def test_sending_twice_after_a_connection_drop_stores_once(client, db):
    cell, leader = setup_group(db, size=3)
    sign_in(client, db, leader)
    present = [p["id"] for p in client.get(f"/api/v1/cells/{cell.public_id}/report").json()["people"]]
    client_id = uuid.uuid4()
    visitor = [{"full_name": "Visitante Repetido"}]
    assert send(client, cell, present=present, visitors=visitor, client_id=client_id).json()["created"] is True
    assert send(client, cell, present=present, visitors=visitor, client_id=client_id).json()["created"] is False
    assert len(db.scalars(select(Person).where(Person.full_name == "Visitante Repetido")).all()) == 1
    assert len(db.scalars(select(CellMeeting)).all()) == 1


def test_next_week_comes_pre_marked_and_a_correction_replaces_presences(client, db):
    cell, leader = setup_group(db, size=4)
    sign_in(client, db, leader)
    last_week = TODAY - timedelta(days=7)
    everyone = [p["id"] for p in client.get(f"/api/v1/cells/{cell.public_id}/report").json()["people"]]
    send(client, cell, held_on=last_week, present=everyone[:3])
    draft = client.get(f"/api/v1/cells/{cell.public_id}/report").json()
    assert [p["present"] for p in draft["people"]] == [True, True, True, False]
    send(client, cell, present=everyone[:2])
    # Correction of the same date: only who is marked now stays.
    send(client, cell, present=everyone[1:2])
    meeting = db.scalar(select(CellMeeting).where(CellMeeting.held_on == TODAY))
    assert len(presence.present_in(db, reports.CONTEXT, meeting.id)) == 1
    again = client.get(f"/api/v1/cells/{cell.public_id}/report").json()
    assert again["already_sent"] is True and [p["present"] for p in again["people"]] == [False, True, False, False]
    history = client.get(f"/api/v1/cells/{cell.public_id}/reports").json()
    assert [(h["held_on"], h["present"]) for h in history] == [(TODAY.isoformat(), 1), (last_week.isoformat(), 3)]


def test_visitor_phone_needs_their_consent(client, db):
    cell, leader = setup_group(db, size=2)
    sign_in(client, db, leader)
    refused = send(client, cell, visitors=[{"full_name": "Com Telefone", "phone": "11966665555"}])
    assert refused.json()["detail"]["code"] == "visitor_consent"
    assert send(client, cell, visitors=[{"full_name": "Com Telefone", "phone": "11966665555", "contact_consent": True}]).status_code == 200
    visitor = db.scalar(select(Person).where(Person.full_name == "Com Telefone"))
    assert visitor.phone == "11966665555" and "contato" in privacy.active_consents(db, visitor.id)


def test_report_validation(client, db):
    cell, leader = setup_group(db, size=2)
    stranger = records.create(db, {"full_name": "Não Participa"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    sign_in(client, db, leader)
    assert send(client, cell, present=[str(stranger.public_id)]).json()["detail"]["code"] == "not_member"
    assert send(client, cell, held_on=TODAY + timedelta(days=1)).json()["detail"]["code"] == "invalid_date"
    assert send(client, cell, held_on=TODAY - timedelta(days=90)).json()["detail"]["code"] == "invalid_date"
    assert send(client, cell, offering_amount="-1").json()["detail"]["code"] == "invalid_offering"
    assert send(client, cell, visitors=[{"full_name": "Jo"}]).json()["detail"]["code"] == "invalid_visitor"
    assert send(client, cell, visitors=[{"full_name": f"Visitante {i:02d}"} for i in range(31)]).status_code == 422


def test_suggested_date_is_the_last_meeting_day():
    cell = Cell(name="X", meeting_weekday=3)  # Thursday
    assert reports.suggested_date(cell, date(2026, 12, 3)) == date(2026, 12, 3)  # Thursday itself
    assert reports.suggested_date(cell, date(2026, 12, 6)) == date(2026, 12, 3)  # Sunday after
    assert reports.suggested_date(cell, date(2026, 12, 2)) == date(2026, 11, 26)  # Wednesday before


def test_who_sees_and_sends_reports(client, db):
    cell, leader = setup_group(db, size=2)
    other = cells.save_cell(db, {"name": "Outro Grupo", "meeting_weekday": 1, "meeting_time": time(20, 0)})
    db.flush()
    sign_in(client, db, leader)
    assert client.get(f"/api/v1/cells/{other.public_id}/report").status_code == 404
    assert send(client, other).status_code == 404
    send(client, cell)
    # Secretariat: reads the overview and history, does not send.
    secretary = make_account(db, "sec@exemplo.com", "Secretaria", roles=[("secretary", "church", None)])
    sign_in(client, db, secretary)
    overview = {o["name"]: o for o in client.get("/api/v1/cells/reports/overview").json()}
    assert overview["Família Souza"]["missing_last_week"] is False and overview["Família Souza"]["last_present"] == 0
    assert overview["Outro Grupo"]["missing_last_week"] is True and overview["Outro Grupo"]["last_report"] is None
    assert len(client.get(f"/api/v1/cells/{cell.public_id}/reports").json()) == 1
    assert client.get(f"/api/v1/cells/{cell.public_id}/report").status_code == 403
    # Treasury (note 5: aggregates only) gets no groups here; members get nothing.
    treasurer = make_account(db, "tes@exemplo.com", "Tesouraria", roles=[("treasurer", "church", None)])
    sign_in(client, db, treasurer)
    assert client.get("/api/v1/cells/reports/overview").json() == []
    member = make_account(db, "membro@exemplo.com", "Membro")
    sign_in(client, db, member)
    assert client.get("/api/v1/cells/reports/overview").status_code == 403
    assert client.get(f"/api/v1/cells/{cell.public_id}/reports").status_code == 403


def test_supervisor_reads_but_does_not_send(client, db):
    supervision = cells.save_supervision(db, {"name": "Supervisão A"})
    cell, _ = setup_group(db, size=2)
    cell.supervision_id = supervision.id
    db.flush()
    supervisor = make_account(db, "sup@exemplo.com", "Supervisora", roles=[("supervisor", "supervision", supervision.id)])
    sign_in(client, db, supervisor)
    assert [o["name"] for o in client.get("/api/v1/cells/reports/overview").json()] == ["Família Souza"]
    assert client.get(f"/api/v1/cells/{cell.public_id}/reports").status_code == 200
    assert send(client, cell).status_code == 403
