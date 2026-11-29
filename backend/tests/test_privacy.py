import json

import pytest
from sqlalchemy import select

from app.modules.audit.models import AuditLog
from app.modules.identity import service as identity
from app.modules.people import service as people
from app.modules.privacy import service as privacy
from tests.conftest import make_account, sign_in


def test_public_legal_documents(client):
    docs = client.get("/api/v1/legal").json()
    assert {d["kind"] for d in docs} == {"termos", "privacidade"}
    policy = client.get("/api/v1/legal/privacidade").json()
    assert "privacidade@estabelecendooreino.com" in policy["content_md"]
    assert client.get("/api/v1/legal/outra").status_code == 404


def test_consents_can_be_given_and_withdrawn_except_the_required_one(client, db):
    account = make_account(db, "consente@exemplo.com")
    sign_in(client, db, account)
    assert client.put("/api/v1/me/consents/localizacao", json={"granted": True}).status_code == 200
    data = client.get("/api/v1/me/privacy").json()
    granted = {c["purpose"]: c["granted"] for c in data["consents"]}
    assert granted["localizacao"] and granted["participacao"] and not granted["imagem"]
    assert client.put("/api/v1/me/consents/localizacao", json={"granted": False}).status_code == 200
    required = client.put("/api/v1/me/consents/participacao", json={"granted": False})
    assert required.status_code == 409 and required.json()["detail"]["code"] == "required_consent"
    assert client.put("/api/v1/me/consents/dados_crianca", json={"granted": True}).json()["detail"]["code"] == "guardian_required"


def test_export_has_all_my_data_and_is_audited(client, db):
    account = make_account(db, "exporta@exemplo.com", "Clara Souza")
    sign_in(client, db, account)
    response = client.get("/api/v1/me/data-export")
    assert response.headers["content-disposition"].startswith('attachment; filename="meus-dados-mer-')
    data = json.loads(response.content)
    assert data["cadastro"]["nome"] == "Clara Souza"
    assert data["conta"]["email"] == "exporta@exemplo.com"
    assert data["consentimentos"][0]["base_legal"].startswith("Consentimento específico")
    assert db.scalar(select(AuditLog).where(AuditLog.action == "privacy.export")) is not None


def test_visitors_can_export_and_ask_for_deletion(client, db):
    visitor = make_account(db, "visita@exemplo.com", status="visitante")
    sign_in(client, db, visitor)
    assert client.get("/api/v1/me/data-export").status_code == 200
    assert client.post("/api/v1/me/data-requests", json={"kind": "exclusao"}).status_code == 201


def test_deletion_needs_the_senior_pastor_and_anonymizes(client, db):
    member = make_account(db, "apagar@exemplo.com", "Pedro Alves")
    secretary = make_account(db, "secretaria@exemplo.com", roles=[("secretary", "church", None)])
    pastor = make_account(db, "pp-lgpd@exemplo.com", roles=[("senior_pastor", "church", None)])

    sign_in(client, db, member)
    created = client.post("/api/v1/me/data-requests", json={"kind": "exclusao", "details": "Mudei de igreja"}).json()
    assert created["status"] == "aberto"
    assert client.post("/api/v1/me/data-requests", json={"kind": "exclusao"}).status_code == 409

    sign_in(client, db, secretary)
    listed = client.get("/api/v1/privacy/requests").json()
    assert listed[0]["person_name"] == "Pedro Alves"
    denied = client.post(f"/api/v1/privacy/requests/{created['id']}/resolve", json={"approve": True})
    assert denied.status_code == 403

    sign_in(client, db, pastor)
    done = client.post(f"/api/v1/privacy/requests/{created['id']}/resolve", json={"approve": True, "note": "Feito"}).json()
    assert done["status"] == "concluido"
    person = people.get_person(db, member.person_id)
    assert person.full_name == "Pessoa anonimizada" and person.email is None
    account = identity.get_account(db, member.id)
    assert not account.is_active and account.email.endswith("@anonimizado.invalid")
    assert privacy.active_consents(db, person.id) == {}


def test_children_consent_comes_from_the_guardian(db):
    parent = make_account(db, "mae@exemplo.com")
    child = people.create_person(db, full_name="Criança Teste", email=None)
    assert not privacy.guardian_consent_given(db, child.id, parent.person_id)
    privacy.set_consent(db, person_id=child.id, purpose="dados_crianca", granted=True, given_by_person_id=parent.person_id, actor_account_id=parent.id)
    assert privacy.guardian_consent_given(db, child.id, parent.person_id)


def test_production_refuses_draft_legal_texts(db):
    with pytest.raises(RuntimeError, match="rascunho"):
        privacy.ensure_legal_documents(db, production=True)


def test_person_without_the_required_consent_must_give_it_first(client, db):
    account = make_account(db, "sem-consentimento@exemplo.com", accept_terms=False)
    privacy.accept_documents(db, account.person_id, [d.id for d in privacy.current_documents(db)], ip=None, user_agent=None)
    sign_in(client, db, account)
    me = client.get("/api/v1/me").json()
    assert me["legal_pending"] == [] and me["consents_missing"] == ["participacao"]
    assert client.get("/api/v1/me/privacy").status_code == 200
    assert client.post("/api/v1/me/data-requests", json={"kind": "acesso"}).status_code == 201  # rights never wait
    assert client.get("/api/v1/access/catalog").status_code in (403, 428)
    assert client.put("/api/v1/me/consents/participacao", json={"granted": True}).status_code == 200
    assert client.get("/api/v1/me").json()["consents_missing"] == []
