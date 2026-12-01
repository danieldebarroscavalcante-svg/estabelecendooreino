"""Schedules: templates, conflicts, answers, swaps, unavailability and reminders (M4: F1-25, F1-26)."""

from datetime import time, timedelta

from sqlalchemy import select

from app.core.email import memory_sender
from app.core.time import local_tz, utcnow
from app.modules.church import service as church
from app.modules.identity.models import UserAccount
from app.modules.ministries import service as ministries
from app.modules.ministries.models import Ministry
from app.modules.outbox import service as outbox
from app.modules.people import service as people
from app.modules.schedules import service as schedules
from app.modules.services.models import Service, ServiceTemplate
from tests.conftest import make_account, sign_in


def account(db, email, name, roles=()):
    found = db.scalar(select(UserAccount).where(UserAccount.email == email))
    return found or make_account(db, email, name, roles=list(roles))


def pid(db, a):
    return str(people.get_person(db, a.person_id).public_id)


def ministry(db, name):
    ministries.ensure_ministries(db)
    return db.scalar(select(Ministry).where(Ministry.name == name))


def function(db, m, name):
    return next(f for f in ministries.functions(db, m.id) if f.name == name)


def make_service(db, days, name="Culto de Domingo", template=None, hours=2):
    starts = utcnow() + timedelta(days=days)
    service = Service(
        site_id=church.primary_site(db).id, name=name, starts_at=starts, ends_at=starts + timedelta(hours=hours), template_id=template.id if template else None
    )
    db.add(service)
    db.flush()
    return service


def louvor_team(db):
    """A Louvor leader and two singers (accounts, so they answer in the app)."""
    louvor = ministry(db, "LOUVOR MER")
    voz = function(db, louvor, "Voz")
    leader = account(db, "lider@exemplo.com", "Líder Louvor", [("ministry_leader", "ministry", louvor.id)])
    ana = account(db, "ana@exemplo.com", "Ana Voz")
    bia = account(db, "bia@exemplo.com", "Bia Voz")
    for a in (ana, bia):
        ministries.add_member(db, louvor, people.get_person(db, a.person_id), [voz.id], None)
    return louvor, voz, leader, ana, bia


def test_leader_builds_and_publishes_a_schedule(client, db):
    louvor, voz, leader, ana, bia = louvor_team(db)
    service = make_service(db, 5)
    sign_in(client, db, leader)
    board = client.get("/api/v1/schedules/board").json()
    assert board["ministry"]["name"] == "LOUVOR MER" and board["can_edit"] is True
    assert [m["name"] for m in board["ministries"]] == ["LOUVOR MER"]
    row = next(s for s in board["services"] if s["id"] == str(service.public_id))
    assert row["schedule"] is None

    detail = client.post("/api/v1/schedules", json={"ministry_id": str(louvor.public_id), "service_id": str(service.public_id)}).json()
    assert detail["status"] == "rascunho"
    sid = detail["id"]
    voz_id = str(voz.public_id)
    detail = client.patch(f"/api/v1/schedules/{sid}", json={"needs": [{"function_id": voz_id, "quantity": 2}]}).json()
    assert detail["needed"] == 2
    candidates = client.get(f"/api/v1/schedules/{sid}/candidates?function_id={voz_id}").json()
    assert [(c["name"], c["available"]) for c in candidates] == [("Ana Voz", True), ("Bia Voz", True)]
    client.post(f"/api/v1/schedules/{sid}/assignments", json={"person_id": pid(db, ana), "function_id": voz_id})
    assert client.post(f"/api/v1/schedules/{sid}/assignments", json={"person_id": pid(db, ana), "function_id": voz_id}).status_code == 409
    # Someone who does not serve in the ministry is refused.
    outsider = account(db, "fora@exemplo.com", "Fora do Louvor")
    refused = client.post(f"/api/v1/schedules/{sid}/assignments", json={"person_id": pid(db, outsider), "function_id": voz_id})
    assert refused.status_code == 409 and "Não serve" in refused.json()["detail"]["message"]

    # The draft is invisible to the volunteer and sends no e-mail.
    assert not [m for m in memory_sender.sent if m.to == "ana@exemplo.com"]
    sign_in(client, db, ana)
    assert client.get("/api/v1/me/schedules").json()["items"] == []

    sign_in(client, db, leader)
    published = client.post(f"/api/v1/schedules/{sid}/publish").json()
    assert published["status"] == "publicada" and published["notified"] == 1
    assert [m.subject for m in memory_sender.sent if m.to == "ana@exemplo.com"] == ["Você foi escalado(a)"]
    # Added after publishing: notified at once.
    client.post(f"/api/v1/schedules/{sid}/assignments", json={"person_id": pid(db, bia), "function_id": voz_id})
    outbox.commit(db)
    assert [m.subject for m in memory_sender.sent if m.to == "bia@exemplo.com"] == ["Você foi escalado(a)"]

    sign_in(client, db, ana)
    mine = client.get("/api/v1/me/schedules").json()["items"]
    assert [(i["ministry"], i["function"], i["status"]) for i in mine] == [("LOUVOR MER", "Voz", "pendente")]
    assert [t["name"] for t in mine[0]["team"]] == ["Bia Voz"]


def test_conflicts_with_another_ministry_and_unavailability(client, db):
    louvor, voz, leader, ana, bia = louvor_team(db)
    diaconia = ministry(db, "DIACONIA")
    recepcao = function(db, diaconia, "Recepção")
    ministries.add_member(db, diaconia, people.get_person(db, ana.person_id), [recepcao.id], None)
    service = make_service(db, 6)
    same_time = make_service(db, 6, name="Culto (outra sala)")
    reception = schedules.create_schedule(db, diaconia, same_time.id, False, None)
    schedules.assign(db, reception, people.get_person(db, ana.person_id), recepcao.id, None)

    sign_in(client, db, bia)
    client.post(
        "/api/v1/me/availability",
        json={
            "starts_on": str((service.starts_at.astimezone(local_tz()) - timedelta(days=1)).date()),
            "ends_on": str((service.starts_at.astimezone(local_tz()) + timedelta(days=1)).date()),
            "note": "Viagem",
        },
    )
    assert [b["note"] for b in client.get("/api/v1/me/schedules").json()["blocks"]] == ["Viagem"]

    sign_in(client, db, leader)
    sid = client.post("/api/v1/schedules", json={"ministry_id": str(louvor.public_id), "service_id": str(service.public_id)}).json()["id"]
    candidates = {c["name"]: c for c in client.get(f"/api/v1/schedules/{sid}/candidates?function_id={voz.public_id}").json()}
    assert candidates["Ana Voz"]["available"] is False and "DIACONIA (Recepção)" in candidates["Ana Voz"]["reasons"][0]
    assert candidates["Bia Voz"]["available"] is False and "Viagem" in candidates["Bia Voz"]["reasons"][0]
    assert client.post(f"/api/v1/schedules/{sid}/assignments", json={"person_id": pid(db, ana), "function_id": str(voz.public_id)}).status_code == 409

    # A service at another time has no conflict.
    later = make_service(db, 6 + 0.25)
    other = client.post("/api/v1/schedules", json={"ministry_id": str(louvor.public_id), "service_id": str(later.public_id)}).json()["id"]
    assert client.post(f"/api/v1/schedules/{other}/assignments", json={"person_id": pid(db, ana), "function_id": str(voz.public_id)}).status_code == 201


def test_volunteer_confirms_or_declines_and_the_leader_is_told(client, db):
    louvor, voz, leader, ana, bia = louvor_team(db)
    service = make_service(db, 4)
    schedule = schedules.create_schedule(db, louvor, service.id, False, None)
    a1 = schedules.assign(db, schedule, people.get_person(db, ana.person_id), voz.id, None)
    a2 = schedules.assign(db, schedule, people.get_person(db, bia.person_id), voz.id, None)
    schedules.publish(db, schedule)
    outbox.commit(db)

    sign_in(client, db, ana)
    assert client.post(f"/api/v1/me/schedules/{a1.public_id}/respond", json={"action": "confirmar"}).json()["status"] == "confirmado"
    # Nobody answers for someone else.
    assert client.post(f"/api/v1/me/schedules/{a2.public_id}/respond", json={"action": "confirmar"}).status_code == 404
    sign_in(client, db, bia)
    assert (
        client.post(f"/api/v1/me/schedules/{a2.public_id}/respond", json={"action": "recusar", "reason": "Plantão no trabalho"}).json()["status"] == "recusado"
    )
    assert [m.subject for m in memory_sender.sent if m.to == "lider@exemplo.com"] == ["Escala recusada"]

    sign_in(client, db, leader)
    detail = client.get(f"/api/v1/schedules/{schedule.public_id}").json()
    assert (detail["confirmed"], detail["declined"], detail["filled"]) == (1, 1, 1)
    voz_slot = next(s for s in detail["slots"] if s["function"]["name"] == "Voz")
    assert [a["decline_reason"] for a in voz_slot["assignments"] if a["status"] == "recusado"] == ["Plantão no trabalho"]
    # After declining, Bia can be scheduled again (the declined row stays as history).
    assert (
        client.post(f"/api/v1/schedules/{schedule.public_id}/assignments", json={"person_id": pid(db, bia), "function_id": str(voz.public_id)}).status_code
        == 201
    )


def test_swap_needs_the_colleague_and_the_leader(client, db):
    louvor, voz, leader, ana, bia = louvor_team(db)
    service = make_service(db, 3)
    schedule = schedules.create_schedule(db, louvor, service.id, False, None)
    a1 = schedules.assign(db, schedule, people.get_person(db, ana.person_id), voz.id, None)
    schedules.publish(db, schedule)
    outbox.commit(db)

    sign_in(client, db, ana)
    assert [c["name"] for c in client.get(f"/api/v1/me/schedules/{a1.public_id}/swap-candidates").json()] == ["Bia Voz"]
    swap = client.post(f"/api/v1/me/schedules/{a1.public_id}/swap", json={"colleague_id": pid(db, bia)}).json()
    assert swap["status"] == "aguardando_colega"
    assert client.post(f"/api/v1/me/schedules/{a1.public_id}/swap", json={"colleague_id": pid(db, bia)}).status_code == 409
    # Ana cannot answer for Bia.
    assert client.post(f"/api/v1/me/swaps/{swap['id']}/answer", json={"accept": True}).status_code == 404

    sign_in(client, db, bia)
    assert [r["from"] for r in client.get("/api/v1/me/schedules").json()["swap_requests"]] == ["Ana Voz"]
    assert client.post(f"/api/v1/me/swaps/{swap['id']}/answer", json={"accept": True}).json()["status"] == "aguardando_lider"
    assert "Troca de escala para aprovar" in [m.subject for m in memory_sender.sent if m.to == "lider@exemplo.com"]

    sign_in(client, db, leader)
    pending = client.get("/api/v1/schedules/swaps").json()
    assert [(p["from"]["name"], p["to"]["name"]) for p in pending] == [("Ana Voz", "Bia Voz")]
    assert client.post(f"/api/v1/schedules/swaps/{swap['id']}/decision", json={"approve": True}).json()["status"] == "aprovada"
    voz_slot = next(s for s in client.get(f"/api/v1/schedules/{schedule.public_id}").json()["slots"] if s["function"]["name"] == "Voz")
    assert sorted((a["person"]["name"], a["status"]) for a in voz_slot["assignments"]) == [("Ana Voz", "trocado"), ("Bia Voz", "confirmado")]

    sign_in(client, db, ana)
    assert client.get("/api/v1/me/schedules").json()["items"] == []
    sign_in(client, db, bia)
    assert [i["status"] for i in client.get("/api/v1/me/schedules").json()["items"]] == ["confirmado"]


def test_template_fills_needs_and_copy_previous_keeps_the_team(client, db):
    louvor, voz, leader, ana, _bia = louvor_team(db)
    site = church.primary_site(db)
    template = ServiceTemplate(site_id=site.id, name="Culto de Domingo", weekday=6, start_time=time(18, 0))
    db.add(template)
    db.flush()
    first = make_service(db, 2, template=template)
    second = make_service(db, 9, template=template)
    sign_in(client, db, leader)
    templates = client.get(f"/api/v1/schedules/templates?ministry_id={louvor.public_id}").json()
    row = next(t for t in templates if t["service_template"]["id"] == str(template.public_id))
    assert {n["function"]["name"]: n["quantity"] for n in row["needs"]} == {"Instrumentos": 0, "Som": 0, "Voz": 0}
    client.put(
        "/api/v1/schedules/templates",
        json={
            "ministry_id": str(louvor.public_id),
            "service_template_id": str(template.public_id),
            "needs": [{"function_id": str(voz.public_id), "quantity": 3}],
        },
    )
    s1 = client.post("/api/v1/schedules", json={"ministry_id": str(louvor.public_id), "service_id": str(first.public_id)}).json()
    assert s1["needed"] == 3
    client.post(f"/api/v1/schedules/{s1['id']}/assignments", json={"person_id": pid(db, ana), "function_id": str(voz.public_id)})
    s2 = client.post("/api/v1/schedules", json={"ministry_id": str(louvor.public_id), "service_id": str(second.public_id), "copy_previous": True}).json()
    voz_slot = next(s for s in s2["slots"] if s["function"]["name"] == "Voz")
    assert [(a["person"]["name"], a["status"]) for a in voz_slot["assignments"]] == [("Ana Voz", "pendente")]


def test_reminder_goes_once_about_a_day_before(db):
    louvor, voz, _leader, ana, _bia = louvor_team(db)
    tomorrow = make_service(db, 0.75)
    next_week = make_service(db, 7)
    for service in (tomorrow, next_week):
        schedule = schedules.create_schedule(db, louvor, service.id, False, None)
        schedules.assign(db, schedule, people.get_person(db, ana.person_id), voz.id, None)
        schedules.publish(db, schedule)
    outbox.commit(db)
    memory_sender.sent.clear()
    outbox.set_dispatch_hook(lambda session, ids: outbox.process_ids(session, ids))
    try:
        assert schedules.send_reminders(db) == 1
        assert schedules.send_reminders(db) == 0
        outbox.commit(db)
    finally:
        outbox.set_dispatch_hook(None)
    reminders = [m for m in memory_sender.sent if m.subject == "Lembrete de escala"]
    assert len(reminders) == 1 and "Você ainda não confirmou." in reminders[0].text


def test_reach_of_the_schedules(client, db):
    _louvor, _voz, leader, _ana, _bia = louvor_team(db)
    diaconia = ministry(db, "DIACONIA")
    service = make_service(db, 5)
    other = schedules.create_schedule(db, diaconia, service.id, False, None)
    sign_in(client, db, leader)
    # The leader of the Louvor does not reach the Diaconia.
    assert client.get(f"/api/v1/schedules/{other.public_id}").status_code == 404
    assert client.post("/api/v1/schedules", json={"ministry_id": str(diaconia.public_id), "service_id": str(service.public_id)}).status_code == 404

    secretary = account(db, "sec@exemplo.com", "Secretaria", [("secretary", "church", None)])
    sign_in(client, db, secretary)
    assert client.get(f"/api/v1/schedules/{other.public_id}").json()["can_edit"] is False
    assert client.post("/api/v1/schedules", json={"ministry_id": str(diaconia.public_id), "service_id": str(service.public_id)}).status_code == 403

    # A volunteer's own grant (note 6) does not open the panel.
    volunteer = account(db, "vol@exemplo.com", "Voluntário", [("volunteer", "church", None)])
    sign_in(client, db, volunteer)
    assert client.get("/api/v1/schedules/board").json()["ministries"] == []
    assert client.get(f"/api/v1/schedules/{other.public_id}").status_code == 404
