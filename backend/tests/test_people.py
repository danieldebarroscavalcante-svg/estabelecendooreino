"""People, families, registration settings and timeline (M2: F1-08, F1-09, F1-11)."""

from datetime import date

import httpx
import pytest
from sqlalchemy import select

from app.core import br
from app.modules.audit.models import AuditLog
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import HouseholdMember, Person, TimelineEntry
from app.modules.privacy import service as privacy
from tests.conftest import make_account, sign_in

VALID_CPF = "529.982.247-25"
OTHER_CPF = "111.444.777-35"


def staff(client, db, role="secretary", email="sec@exemplo.com"):
    account = make_account(db, email, f"Equipe {role}", roles=[(role, "church", None)])
    sign_in(client, db, account)
    return account


def member(client, db, email="membro@exemplo.com", name="Maria Souza"):
    account = make_account(db, email, name)
    sign_in(client, db, account)
    return account


def new_person(client, **fields):
    body = {"full_name": "José da Silva", **fields}
    response = client.post("/api/v1/people", json=body)
    assert response.status_code == 201, response.text
    return response.json()


# --- Brazilian standards ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "ok"),
    [(VALID_CPF, True), ("52998224725", True), (OTHER_CPF, True), ("529.982.247-24", False), ("111.111.111-11", False), ("123", False), (None, False)],
)
def test_cpf_check_digits(value, ok):
    assert br.valid_cpf(value) is ok


@pytest.mark.parametrize(
    ("value", "expected"),
    [("(11) 91234-5678", "11912345678"), ("+55 11 91234-5678", "11912345678"), ("11 3456-7890", "1134567890"), ("12345", None), ("", None)],
)
def test_phone_normalization(value, expected):
    assert br.normalize_phone(value) == expected


def test_cep_lookup_fills_address(client, db, monkeypatch):
    member(client, db)

    def fake_get(url, timeout):
        assert "08460010" in url
        return httpx.Response(200, json={"logradouro": "Rua Clarinia", "bairro": "Guaianases", "localidade": "São Paulo", "uf": "SP"})

    monkeypatch.setattr(br.httpx, "get", fake_get)
    response = client.get("/api/v1/people/cep/08460-010")
    assert response.status_code == 200
    assert response.json() == {"cep": "08460010", "street": "Rua Clarinia", "district": "Guaianases", "city": "São Paulo", "state": "SP"}


def test_cep_lookup_failure_allows_manual_typing(client, db, monkeypatch):
    member(client, db)

    def broken(url, timeout):
        raise httpx.ConnectTimeout("sem rede")

    monkeypatch.setattr(br.httpx, "get", broken)
    assert client.get("/api/v1/people/cep/08460010").status_code == 404
    monkeypatch.setattr(br.httpx, "get", lambda url, timeout: httpx.Response(200, json={"erro": True}))
    assert client.get("/api/v1/people/cep/99999999").status_code == 404
    assert br.lookup_cep("123") is None


# --- staff registration ----------------------------------------------------------------------


def test_secretary_registers_with_brazilian_standards(client, db):
    staff(client, db)
    created = new_person(client, cpf=VALID_CPF, phone="(11) 91234-5678", cep="08460-010", state="sp", birth_date="1990-05-01", status_key="membro")
    assert created["cpf"] == "52998224725"
    assert created["phone"] == "11912345678"
    assert created["cep"] == "08460010"
    assert created["state"] == "SP"
    assert created["status_key"] == "membro"

    assert client.post("/api/v1/people", json={"full_name": "Outra Pessoa", "cpf": "529.982.247-24"}).json()["detail"]["code"] == "invalid_cpf"
    duplicate = client.post("/api/v1/people", json={"full_name": "Outra Pessoa", "cpf": "52998224725"})
    assert duplicate.status_code == 409
    assert client.post("/api/v1/people", json={"full_name": "Outra Pessoa", "phone": "123"}).json()["detail"]["code"] == "invalid_phone"
    assert client.post("/api/v1/people", json={"full_name": "Outra Pessoa", "state": "XX"}).json()["detail"]["code"] == "invalid_state"
    assert client.post("/api/v1/people", json={"full_name": "Jo"}).json()["detail"]["code"] == "invalid_name"
    assert client.post("/api/v1/people", json={"full_name": "Outra Pessoa", "birth_date": "2999-01-01"}).status_code == 400


def test_search_ignores_accents_and_finds_by_nickname_phone_email_and_cpf(client, db):
    staff(client, db)
    new_person(client, full_name="José Conceição", nickname="Zezinho", phone="11912345678", email="jose@exemplo.com", cpf=VALID_CPF)
    new_person(client, full_name="Ana Paula")

    def names(q):
        return [p["full_name"] for p in client.get("/api/v1/people", params={"q": q}).json()["items"]]

    assert names("jose conceicao") == ["José Conceição"]
    assert names("CONCEIÇÃO") == ["José Conceição"]
    assert names("zezinho") == ["José Conceição"]
    assert names("91234") == ["José Conceição"]
    assert names("jose@exemplo") == ["José Conceição"]
    assert names("529.982.247-25") == ["José Conceição"]
    assert names("paula") == ["Ana Paula"]
    assert names("100%") == []


def test_list_filters_by_status_and_paginates(client, db):
    staff(client, db)
    for i in range(3):
        new_person(client, full_name=f"Visitante Número {i}")
    new_person(client, full_name="Membro Fiel", status_key="membro")
    visitors = client.get("/api/v1/people", params={"status": "visitante", "q": "numero", "limit": 2}).json()
    assert visitors["total"] == 3
    assert len(visitors["items"]) == 2
    assert client.get("/api/v1/people", params={"status": "membro", "q": "fiel"}).json()["total"] == 1


def test_status_change_goes_to_timeline_and_audit(client, db):
    account = staff(client, db)
    person = new_person(client)
    response = client.patch(f"/api/v1/people/{person['id']}", json={"status_key": "membro", "membership_date": "2026-01-10"})
    assert response.status_code == 200
    assert response.json()["status"] == "Membro"
    titles = [e["title"] for e in client.get(f"/api/v1/people/{person['id']}/timeline").json()]
    assert titles == ["Situação: Visitante → Membro", "Cadastro criado"]
    entry = db.scalar(select(AuditLog).where(AuditLog.action == "person.update", AuditLog.actor_account_id == account.id))
    # The audit keeps which fields changed, never their values.
    assert sorted(entry.details["fields"]) == ["membership_date", "status"]
    assert client.patch(f"/api/v1/people/{person['id']}", json={"status_key": "inexistente"}).status_code == 400
    assert client.get("/api/v1/people/00000000-0000-0000-0000-000000000000").status_code == 404
    assert client.get("/api/v1/people/nao-e-uuid").status_code == 404


def test_pastoral_timeline_entries_only_for_pastoral_roles(client, db):
    staff(client, db)
    created = new_person(client)
    person = records.by_public_id(db, created["id"])
    records.add_timeline(db, person.id, "visita", "Visita pastoral", sensitivity="pastoral")
    db.flush()
    assert [e["title"] for e in client.get(f"/api/v1/people/{created['id']}/timeline").json()] == ["Cadastro criado"]
    staff(client, db, role="pastor", email="pastor@exemplo.com")
    assert [e["title"] for e in client.get(f"/api/v1/people/{created['id']}/timeline").json()] == ["Visita pastoral", "Cadastro criado"]


def test_treasury_sees_only_name_and_cpf(client, db):
    staff(client, db)
    created = new_person(client, cpf=VALID_CPF, phone="11912345678", status_key="membro")
    staff(client, db, role="treasurer", email="tes@exemplo.com")
    item = client.get("/api/v1/people", params={"q": "jose"}).json()["items"][0]
    assert item["cpf"] == "52998224725"
    assert item["phone"] is None and item["status"] is None
    detail = client.get(f"/api/v1/people/{created['id']}").json()
    assert set(k for k, v in detail.items() if v is not None) == {"id", "name", "full_name", "cpf"}
    assert client.get(f"/api/v1/people/{created['id']}/timeline").status_code == 403
    assert client.get(f"/api/v1/people/{created['id']}/families").status_code == 403
    assert client.post("/api/v1/people", json={"full_name": "Alguém Novo"}).status_code == 403


@pytest.mark.parametrize("role", ["tech_admin", "volunteer"])
def test_roles_without_people_access(client, db, role):
    staff(client, db, role=role, email=f"{role}@exemplo.com")
    assert client.get("/api/v1/people").status_code == 403


def test_members_cannot_list_people_and_leaders_see_only_their_group(client, db):
    member(client, db)
    assert client.get("/api/v1/people").status_code == 403
    # A leader whose group has nobody yet sees an empty list (the cells tests cover the full reach).
    leader = make_account(db, "lider@exemplo.com", "Líder", roles=[("cell_leader", "cell", 999999)])
    sign_in(client, db, leader)
    assert client.get("/api/v1/people").json() == {"total": 0, "items": []}


def test_export_csv_requires_export_permission_and_is_audited(client, db):
    account = staff(client, db)
    new_person(client, full_name="Exportada Pessoa", birth_date="1980-02-03")
    response = client.get("/api/v1/people/export.csv", params={"q": "exportada"})
    assert response.status_code == 200
    text = response.content.decode("utf-8-sig")
    assert text.splitlines()[1] == "Exportada Pessoa;Visitante;;;03/02/1980;;"
    assert db.scalar(select(AuditLog).where(AuditLog.action == "people.export", AuditLog.actor_account_id == account.id)).details == {
        "count": 1,
        "filtered": True,
    }
    staff(client, db, role="pastor", email="pastor@exemplo.com")
    assert client.get("/api/v1/people/export.csv").status_code == 403


# --- statuses and custom fields --------------------------------------------------------------


def test_statuses_are_configurable(client, db):
    staff(client, db)
    created = client.post("/api/v1/people/statuses", json={"name": "Em integração", "counts_as_member": True})
    assert created.status_code == 201
    assert created.json()["key"] == "em_integracao"
    assert client.post("/api/v1/people/statuses", json={"name": "Em integração"}).status_code == 409
    assert client.patch("/api/v1/people/statuses/em_integracao", json={"name": "Integração"}).json()["name"] == "Integração"
    assert client.patch("/api/v1/people/statuses/membro", json={"is_active": False}).json()["detail"]["code"] == "status_required"
    assert client.patch("/api/v1/people/statuses/nao_existe", json={"name": "X"}).status_code == 404
    keys = [s["key"] for s in client.get("/api/v1/people/statuses").json()]
    assert keys[0] == "visitante" and keys[-1] == "em_integracao"
    person = new_person(client, status_key="em_integracao")
    assert person["status"] == "Integração"


def test_custom_fields_validate_values(client, db):
    staff(client, db)
    assert client.post("/api/v1/people/fields", json={"label": "Profissão", "field_type": "text"}).status_code == 201
    assert client.post("/api/v1/people/fields", json={"label": "Camiseta", "field_type": "select"}).json()["detail"]["code"] == "options_required"
    assert client.post("/api/v1/people/fields", json={"label": "Camiseta", "field_type": "select", "options": ["P", "M", "G", "M"], "required": True}).json()[
        "options"
    ] == ["P", "M", "G"]
    assert client.post("/api/v1/people/fields", json={"label": "Voluntário antes", "field_type": "boolean"}).status_code == 201
    assert client.post("/api/v1/people/fields", json={"label": "Filhos", "field_type": "number"}).status_code == 201
    assert client.post("/api/v1/people/fields", json={"label": "Conversão", "field_type": "date"}).status_code == 201
    assert client.post("/api/v1/people/fields", json={"label": "Profissão", "field_type": "text"}).status_code == 409

    person = new_person(client, custom_fields={"profissao": "  Professora ", "camiseta": "M", "voluntario_antes": True, "filhos": 2, "conversao": "2020-03-01"})
    assert person["custom_fields"] == {"profissao": "Professora", "camiseta": "M", "voluntario_antes": True, "filhos": 2, "conversao": "2020-03-01"}
    url = f"/api/v1/people/{person['id']}"
    for bad in ({"camiseta": "XG"}, {"filhos": "dois"}, {"voluntario_antes": "sim"}, {"conversao": "ontem"}, {"inventado": 1}):
        assert client.patch(url, json={"custom_fields": bad}).status_code == 400, bad
    assert client.patch(url, json={"custom_fields": {"profissao": ""}}).json()["custom_fields"].get("profissao") is None
    assert records.missing_required_fields(db, records.by_public_id(db, new_person(client, full_name="Sem Camiseta")["id"])) == ["Camiseta"]

    client.patch("/api/v1/people/fields/profissao", json={"is_active": False})
    assert "profissao" not in [f["key"] for f in client.get("/api/v1/people/fields").json()]
    assert "profissao" in [f["key"] for f in client.get("/api/v1/people/fields", params={"all": True}).json()]
    assert client.patch("/api/v1/people/fields/nao_existe", json={"label": "X"}).status_code == 404


def test_members_read_fields_but_cannot_configure(client, db):
    member(client, db)
    assert client.get("/api/v1/people/fields").status_code == 200
    assert client.post("/api/v1/people/fields", json={"label": "X", "field_type": "text"}).status_code == 403
    assert client.post("/api/v1/people/statuses", json={"name": "X"}).status_code == 403


# --- own profile and family ------------------------------------------------------------------


def test_member_edits_own_profile_but_not_church_fields(client, db):
    account = member(client, db)
    response = client.patch("/api/v1/me/profile", json={"nickname": "Mari", "phone": "11 98888-7777", "status_key": "membro", "email": "outro@exemplo.com"})
    assert response.status_code == 200
    profile = response.json()
    assert profile["nickname"] == "Mari"
    assert profile["phone"] == "11988887777"
    # Status is ignored here, and the login e-mail changes only through the secretariat.
    person = people.get_person(db, account.person_id)
    assert person.email == "membro@exemplo.com"
    assert client.get("/api/v1/me/profile").json()["nickname"] == "Mari"


def test_member_registers_child_only_with_guardian_consent(client, db):
    account = member(client, db)
    child = {"full_name": "Pedro Souza", "relation": "filho", "birth_date": "2019-04-10"}
    refused = client.post("/api/v1/me/family/members", json=child)
    assert refused.status_code == 400
    assert refused.json()["detail"]["code"] == "guardian_consent_required"
    assert db.scalar(select(Person).where(Person.full_name == "Pedro Souza")) is None

    families = client.post("/api/v1/me/family/members", json={**child, "guardian_consent": True}).json()
    assert len(families) == 1
    family = families[0]
    assert family["name"] == "Família Souza"
    assert family["manages"] is True
    relations = {m["name"]: (m["relation"], m["editable"], m["is_minor"]) for m in family["members"]}
    assert relations == {"Maria Souza": ("responsavel", True, False), "Pedro Souza": ("filho", True, True)}

    pedro = db.scalar(select(Person).where(Person.full_name == "Pedro Souza"))
    assert privacy.guardian_consent_given(db, pedro.id, account.person_id)
    assert [e.title for e in records.timeline(db, pedro.id, include_pastoral=False)] == ["Entrou na Família Souza", "Cadastrado por Maria Souza"]

    # The family manager edits the child; nobody else sees it.
    pedro_id = str(pedro.public_id)
    assert client.patch(f"/api/v1/me/family/members/{pedro_id}", json={"nickname": "Pedrinho"}).json()["nickname"] == "Pedrinho"
    assert client.get(f"/api/v1/me/family/members/{pedro_id}").status_code == 200
    member(client, db, email="vizinha@exemplo.com", name="Vizinha Curiosa")
    assert client.get(f"/api/v1/me/family/members/{pedro_id}").status_code == 404
    assert client.patch(f"/api/v1/me/family/members/{pedro_id}", json={"nickname": "X"}).status_code == 404


def test_adults_need_their_own_account_and_minors_go_to_the_family(client, db):
    member(client, db)
    refused = client.post("/api/v1/me/family/members", json={"full_name": "João Souza", "relation": "conjuge", "birth_date": "1985-01-01"})
    assert refused.status_code == 400 and refused.json()["detail"]["code"] == "adult_needs_own_account"
    adult_son = client.post("/api/v1/me/family/members", json={"full_name": "Lucas Souza", "relation": "filho", "birth_date": "2000-01-01"})
    assert adult_son.status_code == 400
    child = {"full_name": "Pedro Souza", "relation": "filho", "birth_date": "2015-01-01", "guardian_consent": True}
    families = client.post("/api/v1/me/family/members", json=child).json()
    assert len(families) == 1
    assert sorted(m["relation"] for m in families[0]["members"]) == ["filho", "responsavel"]


def test_minor_cannot_register_a_family(client, db):
    account = make_account(db, "teen@exemplo.com", "Ana Jovem")
    people.get_person(db, account.person_id).birth_date = date(date.today().year - 15, 1, 1)
    sign_in(client, db, account)
    response = client.post("/api/v1/me/family/members", json={"full_name": "Irmão Mais Novo", "relation": "outro", "guardian_consent": True})
    assert response.status_code == 403


def test_relatives_with_account_edit_themselves(client, db):
    maria = member(client, db)
    maria_person = people.get_person(db, maria.person_id)
    household = records.create_household(db, maria_person, actor_account_id=None)
    joao = make_account(db, "joao@exemplo.com", "João Souza")
    records.add_member(db, household, people.get_person(db, joao.person_id), "conjuge", actor_account_id=None)
    db.flush()
    family = client.get("/api/v1/me/family").json()[0]
    joao_row = next(m for m in family["members"] if m["name"] == "João Souza")
    assert joao_row["has_account"] is True and joao_row["editable"] is False
    assert client.patch(f"/api/v1/me/family/members/{joao_row['id']}", json={"nickname": "X"}).status_code == 404


def test_family_removal_rules(client, db):
    member(client, db)
    family = client.post(
        "/api/v1/me/family/members", json={"full_name": "Lucas Souza", "relation": "filho", "birth_date": "2015-01-01", "guardian_consent": True}
    ).json()[0]
    me_row = next(m for m in family["members"] if m["relation"] == "responsavel")
    lucas = next(m for m in family["members"] if m["relation"] == "filho")
    # The family keeps someone who answers for it.
    assert client.delete(f"/api/v1/me/family/{family['id']}/members/{me_row['id']}").json()["detail"]["code"] == "last_manager"
    remaining = client.delete(f"/api/v1/me/family/{family['id']}/members/{lucas['id']}").json()
    assert [m["name"] for m in remaining[0]["members"]] == ["Maria Souza"]
    # Leaving as the last member closes the family.
    assert client.delete(f"/api/v1/me/family/{family['id']}/members/{me_row['id']}").json() == []


def test_non_manager_cannot_remove_others_from_family(client, db):
    maria = member(client, db)
    household = records.create_household(db, people.get_person(db, maria.person_id), actor_account_id=None)
    lucas = make_account(db, "lucas@exemplo.com", "Lucas Souza")
    records.add_member(db, household, people.get_person(db, lucas.person_id), "filho", actor_account_id=None)
    db.flush()
    sign_in(client, db, lucas)
    maria_id = str(people.get_person(db, maria.person_id).public_id)
    assert client.delete(f"/api/v1/me/family/{household.public_id}/members/{maria_id}").status_code == 403
    assert client.post(f"/api/v1/me/family/members?household={household.public_id}", json={"full_name": "Novo Membro", "relation": "outro"}).status_code == 403
    # But anyone can leave a family.
    lucas_id = str(people.get_person(db, lucas.person_id).public_id)
    assert client.delete(f"/api/v1/me/family/{household.public_id}/members/{lucas_id}").json() == []


def test_staff_builds_families_for_people_without_phone(client, db):
    staff(client, db)
    mother = new_person(client, full_name="Rita Oliveira", birth_date="1980-01-01")
    child = new_person(client, full_name="Davi Oliveira", birth_date="2018-01-01")
    families = client.post(f"/api/v1/people/{mother['id']}/families", json={}).json()
    household_id = families[0]["id"]
    url = f"/api/v1/people/households/{household_id}/members"
    assert client.post(url, json={"person_id": child["id"], "relation": "filho"}).json()["detail"]["code"] == "guardian_consent_required"
    assert client.post(url, json={"person_id": child["id"], "relation": "filho", "guardian_consent": True}).status_code == 201
    assert client.post(url, json={"person_id": child["id"], "relation": "filho", "guardian_consent": True}).status_code == 409
    davi = records.by_public_id(db, child["id"])
    rita = records.by_public_id(db, mother["id"])
    assert privacy.guardian_consent_given(db, davi.id, rita.id)
    names = [m["name"] for m in client.get(f"/api/v1/people/{child['id']}/families").json()[0]["members"]]
    assert names == ["Rita Oliveira", "Davi Oliveira"]
    assert client.delete(f"{url}/{child['id']}").status_code == 200


def test_staff_family_needs_an_adult_responsible_for_children(client, db):
    staff(client, db)
    teen = new_person(client, full_name="Irmã Mais Velha", birth_date=f"{date.today().year - 16}-01-01")
    child = new_person(client, full_name="Caçula Pequena", birth_date="2020-01-01")
    household_id = client.post(f"/api/v1/people/{teen['id']}/families", json={"relation": "outro", "name": "Família Teste"}).json()[0]["id"]
    response = client.post(f"/api/v1/people/households/{household_id}/members", json={"person_id": child["id"], "relation": "filho", "guardian_consent": True})
    assert response.json()["detail"]["code"] == "guardian_required"


def test_a_person_may_belong_to_two_families(client, db):
    staff(client, db)
    child = new_person(client, full_name="Filho Compartilhado", birth_date="1999-01-01")
    for parent in ("Pai Separado", "Mãe Separada"):
        created = new_person(client, full_name=parent, birth_date="1970-01-01")
        household_id = client.post(f"/api/v1/people/{created['id']}/families", json={}).json()[0]["id"]
        client.post(f"/api/v1/people/households/{household_id}/members", json={"person_id": child["id"], "relation": "filho"})
    assert len(client.get(f"/api/v1/people/{child['id']}/families").json()) == 2


def test_anonymization_removes_family_links(client, db):
    staff(client, db)
    created = new_person(client, full_name="Pessoa Que Sai", nickname="Sai")
    person = records.by_public_id(db, created["id"])
    records.create_household(db, person, actor_account_id=None)
    records.add_timeline(db, person.id, "nota", "Visita feita a Pessoa Que Sai", actor_account_id=None)
    people.anonymize(db, person)
    assert person.nickname is None
    assert db.scalar(select(HouseholdMember).where(HouseholdMember.person_id == person.id)) is None
    assert db.scalar(select(TimelineEntry).where(TimelineEntry.person_id == person.id)) is None
    assert client.get(f"/api/v1/people/{created['id']}").status_code == 404


def test_pastoral_timeline_entries_are_stored_encrypted_and_shown_decrypted(client, db):
    from sqlalchemy import select

    from app.modules.people import records
    from app.modules.people.models import TimelineEntry

    pastor = make_account(db, "pastor.cripto@exemplo.com", "Pastor Cripto", roles=[("pastor", "church", None)])
    person = people.create_person(db, full_name="Pessoa Atendida", email=None)
    records.add_timeline(db, person.id, "aconselhamento", "Conversa sobre o casamento", sensitivity="pastoral", actor_account_id=pastor.id)
    records.add_timeline(db, person.id, "nota", "Visita feita", actor_account_id=pastor.id)
    stored = {e.sensitivity: e.title for e in db.scalars(select(TimelineEntry).where(TimelineEntry.person_id == person.id))}
    assert stored["pastoral"].startswith("enc:") and "casamento" not in stored["pastoral"]
    assert stored["geral"] == "Visita feita"
    sign_in(client, db, pastor)
    titles = [e["title"] for e in client.get(f"/api/v1/people/{person.public_id}/timeline").json()]
    assert "Conversa sobre o casamento" in titles and "Visita feita" in titles
