"""MER HOME groups, hierarchy, reach, public map and join requests (M3: F1-20, F1-22)."""

from decimal import Decimal

from sqlalchemy import select

from app.core import ratelimit
from app.core.email import memory_sender
from app.modules.cells import service as cells
from app.modules.cells.models import Cell, CellJoinRequest
from app.modules.identity.models import UserAccount
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import Person, RegistrationReview
from tests.conftest import make_account, sign_in

HOST = {"latitude": -23.541234, "longitude": -46.401987}


def account(db, email, name, roles=()):
    found = db.scalar(select(UserAccount).where(UserAccount.email == email))
    return found or make_account(db, email, name, roles=list(roles))


def pastor(client, db):
    a = account(db, "pastor@exemplo.com", "Pastor Teste", [("pastor", "church", None)])
    sign_in(client, db, a)
    return a


def new_cell(client, name="MER HOME Guaianases", **fields):
    body = {
        "name": name,
        "meeting_weekday": 3,
        "meeting_time": "20:00",
        "street": "Rua da Paz",
        "number": "10",
        "district": "Guaianases",
        "city": "São Paulo",
        **fields,
    }
    response = client.post("/api/v1/cells", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def person_id(db, a):
    return str(people.get_person(db, a.person_id).public_id)


def leader_of(client, db, cell, email="lider@exemplo.com", name="Líder Silva"):
    leader = account(db, email, name)
    pastor(client, db)
    assert client.post(f"/api/v1/cells/{cell['id']}/leaders", json={"person_id": person_id(db, leader)}).status_code == 201
    return leader


# --- groups and hierarchy -------------------------------------------------------------------


def test_pastor_builds_the_hierarchy_and_groups(client, db):
    pastor(client, db)
    meta = client.get("/api/v1/cells/meta").json()
    assert meta["label"] == "MER HOME" and meta["networks"] == [] and meta["can_manage"] is True
    network = client.post("/api/v1/cells/networks", json={"name": "Rede Leste"}).json()
    supervision = client.post("/api/v1/cells/supervisions", json={"name": "Supervisão Guaianases", "network_id": network["id"]}).json()
    cell = new_cell(client, supervision_id=supervision["id"], location=HOST)
    assert cell["meeting"] == "Quinta, 20h"
    assert cell["supervision"]["name"] == "Supervisão Guaianases" and cell["network"]["name"] == "Rede Leste"
    child = new_cell(client, name="MER HOME Lajeado", parent_cell_id=cell["id"])
    assert client.get(f"/api/v1/cells/{child['id']}").json()["parent_cell"]["name"] == "MER HOME Guaianases"
    assert client.post("/api/v1/cells", json={"name": "Sem horário"}).status_code == 400
    assert client.post("/api/v1/cells", json={"name": "X", "meeting_weekday": 1, "meeting_time": "20:00", "cep": "123"}).status_code == 400
    assert client.post("/api/v1/cells/supervisions", json={"name": "Órfã", "network_id": "00000000-0000-0000-0000-000000000000"}).status_code == 400
    assert client.patch(f"/api/v1/cells/networks/{network['id']}", json={"name": "Rede Leste 1"}).json()["name"] == "Rede Leste 1"
    assert client.patch(f"/api/v1/cells/supervisions/{supervision['id']}", json={"is_active": False}).status_code == 200


def test_public_map_shows_only_an_approximate_point(client, db):
    pastor(client, db)
    cell = new_cell(client, location=HOST)
    new_cell(client, name="Pausado", status="pausada", location=HOST)
    new_cell(client, name="Fechado", accepts_visitors=False)
    client.cookies.clear()
    data = client.get("/api/v1/public/cells").json()
    assert data["label"] == "MER HOME"
    assert [i["name"] for i in data["items"]] == ["MER HOME Guaianases"]
    item = data["items"][0]
    assert set(item) == {"id", "name", "meeting", "district", "latitude", "longitude"}
    assert (item["latitude"], item["longitude"]) != (HOST["latitude"], HOST["longitude"])
    assert Decimal(str(item["latitude"])) % cells.PUBLIC_GRID == 0
    assert abs(item["latitude"] - HOST["latitude"]) < 0.0011 and abs(item["longitude"] - HOST["longitude"]) < 0.0011
    assert "Rua da Paz" not in str(data)
    assert cell["has_location"] is True


def test_visitor_sees_only_the_public_map(client, db):
    pastor(client, db)
    cell = new_cell(client)
    visitor = account(db, "visitante@exemplo.com", "Visitante")
    people.get_person(db, visitor.person_id).status_id = people.status_by_key(db, "visitante").id
    db.flush()
    sign_in(client, db, visitor)
    assert client.get("/api/v1/cells").json() == []
    assert client.get(f"/api/v1/cells/{cell['id']}").status_code == 404


# --- leaders and supervisors ----------------------------------------------------------------


def test_leader_needs_an_account_and_reaches_only_their_group(client, db):
    pastor(client, db)
    mine = new_cell(client)
    other = new_cell(client, name="Outro grupo")
    no_account = records.create(db, {"full_name": "Sem Conta Nenhuma"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    assert client.post(f"/api/v1/cells/{mine['id']}/leaders", json={"person_id": str(no_account.public_id)}).json()["detail"]["code"] == "no_account"
    leader = leader_of(client, db, mine)
    assert client.get(f"/api/v1/cells/{mine['id']}").json()["leaders"] == ["Líder Silva"]

    sign_in(client, db, leader)
    assert [c["name"] for c in client.get("/api/v1/cells").json()] == ["MER HOME Guaianases"]
    assert client.get(f"/api/v1/cells/{other['id']}").status_code == 404
    # The leader edits day, time and the map point, but not the status or hierarchy.
    updated = client.patch(f"/api/v1/cells/{mine['id']}", json={"meeting_time": "19:30", "location": HOST}).json()
    assert updated["meeting"] == "Quinta, 19h30" and updated["location"] == HOST
    assert client.patch(f"/api/v1/cells/{mine['id']}", json={"status": "pausada"}).status_code == 403
    assert client.patch(f"/api/v1/cells/{other['id']}", json={"name": "Invadido"}).status_code == 404
    assert client.post("/api/v1/cells", json={"name": "Novo", "meeting_weekday": 1, "meeting_time": "20:00"}).status_code == 403
    assert client.post(f"/api/v1/cells/{mine['id']}/leaders", json={"person_id": person_id(db, leader)}).status_code == 403


def test_leader_manages_participants_and_reads_only_their_people(client, db):
    pastor(client, db)
    cell = new_cell(client)
    leader = leader_of(client, db, cell)
    maria = records.create(db, {"full_name": "Maria Participante", "phone": "11911112222"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    stranger = records.create(db, {"full_name": "Maria Desconhecida"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    sign_in(client, db, leader)
    found = client.get(f"/api/v1/cells/{cell['id']}/candidates", params={"q": "maria"}).json()
    assert {f["name"] for f in found} == {"Maria Participante", "Maria Desconhecida"} and set(found[0]) == {"id", "name", "member"}
    assert client.post(f"/api/v1/cells/{cell['id']}/members", json={"person_id": str(maria.public_id), "role": "anfitriao"}).status_code == 201
    assert client.post(f"/api/v1/cells/{cell['id']}/members", json={"person_id": str(maria.public_id)}).status_code == 409
    detail = client.get(f"/api/v1/cells/{cell['id']}").json()
    assert {m["name"]: m["role_label"] for m in detail["members"]} == {"Líder Silva": "Participante", "Maria Participante": "Anfitrião"}

    # people.read V·c: the leader reads the people of the group, nobody else.
    names = [p["full_name"] for p in client.get("/api/v1/people").json()["items"]]
    assert names == ["Líder Silva", "Maria Participante"]
    assert client.get(f"/api/v1/people/{maria.public_id}").status_code == 200
    assert client.get(f"/api/v1/people/{stranger.public_id}").status_code == 404
    assert client.get(f"/api/v1/people/{maria.public_id}/timeline").json()[0]["title"] == "Entrou no MER HOME MER HOME Guaianases"

    assert client.delete(f"/api/v1/cells/{cell['id']}/members/{maria.public_id}").status_code == 200
    assert client.get(f"/api/v1/people/{maria.public_id}").status_code == 404
    assert client.delete(f"/api/v1/cells/{cell['id']}/members/{maria.public_id}").status_code == 404


def test_supervisor_reaches_the_groups_of_the_supervision_or_network(client, db):
    pastor(client, db)
    network = client.post("/api/v1/cells/networks", json={"name": "Rede Leste"}).json()
    sup_a = client.post("/api/v1/cells/supervisions", json={"name": "Supervisão A", "network_id": network["id"]}).json()
    sup_b = client.post("/api/v1/cells/supervisions", json={"name": "Supervisão B"}).json()
    new_cell(client, name="Grupo A", supervision_id=sup_a["id"])
    new_cell(client, name="Grupo B", supervision_id=sup_b["id"])
    sup_db = db.scalar(select(Cell).where(Cell.name == "Grupo A")).supervision_id
    net_id = cells.networks(db)[0].id
    by_supervision = make_account(db, "sup@exemplo.com", "Supervisora", roles=[("supervisor", "supervision", sup_db)])
    sign_in(client, db, by_supervision)
    assert [c["name"] for c in client.get("/api/v1/cells").json()] == ["Grupo A"]
    by_network = make_account(db, "rede@exemplo.com", "Supervisor de Rede", roles=[("supervisor", "network", net_id)])
    sign_in(client, db, by_network)
    assert [c["name"] for c in client.get("/api/v1/cells").json()] == ["Grupo A"]


def test_removing_a_leader_revokes_the_role(client, db):
    pastor(client, db)
    cell = new_cell(client)
    leader = leader_of(client, db, cell)
    assert client.delete(f"/api/v1/cells/{cell['id']}/leaders/{person_id(db, leader)}").status_code == 200
    assert client.get(f"/api/v1/cells/{cell['id']}").json()["leaders"] == []
    assert client.delete(f"/api/v1/cells/{cell['id']}/leaders/{person_id(db, leader)}").status_code == 404
    sign_in(client, db, leader)
    assert client.get("/api/v1/cells").json() == [] or client.get("/api/v1/cells").json()[0]["name"] == "MER HOME Guaianases"


def test_participant_sees_their_group_with_the_address_but_not_the_others(client, db):
    pastor(client, db)
    cell = new_cell(client, description="Louvor e estudo")
    member = account(db, "membro@exemplo.com", "Membro Comum")
    client.post(f"/api/v1/cells/{cell['id']}/members", json={"person_id": person_id(db, member)})
    sign_in(client, db, member)
    mine = client.get("/api/v1/me/cells").json()
    assert mine["items"][0]["address"] == "Rua da Paz, 10 · Guaianases · São Paulo"
    assert client.get(f"/api/v1/cells/{cell['id']}").json()["members"] is None
    assert client.post("/api/v1/cells", json={"name": "X"}).status_code == 403


# --- join requests (F1-22) ------------------------------------------------------------------


def test_visitor_asks_from_the_map_and_gets_the_address_after_acceptance(client, db):
    pastor(client, db)
    cell = new_cell(client, location=HOST)
    leader = leader_of(client, db, cell)
    client.cookies.clear()
    body = {"full_name": "Paula Visitante", "phone": "11988887777", "email": "paula@exemplo.com", "message": "Moro perto", "contact_consent": True}
    assert client.post(f"/api/v1/public/cells/{cell['id']}/join", json=body).status_code == 202
    paula = db.scalar(select(Person).where(Person.full_name == "Paula Visitante"))
    review = db.scalar(select(RegistrationReview).where(RegistrationReview.person_id == paula.id))
    assert (review.kind, review.source) == ("visitante", "mer_home")
    # No e-mail with the address before the leader accepts.
    assert not [m for m in memory_sender.sent if m.to == "paula@exemplo.com"]

    sign_in(client, db, leader)
    requests = client.get("/api/v1/cells/requests").json()
    assert [(r["name"], r["message"], r["phone"]) for r in requests] == [("Paula Visitante", "Moro perto", "11988887777")]
    accepted = client.post(f"/api/v1/cells/requests/{requests[0]['id']}/accept").json()
    assert accepted["address"] == "Rua da Paz, 10 · Guaianases · São Paulo"
    email = next(m for m in memory_sender.sent if m.to == "paula@exemplo.com")
    assert "Rua da Paz, 10" in email.text and "quinta, às 20h" in email.text
    assert paula.id in {row.person.id for row in cells.members(db, db.scalar(select(Cell)))}
    assert client.post(f"/api/v1/cells/requests/{requests[0]['id']}/accept").status_code == 409


def test_leader_forwards_or_declines_requests(client, db):
    pastor(client, db)
    first = new_cell(client)
    second = new_cell(client, name="Mais perto")
    leader = leader_of(client, db, first)
    member = account(db, "membro@exemplo.com", "Membro Interessado")
    sign_in(client, db, member)
    assert client.post(f"/api/v1/cells/{first['id']}/join", json={"message": "Oi"}).status_code == 201
    assert client.post(f"/api/v1/cells/{first['id']}/join", json={}).status_code == 201  # same pending request
    assert len(db.scalars(select(CellJoinRequest)).all()) == 1
    sign_in(client, db, leader)
    request_id = client.get("/api/v1/cells/requests").json()[0]["id"]
    assert client.post(f"/api/v1/cells/requests/{request_id}/forward", json={"cell_id": first["id"]}).status_code == 400
    assert client.post(f"/api/v1/cells/requests/{request_id}/forward", json={"cell_id": second["id"]}).json() == {"ok": True}
    # The new request belongs to the other group, out of this leader's reach.
    assert client.get("/api/v1/cells/requests").json() == []
    pastor(client, db)
    forwarded = client.get("/api/v1/cells/requests").json()
    assert [r["cell"]["name"] for r in forwarded] == ["Mais perto"]
    assert client.post(f"/api/v1/cells/requests/{forwarded[0]['id']}/decline").json() == {"ok": True}
    assert client.get("/api/v1/cells/requests", params={"status": "recusado"}).json()[0]["name"] == "Membro Interessado"


def test_join_rules(client, db):
    pastor(client, db)
    closed = new_cell(client, name="Fechado", accepts_visitors=False)
    open_cell = new_cell(client)
    client.cookies.clear()
    body = {"full_name": "Pessoa Teste", "phone": "11977776666", "contact_consent": True}
    assert client.post(f"/api/v1/public/cells/{closed['id']}/join", json=body).json()["detail"]["code"] == "not_accepting"
    assert client.post(f"/api/v1/public/cells/{open_cell['id']}/join", json={**body, "contact_consent": False}).json()["detail"]["code"] == "consent_required"
    assert client.post(f"/api/v1/public/cells/{open_cell['id']}/join", json={**body, "website": "spam"}).json() == {"ok": True}
    ratelimit.memory_counter.clear()
    for i in range(5):
        client.post(f"/api/v1/public/cells/{open_cell['id']}/join", json={**body, "phone": f"1197777{i:04d}"})
    assert client.post(f"/api/v1/public/cells/{open_cell['id']}/join", json=body).status_code == 429
    pastor(client, db)
    member = account(db, "membro@exemplo.com", "Já Participa")
    client.post(f"/api/v1/cells/{open_cell['id']}/members", json={"person_id": person_id(db, member)})
    sign_in(client, db, member)
    assert client.post(f"/api/v1/cells/{open_cell['id']}/join", json={}).json()["detail"]["code"] == "already_member"
