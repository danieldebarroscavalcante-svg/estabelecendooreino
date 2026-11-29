from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import get_settings
from app.modules.identity import google
from app.modules.identity.models import AuthIdentity
from tests.conftest import make_account


@pytest.fixture
def google_on(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "client-id")
    monkeypatch.setattr(settings, "google_client_secret", SecretStr("client-secret"))
    state = {}

    def fake_exchange(code, verifier):
        state["verifier"] = verifier
        return "id-token"

    def fake_verify(id_token, nonce):
        return {"sub": "google-123", "email": state.get("email", "google@exemplo.com"), "email_verified": True, "name": "Pessoa Google", "nonce": nonce}

    monkeypatch.setattr(google, "exchange_code", fake_exchange)
    monkeypatch.setattr(google, "verify_id_token", fake_verify)
    return state


def start(client):
    response = client.get("/api/v1/auth/google/start", follow_redirects=False)
    assert response.status_code == 302
    url = urlsplit(response.headers["location"])
    assert url.netloc == "accounts.google.com"
    query = parse_qs(url.query)
    assert query["code_challenge_method"] == ["S256"]
    return query["state"][0]


def test_google_disabled_returns_404(client):
    assert client.get("/api/v1/auth/google/start", follow_redirects=False).status_code == 404


def test_google_new_person_goes_to_registration(client, google_on):
    state = start(client)
    response = client.get(f"/api/v1/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert response.headers["location"] == "/entrar/cadastro?next=/app"
    info = client.get("/api/v1/auth/register").json()
    assert info["email"] == "google@exemplo.com" and info["name"] == "Pessoa Google"


def test_google_links_to_existing_account_by_verified_email(client, db, google_on):
    account = make_account(db, "google@exemplo.com")
    state = start(client)
    response = client.get(f"/api/v1/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert response.headers["location"] == "/app"
    assert db.scalars(select(AuthIdentity).where(AuthIdentity.account_id == account.id)).one().subject == "google-123"
    assert client.get("/api/v1/me").json()["email"] == "google@exemplo.com"


def test_google_rejects_wrong_state(client, google_on):
    start(client)
    response = client.get("/api/v1/auth/google/callback?code=abc&state=forjado", follow_redirects=False)
    assert response.headers["location"] == "/entrar?erro=google"
