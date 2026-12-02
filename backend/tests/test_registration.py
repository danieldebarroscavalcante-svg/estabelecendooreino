"""Signup campaign, registration queue, duplicates and the visitor card (M2: F1-10, F1-12)."""

from datetime import date

from sqlalchemy import select

from app.core import ratelimit
from app.modules.audit.models import AuditLog
from app.modules.identity.models import UserAccount
from app.modules.people import records, reviews
from app.modules.people import service as people
from app.modules.people.models import Person, RegistrationReview
from app.modules.privacy import service as privacy
from tests.conftest import make_account, sign_in
from tests.test_auth import register_new


def secretary(client, db):
    account = db.scalar(select(UserAccount).where(UserAccount.email == "sec@exemplo.com")) or make_account(
        db, "sec@exemplo.com", "Secretaria", roles=[("secretary", "church", None)]
    )
    sign_in(client, db, account)
    return account


def queue(client, status="pendente"):
    response = client.get("/api/v1/people/reviews", params={"status": status})
    assert response.status_code == 200, response.text
    return response.json()


def visitor(client, **fields):
    body = {"full_name": "Carla Visitante", "phone": "(11) 97777-6666", "contact_consent": True, "how_found": "convite", **fields}
    return client.post("/api/v1/public/visitors", json=body)


# --- signup campaign -------------------------------------------------------------------------


def test_signup_joins_the_record_the_secretariat_already_made(client, db):
    existing = records.create(
        db,
        {"full_name": "Maria da Silva Santos", "email": "nova@exemplo.com", "phone": "11912345678", "status_key": "membro"},
        allowed=records.STAFF_FIELDS,
        actor_account_id=None,
    )
    db.flush()
    register_new(client, db)
    account = db.scalar(select(UserAccount).where(UserAccount.email == "nova@exemplo.com"))
    assert account.person_id == existing.id
    me = client.get("/api/v1/me").json()
    assert me["status"] == "Membro" and me["name"] == "Maria da Silva Santos"
    review = db.scalar(select(RegistrationReview).where(RegistrationReview.person_id == existing.id))
    assert (review.kind, review.source, review.details) == ("cadastro", "app", {"linked_to_existing": True})


def test_new_signup_goes_to_the_queue(client, db):
    register_new(client, db, email="novinha@exemplo.com", name="Joana Nova")
    secretary(client, db)
    items = queue(client)
    assert [(i["kind"], i["source_label"], i["person"]["name"], i["person"]["has_account"]) for i in items] == [
        ("cadastro", "Entrou no app", "Joana Nova", True)
    ]
    assert client.get("/api/v1/people/reviews/count").json() == {"pending": 1}


def test_signup_with_a_shared_e_mail_is_a_possible_duplicate(client, db):
    for name in ("Pai Compartilhado", "Filho Compartilhado"):
        records.create(db, {"full_name": name, "email": "familia@exemplo.com"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    register_new(client, db, email="familia@exemplo.com", name="Pai Compartilhado")
    secretary(client, db)
    item = queue(client)[0]
    assert item["kind"] == "duplicado"
    assert item["matched"]["name"] == "Pai Compartilhado"
    assert "other_matches" not in item["details"]


def test_relatives_registered_by_the_family_go_to_the_queue_and_duplicates_are_flagged(client, db):
    records.create(db, {"full_name": "Pedro Souza", "phone": "11955554444"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    member = make_account(db, "maria@exemplo.com", "Maria Souza")
    sign_in(client, db, member)
    client.post(
        "/api/v1/me/family/members",
        json={"full_name": "Pedro Souza", "relation": "filho", "birth_date": "2016-01-01", "guardian_consent": True, "phone": "(11) 95555-4444"},
    )
    client.post("/api/v1/me/family/members", json={"full_name": "Ana Souza", "relation": "filho", "birth_date": "2018-01-01", "guardian_consent": True})
    secretary(client, db)
    items = {i["person"]["name"]: i for i in queue(client)}
    assert items["Pedro Souza"]["kind"] == "duplicado"
    assert items["Ana Souza"]["kind"] == "cadastro"
    assert items["Ana Souza"]["details"] == {"registered_by": "Maria Souza"}
    assert items["Ana Souza"]["source_label"] == "Cadastrado pela família"


def test_changing_phone_to_someone_elses_flags_a_duplicate_once(client, db):
    records.create(db, {"full_name": "Pedro Antigo", "phone": "11933332222"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    member = make_account(db, "pedro@exemplo.com", "Pedro Novo")
    sign_in(client, db, member)
    client.patch("/api/v1/me/profile", json={"phone": "11 93333-2222"})
    client.patch("/api/v1/me/profile", json={"phone": "11 93333-2222", "nickname": "Pedrão"})
    client.patch("/api/v1/me/profile", json={"nickname": "Pedro"})
    assert len(db.scalars(select(RegistrationReview).where(RegistrationReview.person_id == member.person_id)).all()) == 1


# --- resolving the queue ---------------------------------------------------------------------


def test_confirm_sets_the_status_and_leaves_the_queue(client, db):
    register_new(client, db, email="confirmar@exemplo.com", name="Pessoa Confirmada")
    secretary(client, db)
    item = queue(client)[0]
    assert client.post(f"/api/v1/people/reviews/{item['id']}/confirm", json={"status_key": "membro"}).json() == {"ok": True}
    assert queue(client) == []
    assert queue(client, "confirmado")[0]["person"]["status"] == "Membro"
    assert client.post(f"/api/v1/people/reviews/{item['id']}/confirm", json={}).status_code == 409
    assert client.post("/api/v1/people/reviews/999999/confirm", json={}).status_code == 404


def test_discard_anonymizes_records_without_account(client, db):
    secretary(client, db)
    assert visitor(client, full_name="Spam da Silva").status_code == 202
    item = queue(client)[0]
    client.post(f"/api/v1/people/reviews/{item['id']}/discard")
    person = db.scalar(select(Person).where(Person.public_id == item["person"]["id"]))
    assert person.anonymized_at is not None
    register_new(client, db, email="conta@exemplo.com", name="Com Conta")
    secretary(client, db)
    item = queue(client)[0]
    client.post(f"/api/v1/people/reviews/{item['id']}/discard")
    account_person = db.scalar(select(Person).where(Person.public_id == item["person"]["id"]))
    assert account_person.anonymized_at is None
    assert queue(client, "descartado")[0]["person"]["name"] == "Com Conta"


def test_merge_keeps_the_existing_record_and_moves_account_family_history_and_consents(client, db):
    existing = records.create(
        db,
        {"full_name": "Rosa Lima", "email": "rosa@exemplo.com", "cpf": "52998224725", "status_key": "membro", "membership_date": date(2010, 5, 1)},
        allowed=records.STAFF_FIELDS,
        actor_account_id=None,
    )
    records.create(db, {"full_name": "Outra Rosa", "email": "rosa@exemplo.com"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    # Two records share the e-mail, so the signup creates a third one flagged as duplicate.
    register_new(client, db, email="rosa@exemplo.com", name="Rosa Lima")
    new_person_id = db.scalar(select(UserAccount.person_id).where(UserAccount.email == "rosa@exemplo.com"))
    new = people.get_person(db, new_person_id)
    new.phone = "11922223333"
    household = records.create_household(db, new, actor_account_id=None)
    child = records.create(db, {"full_name": "Lia Lima", "birth_date": date(2019, 1, 1)}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    records.add_member(db, household, child, "filho", actor_account_id=None)
    privacy.set_consent(db, person_id=child.id, purpose="dados_crianca", granted=True, given_by_person_id=new.id, actor_account_id=None)
    db.flush()

    secretary(client, db)
    item = next(i for i in queue(client) if i["person"]["id"] == str(new.public_id))
    assert item["matched"]["name"] == "Rosa Lima"
    response = client.post(f"/api/v1/people/reviews/{item['id']}/merge", json={"keep": "existing"})
    assert response.json() == {"ok": True, "person_id": str(existing.public_id)}

    db.refresh(new)
    db.refresh(existing)
    account = db.scalar(select(UserAccount).where(UserAccount.email == "rosa@exemplo.com"))
    assert account.person_id == existing.id
    assert new.anonymized_at is not None and new.merged_into_id == existing.id
    # The record that stays keeps its data and gains what it lacked.
    assert existing.cpf == "52998224725" and existing.phone == "11922223333"
    assert [m.person.full_name for f in records.families_of(db, existing.id) for m in f.members] == ["Rosa Lima", "Lia Lima"]
    assert privacy.guardian_consent_given(db, child.id, existing.id)
    assert privacy.pending_documents(db, existing.id) == []
    titles = [e.title for e in records.timeline(db, existing.id, include_pastoral=True)]
    assert titles[0] == "Cadastro repetido juntado a este"
    audit_entry = db.scalar(select(AuditLog).where(AuditLog.action == "registration.merge"))
    assert audit_entry.details == {"merged_person_id": new.id}
    # Signing in again lands on the record that stayed.
    sign_in(client, db, account)
    assert client.get("/api/v1/me").json()["status"] == "Membro"


def test_merge_can_keep_the_new_record(client, db):
    old = records.create(db, {"full_name": "Cadastro Velho", "phone": "11911112222", "nickname": "Velho"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    db.flush()
    secretary(client, db)
    visitor(client, full_name="Cadastro Novo", phone="11911112222")
    item = queue(client)[0]
    assert item["kind"] == "duplicado" and item["details"] == {"how_found": "convite"}
    client.post(f"/api/v1/people/reviews/{item['id']}/merge", json={"keep": "new"})
    db.refresh(old)
    assert old.anonymized_at is not None
    kept = db.scalar(select(Person).where(Person.public_id == item["person"]["id"]))
    assert kept.nickname == "Velho"


def test_merge_refuses_two_accounts_and_missing_match(client, db):
    a = make_account(db, "um@exemplo.com", "Mesma Pessoa")
    b = make_account(db, "dois@exemplo.com", "Mesma Pessoa")
    person_a, person_b = people.get_person(db, a.person_id), people.get_person(db, b.person_id)
    person_a.phone = person_b.phone = "11988887777"
    review = reviews.enqueue(db, person_b, "cadastro", "app")
    lonely = reviews.enqueue(db, records.create(db, {"full_name": "Sem Par Nenhum"}, allowed=records.STAFF_FIELDS, actor_account_id=None), "cadastro", "app")
    db.flush()
    secretary(client, db)
    assert client.post(f"/api/v1/people/reviews/{review.id}/merge", json={"keep": "existing"}).json()["detail"]["code"] == "two_accounts"
    assert client.post(f"/api/v1/people/reviews/{lonely.id}/merge", json={"keep": "existing"}).json()["detail"]["code"] == "nothing_to_merge"


def test_queue_and_campaign_are_for_the_secretariat(client, db):
    member = make_account(db, "membro@exemplo.com", "Membro Comum")
    sign_in(client, db, member)
    assert client.get("/api/v1/people/reviews").status_code == 403
    assert client.get("/api/v1/people/campaign").status_code == 403
    treasurer = make_account(db, "tes@exemplo.com", "Tesoureira", roles=[("treasurer", "church", None)])
    sign_in(client, db, treasurer)
    assert client.get("/api/v1/people/reviews").status_code == 403
    secretary(client, db)
    links = client.get("/api/v1/people/campaign").json()
    assert links["signup"]["url"] == "http://testserver/cadastro"
    assert links["visitor"]["url"] == "http://testserver/visitante?origem=qr"
    assert links["signup"]["qr"].startswith("data:image/svg+xml")


# --- "Sou visitante" -------------------------------------------------------------------------


def test_visitor_card_creates_a_visitor_with_contact_consent(client, db):
    response = visitor(client, email="carla@exemplo.com", message="Gostei muito do culto", source="qr")
    assert response.status_code == 202
    person = db.scalar(select(Person).where(Person.full_name == "Carla Visitante"))
    assert person.phone == "11977776666"
    assert people.get_status(db, person).key == "visitante"
    assert "contato" in privacy.active_consents(db, person.id)
    assert [e.title for e in records.timeline(db, person.id, include_pastoral=False)] == ["Deixou o contato como visitante (QR no culto)"]
    secretary(client, db)
    item = queue(client)[0]
    assert (item["kind"], item["source_label"]) == ("visitante", "QR no culto")
    assert item["details"] == {"how_found": "convite", "message": "Gostei muito do culto"}


def test_visitor_card_validation(client, db):
    assert visitor(client, contact_consent=False).json()["detail"]["code"] == "consent_required"
    assert visitor(client, phone="123").json()["detail"]["code"] == "invalid_phone"
    assert visitor(client, full_name="Jo").status_code == 422
    assert db.scalar(select(Person).where(Person.full_name == "Carla Visitante")) is None


def test_visitor_card_ignores_bots_and_limits_by_device(client, db):
    assert visitor(client, website="http://spam.example").json() == {"ok": True}
    assert db.scalar(select(Person).where(Person.full_name == "Carla Visitante")) is None
    ratelimit.memory_counter.clear()
    for i in range(5):
        assert visitor(client, full_name=f"Visitante Número {i}", phone=f"1197777{i:04d}").status_code == 202
    assert visitor(client, full_name="Visitante Demais", phone="11977779999").status_code == 429
