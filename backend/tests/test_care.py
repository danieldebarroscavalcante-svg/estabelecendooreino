"""Journey tracks, consolidation with escalation and absence alerts (M3: F1-13, F1-14, F1-23)."""

import uuid
from datetime import date, time, timedelta

import pytest
from sqlalchemy import select

from app.core.email import memory_sender
from app.core.errors import AppError
from app.core.time import utcnow
from app.modules.care import service as care
from app.modules.care.models import AbsenceAlert, FollowUpTask, JourneyEnrollment, JourneyStep, JourneyTrack
from app.modules.cells import service as cells
from app.modules.church import service as church
from app.modules.outbox import service as outbox
from app.modules.people import records, reviews
from app.modules.people import service as people
from app.modules.privacy import service as privacy
from app.modules.services import service as presence
from app.modules.services.models import Attendance, Service
from tests.conftest import make_account, sign_in


def visitor(db, name="Visitante Novo", source="visitante_site"):
    """Someone who left the contact through a visitor channel (site card, QR, map, report)."""
    person = reviews.create_visitor(db, full_name=name, phone="11977776666", email=None, source=source, title="Deixou o contato", details={}, ip=None)
    db.flush()
    return person


def pastor(client, db, email="pastor@exemplo.com"):
    account = make_account(db, email, "Pastor Teste", roles=[("pastor", "church", None)])
    sign_in(client, db, account)
    return account


def group_with_leader(db, email="lider@exemplo.com"):
    cell = cells.save_cell(db, {"name": "Família Souza", "meeting_weekday": 3, "meeting_time": time(20, 0)})
    leader = make_account(db, email, "Líder Souza", roles=[("cell_leader", "cell", cell.id)])
    cells.add_member(db, cell, people.get_person(db, leader.person_id))
    db.flush()
    return cell, leader


def present_in_service(db, person, name, when=None):
    site = church.primary_site(db)
    start = when or utcnow() - timedelta(days=1)
    service = Service(site_id=site.id, name=name, starts_at=start, ends_at=start + timedelta(hours=1), takes_attendance=True)
    db.add(service)
    db.flush()
    db.add(Attendance(person_id=person.id, context_type="service", context_id=service.id, source="qr", recorded_at=start))
    db.flush()


# --- tracks (F1-13) -------------------------------------------------------------------------


def test_conexao_track_is_seeded_and_editable(client, db):
    care.ensure_default_track(db)
    care.ensure_default_track(db)
    track = db.scalar(select(JourneyTrack))
    assert track.name == "Conexão" and track.is_default
    assert [s.name for s in care.steps(db, track.id)][:3] == ["Boas-vindas: primeiro contato", "Convite para o Café de domingo", "Participar de um MER HOME"]
    assert len(care.steps(db, track.id)) == 7
    pastor(client, db)
    tracks = client.get("/api/v1/care/tracks").json()
    assert tracks[0]["steps"][3]["completion_label"] == "Primeira presença no Estudo Bíblico"
    new = client.post("/api/v1/care/tracks", json={"name": "Liderança"}).json()
    client.post(f"/api/v1/care/tracks/{new['id']}/steps", json={"name": "Curso de líderes", "sla_hours": 720})
    added = client.post(f"/api/v1/care/tracks/{new['id']}/steps", json={"name": "Auxiliar num MER HOME", "completion": "celula"}).json()
    assert [s["name"] for s in added["steps"]] == ["Curso de líderes", "Auxiliar num MER HOME"]
    step_id = added["steps"][0]["id"]
    assert client.patch(f"/api/v1/care/steps/{step_id}", json={"completion": "inventado"}).status_code == 400
    assert client.patch(f"/api/v1/care/steps/{step_id}", json={"completion": "culto:Culto"}).json()["steps"][0]["completion"] == "culto:Culto"
    assert client.patch(f"/api/v1/care/tracks/{new['id']}", json={"is_default": True}).json()["is_default"] is True
    assert db.scalar(select(JourneyTrack).where(JourneyTrack.name == "Conexão")).is_default is False


def test_only_pastors_configure(client, db):
    care.ensure_default_track(db)
    secretary = make_account(db, "sec@exemplo.com", "Secretaria", roles=[("secretary", "church", None)])
    sign_in(client, db, secretary)
    assert client.get("/api/v1/care/tracks").status_code == 200
    assert client.post("/api/v1/care/tracks", json={"name": "X"}).status_code == 403
    assert client.put("/api/v1/care/settings", json={"absence_weeks": 4}).status_code == 403


# --- enrollment, consolidation and escalation (F1-14) ---------------------------------------


def test_new_visitor_gets_the_track_and_a_task_for_the_consolidator(client, db):
    care.ensure_default_track(db)
    consolidator = make_account(db, "cons@exemplo.com", "Consolidadora Ana")
    pastor(client, db)
    ana_id = str(people.get_person(db, consolidator.person_id).public_id)
    assert client.put("/api/v1/care/settings", json={"consolidators": [ana_id], "absence_weeks": 3}).json()["consolidators"][0]["name"] == "Consolidadora Ana"
    person = visitor(db)
    assert client.post("/api/v1/care/sweep").json()["enrolled"] >= 1
    task = db.scalar(select(FollowUpTask).where(FollowUpTask.person_id == person.id))
    assert task.assignee_person_id == consolidator.person_id and task.escalation_level == 0
    assert abs((task.due_at - task.created_at) - timedelta(hours=48)) < timedelta(minutes=1)
    email = next(m for m in memory_sender.sent if m.to == "cons@exemplo.com")
    assert email.subject == "Primeiro contato com Visitante"
    # A second sweep does not enroll again.
    assert care.sweep(db).enrolled == 0

    # The consolidator (a member without roles) sees and completes the task in two taps.
    sign_in(client, db, consolidator)
    mine = client.get("/api/v1/care/my").json()
    assert [t["person"]["name"] for t in mine["tasks"]] == ["Visitante Novo"] and mine["alerts"] == []
    task_id = mine["tasks"][0]["id"]
    assert client.post(f"/api/v1/care/tasks/{task_id}", json={"outcome": "nao_atendeu"}).json()["attempts"] == 1
    done = client.post(f"/api/v1/care/tasks/{task_id}", json={"outcome": "contato_feito"}).json()
    assert done["outcome_label"] == "Falei com a pessoa" and done["done_at"]
    enrollment = db.scalar(select(JourneyEnrollment).where(JourneyEnrollment.person_id == person.id))
    first = care.steps(db, enrollment.track_id)[0]
    assert first.id in care.done_steps(db, enrollment.id)
    assert client.post(f"/api/v1/care/tasks/{task_id}", json={"outcome": "contato_feito"}).status_code == 409


def test_task_escalates_to_leader_then_pastor(client, db):
    care.ensure_default_track(db)
    cell, leader = group_with_leader(db)
    the_pastor = make_account(db, "pastor@exemplo.com", "Pastor Teste", roles=[("pastor", "church", None)])
    person = visitor(db)
    cells.add_member(db, cell, person, "visitante")
    care.sweep(db)
    task = db.scalar(select(FollowUpTask).where(FollowUpTask.person_id == person.id))
    # No consolidator configured: the leader of the visitor's group starts with it.
    assert (task.escalation_level, task.assignee_person_id) == (1, leader.person_id)
    task.escalation_level = 0
    task.created_at = utcnow() - timedelta(hours=73)
    db.flush()
    assert care.escalate(db) == 1
    assert task.escalation_level == 1 and task.assignee_person_id == leader.person_id
    task.created_at = utcnow() - timedelta(days=5, minutes=1)
    db.flush()
    assert care.escalate(db) == 1
    outbox.commit(db)  # the worker's sweep commits through the outbox, which sends the e-mails
    assert task.escalation_level == 2 and task.assignee_person_id == the_pastor.person_id
    assert care.escalate(db) == 0
    titles = [e.title for e in records.timeline(db, person.id, include_pastoral=True)]
    assert "Primeiro contato atrasado: enviado ao pastor" in titles
    late_email = next(m for m in reversed(memory_sender.sent) if m.to == "pastor@exemplo.com")
    assert "(atrasado)" in late_email.subject


def test_without_consolidators_or_group_the_task_goes_to_a_pastor(db):
    care.ensure_default_track(db)
    the_pastor = make_account(db, "pastor@exemplo.com", "Pastor Teste", roles=[("pastor", "church", None)])
    person = visitor(db)
    care.sweep(db)
    task = db.scalar(select(FollowUpTask).where(FollowUpTask.person_id == person.id))
    assert (task.escalation_level, task.assignee_person_id) == (2, the_pastor.person_id)


def test_visitor_who_asks_not_to_be_contacted(client, db):
    care.ensure_default_track(db)
    pastor(client, db)
    person = visitor(db)
    privacy.set_consent(db, person_id=person.id, purpose="contato", granted=True, given_by_person_id=person.id, actor_account_id=None)
    care.sweep(db)
    task_id = client.get("/api/v1/care/tasks").json()[0]["id"]
    client.post(f"/api/v1/care/tasks/{task_id}", json={"outcome": "nao_quer_contato"})
    assert "contato" not in privacy.active_consents(db, person.id)
    assert db.scalar(select(JourneyEnrollment).where(JourneyEnrollment.person_id == person.id)).status == "encerrado"
    assert client.post(f"/api/v1/care/tasks/{task_id}", json={"outcome": "x"}).status_code == 409


def test_steps_complete_on_their_own(db):
    care.ensure_default_track(db)
    person = visitor(db)
    care.sweep(db)
    enrollment = db.scalar(select(JourneyEnrollment).where(JourneyEnrollment.person_id == person.id))
    by_completion = {s.completion: s for s in care.steps(db, enrollment.track_id)}
    present_in_service(db, person, "Estudo Bíblico")
    cell, _ = group_with_leader(db)
    cells.add_member(db, cell, person)
    from app.modules.cells.models import CellMeeting

    meeting = CellMeeting(cell_id=cell.id, held_on=date.today(), client_id=uuid.uuid4())
    db.add(meeting)
    db.flush()
    presence.set_presence(db, "cell_meeting", meeting.id, {person.id}, "relatorio", None)
    person.baptism_date = date(2026, 6, 1)
    people_status = people.status_by_key(db, "membro")
    person.status_id = people_status.id
    db.flush()
    assert care.auto_complete(db) == 4
    done = care.done_steps(db, enrollment.id)
    for key in ("celula", "culto:Estudo Bíblico", "batismo", "membresia"):
        assert by_completion[key].id in done and done[by_completion[key].id].automatic
    assert by_completion["manual"].id not in done


def test_completing_every_step_completes_the_track(db):
    care.ensure_default_track(db)
    person = visitor(db)
    track = db.scalar(select(JourneyTrack))
    enrollment = care.enroll(db, person, track)
    for step in care.steps(db, track.id):
        care.mark_step(db, enrollment, step, None)
    assert enrollment.status == "concluido"
    care.unmark_step(db, enrollment, care.steps(db, track.id)[-1])
    assert enrollment.status == "ativo"


def test_leader_sees_the_journey_of_their_group_and_marks_steps(client, db):
    care.ensure_default_track(db)
    cell, leader = group_with_leader(db)
    mine = visitor(db, "Visitante do Grupo")
    other = visitor(db, "Visitante de Fora")
    cells.add_member(db, cell, mine, "visitante")
    care.sweep(db)
    sign_in(client, db, leader)
    board = client.get("/api/v1/care/journey").json()
    names = [p["person"]["name"] for col in board["columns"] for p in col["people"]]
    assert names == ["Visitante do Grupo"]
    assert client.get(f"/api/v1/care/people/{other.public_id}/journey").status_code == 404
    journey = client.get(f"/api/v1/care/people/{mine.public_id}/journey").json()
    assert journey["can_edit"] is True and journey["enrollments"][0]["track"] == "Conexão"
    enrollment = journey["enrollments"][0]
    cafe = enrollment["steps"][1]
    assert client.post(f"/api/v1/care/enrollments/{enrollment['id']}/steps/{cafe['id']}").json() == {"ok": True}
    marked = client.get(f"/api/v1/care/people/{mine.public_id}/journey").json()["enrollments"][0]["steps"][1]
    assert marked["done_at"] is not None and marked["automatic"] is False
    assert client.delete(f"/api/v1/care/enrollments/{enrollment['id']}/steps/{cafe['id']}").json() == {"ok": True}
    # Tasks of the group's people show up for the leader.
    assert [t["person"]["name"] for t in client.get("/api/v1/care/tasks").json()] == ["Visitante do Grupo"]


def test_journey_board_flags_late_people(client, db):
    care.ensure_default_track(db)
    person = visitor(db)
    care.sweep(db)
    enrollment = db.scalar(select(JourneyEnrollment).where(JourneyEnrollment.person_id == person.id))
    enrollment.created_at = utcnow() - timedelta(hours=49)
    db.flush()
    pastor(client, db)
    board = client.get("/api/v1/care/journey").json()
    first = board["columns"][0]
    assert first["people"][0]["person"]["name"] == "Visitante Novo" and first["people"][0]["late"] is True
    other = client.post("/api/v1/care/tracks", json={"name": "Outra"}).json()
    assert client.post(f"/api/v1/care/people/{person.public_id}/enroll", json={"track_id": other["id"]}).status_code == 201


# --- absence alerts (F1-23) -----------------------------------------------------------------


def member_with_last_presence(db, days_ago, name="Membro Sumido", cell=None):
    person = records.create(db, {"full_name": name, "status_key": "membro"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    if cell is not None:
        cells.add_member(db, cell, person)
    present_in_service(db, person, "Culto", when=utcnow() - timedelta(days=days_ago))
    return person


def test_alert_after_three_weeks_goes_to_the_leader_and_closes_on_contact(client, db):
    cell, leader = group_with_leader(db)
    away = member_with_last_presence(db, 22, cell=cell)
    member_with_last_presence(db, 10, name="Membro Presente", cell=cell)
    records.create(db, {"full_name": "Membro Sem Presença Nenhuma", "status_key": "membro"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    assert care.check_absences(db) == (1, 0)
    assert care.check_absences(db) == (0, 0)
    alert = db.scalar(select(AbsenceAlert))
    assert alert.person_id == away.id and alert.weeks_absent == 3 and alert.cell_id == cell.id
    sign_in(client, db, leader)
    alerts = client.get("/api/v1/care/my").json()["alerts"]
    assert [(a["person"]["name"], a["cell"]) for a in alerts] == [("Membro Sumido", "Família Souza")]
    assert client.post(f"/api/v1/care/alerts/{alerts[0]['id']}", json={"outcome": "nao_atendeu"}).json()["status"] == "aberto"
    assert client.post(f"/api/v1/care/alerts/{alerts[0]['id']}", json={"outcome": "contato_feito"}).json()["status"] == "contatado"
    # The same absence does not open a second alert.
    assert care.check_absences(db) == (0, 0)
    assert client.get("/api/v1/care/alerts", params={"status": "fechado"}).json()[0]["outcome"] == "contato_feito"


def test_alert_closes_when_the_person_returns_and_weeks_are_configurable(client, db):
    away = member_with_last_presence(db, 15)
    assert care.check_absences(db) == (0, 0)
    care.save_settings(db, None, 2)
    assert care.check_absences(db) == (1, 0)
    present_in_service(db, away, "Culto", when=utcnow() - timedelta(hours=1))
    assert care.check_absences(db) == (0, 1)
    assert db.scalar(select(AbsenceAlert)).status == "voltou"
    with pytest.raises(AppError) as error:
        care.save_settings(db, None, 20)
    assert error.value.status_code == 400


def test_alert_without_group_is_for_pastors_only(client, db):
    member_with_last_presence(db, 30, name="Sem Grupo")
    care.check_absences(db)
    pastor(client, db)
    assert [a["person"]["name"] for a in client.get("/api/v1/care/alerts").json()] == ["Sem Grupo"]
    _, leader = group_with_leader(db)
    sign_in(client, db, leader)
    assert client.get("/api/v1/care/alerts").json() == []
    assert client.get("/api/v1/care/my").json()["alerts"] == []


def test_members_without_roles_see_only_their_own_tasks(client, db):
    member = make_account(db, "membro@exemplo.com", "Membro Comum")
    sign_in(client, db, member)
    assert client.get("/api/v1/care/my").json() == {"tasks": [], "alerts": []}
    assert client.get("/api/v1/care/tasks").status_code == 403
    assert client.get("/api/v1/care/alerts").status_code == 403
    care.ensure_default_track(db)
    person = visitor(db)
    care.sweep(db)
    task = db.scalar(select(FollowUpTask).where(FollowUpTask.person_id == person.id))
    assert client.post(f"/api/v1/care/tasks/{task.public_id}", json={"outcome": "contato_feito"}).status_code == 404


def test_step_model_has_no_orphans(db):
    care.ensure_default_track(db)
    assert db.scalar(select(JourneyStep).where(JourneyStep.track_id.is_(None))) is None


def test_members_registering_in_the_campaign_get_no_welcome_task(db):
    """Signups and people registered by the secretariat start as Visitante but are not new visitors."""
    care.ensure_default_track(db)
    staff_made = records.create(db, {"full_name": "Membro Antigo", "status_key": "visitante"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    reviews.enqueue(db, staff_made, "cadastro", "app")
    arrived = visitor(db, "Visitante de Verdade", source="mer_home")
    care.sweep(db)
    enrolled = set(db.scalars(select(JourneyEnrollment.person_id)))
    assert arrived.id in enrolled and staff_made.id not in enrolled
