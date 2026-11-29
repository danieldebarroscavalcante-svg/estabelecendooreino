import base64
import json
import logging

import pytest
from cryptography.exceptions import InvalidTag
from pydantic import ValidationError
from sqlalchemy import select

from app.core import crypto
from app.core.config import DEV_FIELD_KEY, Settings, get_settings
from app.core.email import Email, EmailCapReached, memory_sender, render, send_email
from app.core.logging import JsonFormatter, scrub
from app.core.ratelimit import memory_counter
from app.modules.outbox import service as outbox
from app.modules.outbox.models import OutboxMessage


def test_health(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.get("/api/v1/health/db").json() == {"status": "ok"}


def test_church_public_info_comes_from_the_phase_0_answers(client):
    info = client.get("/api/v1/church").json()
    assert info["short_name"] == "MER"
    assert info["cell_label"] == "MER HOME"
    assert info["site"]["address"] == "Rua Clarinia, 35, Guaianases, São Paulo, SP"


def test_foreign_origin_cannot_post(client):
    response = client.post("/api/v1/auth/code/request", json={"email": "a@exemplo.com"}, headers={"Origin": "https://malicioso.example"})
    assert response.status_code == 403
    same = client.post("/api/v1/auth/code/request", json={"email": "a@exemplo.com"}, headers={"Origin": "http://testserver"})
    assert same.status_code == 202


def test_security_headers(client):
    headers = client.get("/api/v1/health").headers
    assert headers["x-frame-options"] == "DENY"
    assert headers["x-content-type-options"] == "nosniff"


def test_dev_key_is_32_bytes():
    assert len(base64.b64decode(DEV_FIELD_KEY)) == 32


def test_field_encryption_roundtrip_and_context_binding():
    token = crypto.encrypt("alergia a amendoim", context="child_profile.allergies:7")
    assert "amendoim" not in token
    assert crypto.decrypt(token, context="child_profile.allergies:7") == "alergia a amendoim"
    with pytest.raises(InvalidTag):
        crypto.decrypt(token, context="child_profile.allergies:8")
    tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
    with pytest.raises((InvalidTag, ValueError)):
        crypto.decrypt(tampered, context="child_profile.allergies:7")
    assert crypto.encrypt("x") != crypto.encrypt("x")  # random keys and nonces


def test_production_refuses_development_secrets():
    with pytest.raises(ValidationError, match="MER_JWT_SECRET"):
        Settings(environment="production", cookie_secure=True)
    with pytest.raises(ValidationError, match="COOKIE_SECURE"):
        Settings(environment="homologation", jwt_secret="a" * 40, field_encryption_key=base64.b64encode(b"k" * 32).decode(), token_pepper="p" * 20)


def test_homologation_sends_only_to_the_allowlist(monkeypatch):
    monkeypatch.setattr(get_settings(), "email_allowlist", "teste@exemplo.com")
    memory_sender.sent.clear()
    assert send_email(Email(to="outro@exemplo.com", subject="s", text="t", html="h")) is False
    assert send_email(Email(to="Teste@exemplo.com", subject="s", text="t", html="h")) is True
    assert [m.to for m in memory_sender.sent] == ["Teste@exemplo.com"]


def test_daily_cap_keeps_room_for_login_codes(monkeypatch):
    monkeypatch.setattr(get_settings(), "email_daily_cap", 201)
    memory_counter.clear()
    assert send_email(Email(to="a@exemplo.com", subject="s", text="t", html="h", bulk=True))
    with pytest.raises(EmailCapReached):
        send_email(Email(to="a@exemplo.com", subject="s", text="t", html="h", bulk=True))  # bulk stops 200 early
    assert send_email(Email(to="a@exemplo.com", subject="s", text="t", html="h"))  # a login code still goes
    memory_counter.clear()


def test_email_rendering_escapes_html():
    text, html = render("Título", ["<script>alert(1)</script>"], highlight="123456")
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "123456" in text and "123456" in html


def test_logs_never_carry_coordinates_or_codes():
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "check-in", None, None)
    record.data = {"lat": -23.54, "lon": -46.4, "nested": {"code": "123456"}, "ok": True}
    line = json.loads(JsonFormatter().format(record))
    assert line["data"] == {"lat": "[removido]", "lon": "[removido]", "nested": {"code": "[removido]"}, "ok": True}
    assert scrub(["a", {"token": "x"}]) == ["a", {"token": "[removido]"}]


def test_outbox_retries_failed_work_with_backoff(db):
    calls = []

    @outbox.handler("teste.falha")
    def failing(_db, payload):
        calls.append(payload)
        raise RuntimeError("servidor de e-mail fora do ar")

    message = outbox.enqueue(db, "teste.falha", {"n": 1})
    assert outbox.process(db, message) is False
    assert message.attempts == 1 and message.processed_at is None and "fora do ar" in message.last_error
    assert message.available_at > message.created_at


def test_outbox_sweep_processes_due_messages(db):
    done = []

    @outbox.handler("teste.ok")
    def ok(_db, payload):
        done.append(payload["n"])

    outbox.enqueue(db, "teste.ok", {"n": 2})
    db.flush()
    assert outbox.sweep(db) >= 1
    assert done == [2]
    assert db.scalars(select(OutboxMessage).where(OutboxMessage.kind == "teste.ok")).one().processed_at is not None
