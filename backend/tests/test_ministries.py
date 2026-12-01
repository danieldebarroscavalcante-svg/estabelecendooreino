"""Ministries, functions, members and leaders (M4: F1-24)."""

from datetime import timedelta

from sqlalchemy import select

from app.core.time import utcnow
from app.modules.care import service as care
from app.modules.care.models import JourneyEnrollment
from app.modules.church import service as church
from app.modules.identity.models import UserAccount
from app.modules.ministries import service as ministries
from app.modules.ministries.models import Ministry
from app.modules.people import records, reviews
from app.modules.people import service as people
from app.modules.services.models import Attendance, Service
from tests.conftest import make_account, sign_in


def account(db, email, name, roles=()):
    found = db.scalar(select(UserAccount).where(UserAccount.email == email))
    return found or make_account(db, email, name, roles=list(roles))


def secretary(client, db):
    a = account(db, "sec@exemplo.com", "Secretaria", [("secretary", "church", None)])
    sign_in(client, db, a)
    return a


def ministry_id(client, name):
    return next(m["id"] for m in client.get("/api/v1/ministries").json()["items"] if m["name"] == name)


def pid(db, a):
    return str(people.get_person(db, a.person_id).public_id)


def test_the_six_ministries_are_seeded_with_the_functions_we_know(client, db):
    ministries.ensure_ministries(db)
    ministries.ensure_ministries(db)
    secretary(client, db)
    data = client.get("/api/v1/ministries").json()
    assert data["can_manage"] is True
    by_name = {m["name"]: m for m in data["items"]}
    assert set(by_name) == {"MER KIDS", "SERMÃO", "JOVENS CONECTADOS", "MER TEENS", "DIACONIA", "LOUVOR MER"}
    assert [f["name"] for f in by_name["LOUVOR MER"]["functions"]] == ["Instrumentos", "Som", "Voz"]
    assert [f["name"] for f in by_name["DIACONIA"]["functions"]] == ["Check-in", "Recepção"]
    assert by_name["MER KIDS"]["functions"] == []


def test_functions_members_and_departments(client, db):
    ministries.ensure_ministries(db)
    secretary(client, db)
    louvor = ministry_id(client, "LOUVOR MER")
    guitarra = client.post(f"/api/v1/ministries/{louvor}/functions", json={"name": "Guitarra"}).json()
    assert client.post(f"/api/v1/ministries/{louvor}/functions", json={"name": "Guitarra"}).status_code == 409
    voz = next(f["id"] for f in client.get(f"/api/v1/ministries/{louvor}").json()["functions"] if f["name"] == "Voz")
    ana = records.create(db, {"full_name": "Ana Cantora"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    assert client.post(f"/api/v1/ministries/{louvor}/members", json={"person_id": str(ana.public_id), "function_ids": [voz, guitarra["id"]]}).status_code == 201
    assert client.post(f"/api/v1/ministries/{louvor}/members", json={"person_id": str(ana.public_id)}).status_code == 409
    member = client.get(f"/api/v1/ministries/{louvor}").json()["members"][0]
    assert member["name"] == "Ana Cantora" and [f["name"] for f in member["functions"]] == ["Guitarra", "Voz"]
    client.put(f"/api/v1/ministries/{louvor}/members/{ana.public_id}", json={"function_ids": [voz]})
    assert [f["name"] for f in client.get(f"/api/v1/ministries/{louvor}").json()["members"][0]["functions"]] == ["Voz"]
    diaconia = ministry_id(client, "DIACONIA")
    recepcao = client.get(f"/api/v1/ministries/{diaconia}").json()["functions"][0]["id"]
    # A function of another ministry is refused.
    assert client.put(f"/api/v1/ministries/{louvor}/members/{ana.public_id}", json={"function_ids": [recepcao]}).status_code == 404
    assert client.patch(f"/api/v1/ministries/{louvor}/functions/{guitarra['id']}", json={"is_active": False}).json()["is_active"] is False

    dept = client.post("/api/v1/ministries", json={"name": "Coral", "parent_id": louvor}).json()
    assert dept["kind"] == "departamento" and dept["parent"]["name"] == "LOUVOR MER"
    assert client.post("/api/v1/ministries", json={"name": "Sub do Coral", "parent_id": dept["id"]}).status_code == 400
    assert [d["name"] for d in client.get(f"/api/v1/ministries/{louvor}").json()["departments"]] == ["Coral"]

    titles = [e.title for e in records.timeline(db, ana.id, include_pastoral=False)]
    assert titles[0] == "Começou a servir no LOUVOR MER"
    assert client.delete(f"/api/v1/ministries/{louvor}/members/{ana.public_id}").status_code == 200
    assert client.delete(f"/api/v1/ministries/{louvor}/members/{ana.public_id}").status_code == 404


def test_ministry_leader_reaches_only_their_ministry_and_its_people(client, db):
    ministries.ensure_ministries(db)
    secretary(client, db)
    louvor = ministry_id(client, "LOUVOR MER")
    diaconia = ministry_id(client, "DIACONIA")
    leader = account(db, "lider@exemplo.com", "Líder do Louvor")
    assert client.post(f"/api/v1/ministries/{louvor}/leaders", json={"person_id": pid(db, leader)}).status_code == 201
    singer = records.create(db, {"full_name": "Cantor Fiel"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    outsider = records.create(db, {"full_name": "Diácono Fiel"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    client.post(f"/api/v1/ministries/{louvor}/members", json={"person_id": str(singer.public_id)})
    client.post(f"/api/v1/ministries/{diaconia}/members", json={"person_id": str(outsider.public_id)})
    assert client.get(f"/api/v1/ministries/{louvor}").json()["leaders"] == ["Líder do Louvor"]

    sign_in(client, db, leader)
    assert [m["name"] for m in client.get("/api/v1/ministries").json()["items"]] == ["LOUVOR MER"]
    assert client.get(f"/api/v1/ministries/{diaconia}").status_code == 404
    detail = client.get(f"/api/v1/ministries/{louvor}").json()
    assert detail["can_edit"] is True and detail["can_manage"] is False
    assert client.post(f"/api/v1/ministries/{louvor}/functions", json={"name": "Teclado"}).status_code == 201
    assert client.patch(f"/api/v1/ministries/{louvor}", json={"is_active": False}).status_code == 403
    assert client.post("/api/v1/ministries", json={"name": "Novo"}).status_code == 403
    # people.read V·m: the leader reads the members of the ministry, nobody else.
    names = [p["full_name"] for p in client.get("/api/v1/people").json()["items"]]
    assert names == ["Cantor Fiel", "Líder do Louvor"]
    assert client.get(f"/api/v1/people/{outsider.public_id}").status_code == 404

    secretary(client, db)
    assert client.delete(f"/api/v1/ministries/{louvor}/leaders/{pid(db, leader)}").status_code == 200
    assert client.get(f"/api/v1/ministries/{louvor}").json()["leaders"] == []


def test_member_sees_own_ministries_without_the_member_list(client, db):
    ministries.ensure_ministries(db)
    secretary(client, db)
    louvor = ministry_id(client, "LOUVOR MER")
    voz = client.get(f"/api/v1/ministries/{louvor}").json()["functions"][2]["id"]
    member = account(db, "membro@exemplo.com", "Membro Cantor")
    client.post(f"/api/v1/ministries/{louvor}/members", json={"person_id": pid(db, member), "function_ids": [voz]})
    sign_in(client, db, member)
    mine = client.get("/api/v1/me/ministries").json()
    assert [(m["name"], m["my_functions"]) for m in mine] == [("LOUVOR MER", ["Voz"])]
    assert [m["name"] for m in client.get("/api/v1/ministries").json()["items"]] == ["LOUVOR MER"]
    assert client.get(f"/api/v1/ministries/{louvor}").json()["members"] is None
    assert client.post(f"/api/v1/ministries/{louvor}/members", json={"person_id": pid(db, member)}).status_code == 403


def test_leader_needs_an_account(client, db):
    ministries.ensure_ministries(db)
    secretary(client, db)
    louvor = ministry_id(client, "LOUVOR MER")
    no_account = records.create(db, {"full_name": "Sem Conta"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    assert client.post(f"/api/v1/ministries/{louvor}/leaders", json={"person_id": str(no_account.public_id)}).json()["detail"]["code"] == "no_account"
    assert client.delete(f"/api/v1/ministries/{louvor}/leaders/{no_account.public_id}").status_code == 404


def test_joining_a_ministry_completes_the_journey_step(db):
    care.ensure_default_track(db)
    ministries.ensure_ministries(db)
    person = reviews.create_visitor(
        db, full_name="Visitante Que Serve", phone="11977776666", email=None, source="visitante_site", title="Contato", details={}, ip=None
    )
    care.sweep(db)
    louvor = db.scalar(select(Ministry).where(Ministry.name == "LOUVOR MER"))
    ministries.add_member(db, louvor, person, [], None)
    care.auto_complete(db)
    enrollment = db.scalar(select(JourneyEnrollment).where(JourneyEnrollment.person_id == person.id))
    step = next(s for s in care.steps(db, enrollment.track_id) if s.completion == "ministerio")
    assert step.name == "Servir num ministério" and step.id in care.done_steps(db, enrollment.id)


def test_ministry_leader_sees_absence_alerts_of_their_ministry(client, db):
    ministries.ensure_ministries(db)
    louvor = db.scalar(select(Ministry).where(Ministry.name == "LOUVOR MER"))
    leader = make_account(db, "lider@exemplo.com", "Líder do Louvor", roles=[("ministry_leader", "ministry", louvor.id)])
    away = records.create(db, {"full_name": "Músico Sumido", "status_key": "membro"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    ministries.add_member(db, louvor, away, [], None)
    site = church.primary_site(db)
    when = utcnow() - timedelta(days=30)
    service = Service(site_id=site.id, name="Culto", starts_at=when, ends_at=when + timedelta(hours=2), takes_attendance=True)
    db.add(service)
    db.flush()
    db.add(Attendance(person_id=away.id, context_type="service", context_id=service.id, source="qr", recorded_at=when))
    db.flush()
    care.check_absences(db)
    sign_in(client, db, leader)
    assert [a["person"]["name"] for a in client.get("/api/v1/care/alerts").json()] == ["Músico Sumido"]
