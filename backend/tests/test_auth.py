from datetime import timedelta

import pyotp
from sqlalchemy import select

from app.core.email import memory_sender
from app.core.time import utcnow
from app.modules.identity.models import LoginCode
from app.modules.outbox.models import OutboxMessage
from app.modules.privacy import service as privacy
from tests.conftest import COOKIE_DOMAIN, last_code, last_link_token, make_account, sign_in


def register_new(client, db, email="nova@exemplo.com", name="Maria da Silva"):
    client.post("/api/v1/auth/code/request", json={"email": email})
    step = client.post("/api/v1/auth/code/verify", json={"email": email, "code": last_code(email)}).json()
    assert step["next"] == "register"
    info = client.get("/api/v1/auth/register").json()
    return client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "document_ids": [d["id"] for d in info["documents"]], "consents": {"participacao": True, "comunicacao": True}, "adult": True},
    )


def test_new_person_signs_up_with_code(client, db):
    response = register_new(client, db)
    assert response.json() == {"next": "session", "email": None, "name": None}
    me = client.get("/api/v1/me").json()
    assert me["name"] == "Maria da Silva"
    assert me["roles"] == ["visitor"]
    assert me["status"] == "Visitante"
    assert me["legal_pending"] == []


def test_signup_requires_terms_and_participation_consent(client, db):
    email = "semaceite@exemplo.com"
    client.post("/api/v1/auth/code/request", json={"email": email})
    client.post("/api/v1/auth/code/verify", json={"email": email, "code": last_code(email)})
    info = client.get("/api/v1/auth/register").json()
    no_terms = client.post("/api/v1/auth/register", json={"full_name": "Fulano de Tal", "document_ids": [], "consents": {"participacao": True}, "adult": True})
    assert no_terms.json()["detail"]["code"] == "terms_required"
    no_consent = client.post(
        "/api/v1/auth/register", json={"full_name": "Fulano de Tal", "document_ids": [d["id"] for d in info["documents"]], "consents": {}, "adult": True}
    )
    assert no_consent.json()["detail"]["code"] == "required_consent"
    minor = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Fulano de Tal", "document_ids": [d["id"] for d in info["documents"]], "consents": {"participacao": True}},
    )
    assert minor.status_code == 400 and minor.json()["detail"]["code"] == "adult_required"


def test_registration_page_lists_documents_and_purposes(client, db):
    email = "lista@exemplo.com"
    client.post("/api/v1/auth/code/request", json={"email": email})
    client.post("/api/v1/auth/code/verify", json={"email": email, "code": last_code(email)})
    info = client.get("/api/v1/auth/register").json()
    assert {d["kind"] for d in info["documents"]} == {"termos", "privacidade"}
    keys = {p["key"] for p in info["purposes"]}
    assert keys == {"participacao", "comunicacao", "contato", "localizacao", "imagem"}  # dados_crianca is guardian-only


def test_existing_account_gets_session_and_e_mail_hides_the_code_in_the_database(client, db):
    make_account(db, "joao@exemplo.com", "João")
    assert client.post("/api/v1/auth/code/request", json={"email": "JOAO@exemplo.com "}).status_code == 202
    code = last_code("joao@exemplo.com")
    stored = db.scalars(select(OutboxMessage)).all()[-1]
    assert code not in str(stored.payload)
    step = client.post("/api/v1/auth/code/verify", json={"email": "joao@exemplo.com", "code": code}).json()
    assert step["next"] == "session"
    assert client.get("/api/v1/me").json()["roles"] == ["member"]


def test_code_is_single_use_and_wrong_codes_are_limited(client, db):
    make_account(db, "ana@exemplo.com")
    client.post("/api/v1/auth/code/request", json={"email": "ana@exemplo.com"})
    code = last_code("ana@exemplo.com")
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert client.post("/api/v1/auth/code/verify", json={"email": "ana@exemplo.com", "code": wrong}).status_code == 400
    blocked = client.post("/api/v1/auth/code/verify", json={"email": "ana@exemplo.com", "code": code})
    assert blocked.status_code == 400  # sixth attempt burns the code, even the right one


def test_code_expires(client, db):
    make_account(db, "bia@exemplo.com")
    client.post("/api/v1/auth/code/request", json={"email": "bia@exemplo.com"})
    row = db.scalars(select(LoginCode).where(LoginCode.email == "bia@exemplo.com")).one()
    row.expires_at = utcnow() - timedelta(seconds=1)
    db.flush()
    assert client.post("/api/v1/auth/code/verify", json={"email": "bia@exemplo.com", "code": last_code("bia@exemplo.com")}).status_code == 400


def test_magic_link_works_once_and_never_reaches_server_logs(client, db):
    make_account(db, "link@exemplo.com")
    client.post("/api/v1/auth/code/request", json={"email": "link@exemplo.com"})
    assert "#" in memory_sender.sent[-1].text  # token after '#': browsers do not send it to the server
    token = last_link_token("link@exemplo.com")
    assert client.post("/api/v1/auth/link/verify", json={"token": token}).json()["next"] == "session"
    assert client.post("/api/v1/auth/link/verify", json={"token": token}).status_code == 400


def test_new_code_cancels_the_previous_one(client, db):
    make_account(db, "dois@exemplo.com")
    client.post("/api/v1/auth/code/request", json={"email": "dois@exemplo.com"})
    first = last_code("dois@exemplo.com")
    client.post("/api/v1/auth/code/request", json={"email": "dois@exemplo.com"})
    if first != last_code("dois@exemplo.com"):
        assert client.post("/api/v1/auth/code/verify", json={"email": "dois@exemplo.com", "code": first}).status_code == 400


def test_code_requests_are_rate_limited(client, db):
    for _ in range(5):
        assert client.post("/api/v1/auth/code/request", json={"email": "spam@exemplo.com"}).status_code == 202
    assert client.post("/api/v1/auth/code/request", json={"email": "spam@exemplo.com"}).status_code == 429


def test_disabled_account_cannot_sign_in(client, db):
    account = make_account(db, "fora@exemplo.com", status="transferido")
    client.post("/api/v1/auth/code/request", json={"email": account.email})
    response = client.post("/api/v1/auth/code/verify", json={"email": account.email, "code": last_code(account.email)})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "account_disabled"


def test_leader_must_set_up_two_factor_and_gets_recovery_codes(client, db):
    account = make_account(db, "pastor@exemplo.com", roles=[("pastor", "church", None)])
    client.post("/api/v1/auth/code/request", json={"email": account.email})
    step = client.post("/api/v1/auth/code/verify", json={"email": account.email, "code": last_code(account.email)}).json()
    assert step["next"] == "mfa_setup"
    assert client.get("/api/v1/me").status_code == 401  # no session before the second factor

    setup = client.post("/api/v1/auth/mfa/setup/start").json()
    assert setup["otpauth_uri"].startswith("otpauth://totp/MER:")
    assert setup["qr_svg"].startswith("data:image/svg+xml")
    codes = client.post("/api/v1/auth/mfa/setup/confirm", json={"code": pyotp.TOTP(setup["secret"]).now()}).json()["recovery_codes"]
    assert len(codes) == 10
    me = client.get("/api/v1/me").json()
    assert "pastor" in me["roles"] and me["mfa_verified"] and me["recovery_codes_left"] == 10

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/code/request", json={"email": account.email})
    assert client.post("/api/v1/auth/code/verify", json={"email": account.email, "code": last_code(account.email)}).json()["next"] == "mfa"
    assert client.post("/api/v1/auth/mfa/verify", json={"code": codes[0]}).json()["next"] == "session"
    assert client.get("/api/v1/me").json()["recovery_codes_left"] == 9

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/code/request", json={"email": account.email})
    client.post("/api/v1/auth/code/verify", json={"email": account.email, "code": last_code(account.email)})
    assert client.post("/api/v1/auth/mfa/verify", json={"code": codes[0]}).status_code == 400  # recovery code used


def test_totp_code_cannot_be_replayed(client, db):
    account = make_account(db, "replay@exemplo.com", roles=[("secretary", "church", None)])
    client.post("/api/v1/auth/code/request", json={"email": account.email})
    client.post("/api/v1/auth/code/verify", json={"email": account.email, "code": last_code(account.email)})
    secret = client.post("/api/v1/auth/mfa/setup/start").json()["secret"]
    totp = pyotp.TOTP(secret)
    client.post("/api/v1/auth/mfa/setup/confirm", json={"code": totp.now()})
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/code/request", json={"email": account.email})
    client.post("/api/v1/auth/code/verify", json={"email": account.email, "code": last_code(account.email)})
    # The code used at setup was spent; the same 30-second code does not work again.
    assert client.post("/api/v1/auth/mfa/verify", json={"code": totp.now()}).status_code == 400


def test_role_given_during_session_waits_for_two_factor(client, db):
    account = make_account(db, "novo-lider@exemplo.com")
    sign_in(client, db, account, mfa=False)
    from app.modules.access.models import Role, RoleAssignment

    role = db.scalars(select(Role).where(Role.key == "secretary")).one()
    db.add(RoleAssignment(account_id=account.id, role_id=role.id, scope_type="church", status="active"))
    db.flush()
    me = client.get("/api/v1/me").json()
    assert me["roles"] == ["member"] and me["roles_waiting_mfa"] == ["secretary"]
    response = client.get("/api/v1/privacy/requests")
    assert response.status_code == 403 and response.json()["detail"]["code"] == "mfa_required"


def test_refresh_rotates_and_reuse_ends_the_session(client, db):
    account = make_account(db, "sessao@exemplo.com")
    sign_in(client, db, account)
    old_refresh = client.cookies.get("mer_rt", domain=COOKIE_DOMAIN, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 200
    new_refresh = client.cookies.get("mer_rt", domain=COOKIE_DOMAIN, path="/api/v1/auth")
    assert new_refresh != old_refresh

    client.cookies.set("mer_rt", old_refresh, domain=COOKIE_DOMAIN, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 401  # reuse detected
    client.cookies.set("mer_rt", new_refresh, domain=COOKIE_DOMAIN, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 401  # whole family revoked


def test_logout_revokes_the_refresh_token(client, db):
    account = make_account(db, "sair@exemplo.com")
    sign_in(client, db, account)
    refresh = client.cookies.get("mer_rt", domain=COOKIE_DOMAIN, path="/api/v1/auth")
    client.post("/api/v1/auth/logout")
    client.cookies.set("mer_rt", refresh, domain=COOKIE_DOMAIN, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_new_terms_version_blocks_until_accepted(client, db):
    account = make_account(db, "termos@exemplo.com")
    sign_in(client, db, account)
    from app.modules.privacy.models import LegalDocument

    db.add(
        LegalDocument(
            kind="termos",
            version="v99",
            title="Termo de uso",
            content_md="# Termo de uso\n\nNovo.",
            content_sha256="x",
            published_at=utcnow() + timedelta(seconds=1),
        )
    )
    db.flush()
    blocked = client.get("/api/v1/access/catalog")
    assert blocked.status_code == 428  # terms come before anything else
    pending = client.get("/api/v1/me").json()["legal_pending"]
    assert len(pending) == 1
    assert client.post("/api/v1/me/legal/accept", json={"document_ids": pending}).json() == {"pending": []}
    assert client.get("/api/v1/access/catalog").status_code == 403  # now only the permission decides
    assert privacy.pending_documents(db, account.person_id) == []
