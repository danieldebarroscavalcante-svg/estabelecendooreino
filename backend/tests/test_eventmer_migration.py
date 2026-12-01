"""EVENTMER migration (M5: F1-29): a small EVENTMER database (SQLite here, MySQL on the day) copied
into the system, with the counts checked and the old QR codes and links still valid."""

import hashlib
import hmac
import uuid
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, select, text

from app.core.config import get_settings
from app.modules.access import service as access
from app.modules.events import migration
from app.modules.events.models import Event, EventCheckin, EventOrder, EventSession, EventTeamMember, Ticket
from app.modules.events.tokens import verify_order_token, verify_qr
from app.modules.identity.models import UserAccount
from tests.conftest import make_account, sign_in

SECRET = "segredo-do-eventmer"
SCHEMA = """
CREATE TABLE organizations (id INTEGER PRIMARY KEY, name TEXT, slug TEXT);
CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT, name TEXT);
CREATE TABLE organization_members (id INTEGER PRIMARY KEY, organization_id INT, user_id INT, role TEXT);
CREATE TABLE events (id INTEGER PRIMARY KEY, public_id TEXT, organization_id INT, slug TEXT, title TEXT, subtitle TEXT, description TEXT,
  venue_name TEXT, venue_address TEXT, status TEXT, max_tickets_per_order INT, checkin_code TEXT, created_at TEXT);
CREATE TABLE event_sessions (id INTEGER PRIMARY KEY, public_id TEXT, event_id INT, name TEXT, starts_at TEXT, doors_open_at TEXT,
  capacity INT, overbooking_percent INT, reserved_count INT);
CREATE TABLE ticket_types (id INTEGER PRIMARY KEY, public_id TEXT, session_id INT, kind TEXT, name TEXT, description TEXT, price NUMERIC,
  quantity INT, reserved_count INT, max_per_order INT, is_priority INT, is_hidden INT, sort_order INT);
CREATE TABLE orders (id INTEGER PRIMARY KEY, public_id TEXT, code TEXT, organization_id INT, event_id INT, buyer_user_id INT, buyer_name TEXT,
  buyer_email TEXT, buyer_phone TEXT, status TEXT, total NUMERIC, source TEXT, consent_at TEXT, cancelled_at TEXT, email_sent_at TEXT,
  is_test INT, created_at TEXT);
CREATE TABLE tickets (id INTEGER PRIMARY KEY, public_id TEXT, order_id INT, ticket_type_id INT, session_id INT, attendee_name TEXT,
  age_group TEXT, accessibility_need TEXT, status TEXT, checked_in_at TEXT, cancelled_at TEXT, created_at TEXT);
CREATE TABLE checkins (id INTEGER PRIMARY KEY, ticket_id INT, session_id INT, operator_user_id INT, operator_name TEXT, method TEXT,
  gate TEXT, device_id TEXT, client_uuid TEXT, checked_in_at TEXT, undone_at TEXT, undone_by_user_id INT, undone_by_name TEXT);
CREATE TABLE waitlist_entries (id INTEGER PRIMARY KEY, public_id TEXT, event_id INT, name TEXT, email TEXT, phone TEXT, quantity INT,
  status TEXT, notified_at TEXT, hold_until TEXT, consent_at TEXT, created_at TEXT);
CREATE TABLE message_templates (id INTEGER PRIMARY KEY, event_id INT, kind TEXT, subject TEXT, heading TEXT, body TEXT, button_label TEXT);
CREATE TABLE broadcasts (id INTEGER PRIMARY KEY, event_id INT, kind TEXT, status TEXT, requested_by TEXT, total INT, sent INT, failed INT,
  finished_at TEXT, created_at TEXT);
CREATE TABLE event_members (id INTEGER PRIMARY KEY, event_id INT, user_id INT, role TEXT);
CREATE TABLE assets (id INTEGER PRIMARY KEY, data BLOB);
"""
EVENT_ID, SESSION_ID, TICKET_A, ORDER_ID = (uuid.uuid4().hex for _ in range(4))


def old_qr(public_id: str) -> str:
    """The QR exactly as EVENTMER signed it."""
    return f"EVM1.{public_id}.{hmac.new(SECRET.encode(), public_id.encode(), hashlib.sha256).hexdigest()[:16]}"


def old_link(public_id: str) -> str:
    return f"{public_id}.{hmac.new(SECRET.encode(), f'order:{public_id}'.encode(), hashlib.sha256).hexdigest()[:24]}"


@pytest.fixture
def source(tmp_path):
    url = f"sqlite:///{tmp_path / 'eventmer.db'}"
    engine = create_engine(url)
    with engine.begin() as conn:
        for statement in SCHEMA.split(";"):
            if statement.strip():
                conn.execute(text(statement))
        rows = [
            "INSERT INTO organizations VALUES (1, 'Igreja', 'igreja')",
            "INSERT INTO users VALUES (1, 'dono@exemplo.com', 'Dono do EVENTMER'), (2, 'porta@exemplo.com', 'Voluntária da Porta'),"
            " (3, 'maria@exemplo.com', 'Maria Souza')",
            "INSERT INTO organization_members VALUES (1, 1, 1, 'owner')",
            f"INSERT INTO events VALUES (1, '{EVENT_ID}', 1, 'cantemos-2026', 'CANTEMOS 2026', NULL, 'Noite de louvor', 'Templo', NULL, 'finished',"
            " 5, 'K7P3QX', '2026-10-01 12:00:00')",
            f"INSERT INTO event_sessions VALUES (1, '{SESSION_ID}', 1, 'Quinta', '2026-11-19 21:30:00', '2026-11-19 21:00:00', 120, 20, 2)",
            f"INSERT INTO ticket_types VALUES (1, '{uuid.uuid4().hex}', 1, 'general', 'Entrada gratuita', NULL, 0, 134, 2, NULL, 0, 0, 1),"
            f" (2, '{uuid.uuid4().hex}', 1, 'priority', 'Prioridade', NULL, 0, 10, 0, NULL, 1, 0, 2)",
            f"INSERT INTO orders VALUES (1, '{ORDER_ID}', 'CAN-7K3P9', 1, 1, 3, 'Maria Souza', 'maria@exemplo.com', '(11) 98888-7777', 'confirmed',"
            " 0, 'instagram', '2026-11-01 10:00:00', NULL, '2026-11-01 10:00:05', 0, '2026-11-01 10:00:00')",
            f"INSERT INTO tickets VALUES (1, '{TICKET_A}', 1, 1, 1, 'Maria Souza', 'adulto', NULL, 'used', '2026-11-19 21:40:00', NULL, '2026-11-01 10:00:00'),"
            f" (2, '{uuid.uuid4().hex}', 1, 1, 1, 'Pedro Souza', 'crianca', NULL, 'valid', NULL, NULL, '2026-11-01 10:00:00')",
            "INSERT INTO checkins VALUES (1, 1, 1, NULL, 'Ana', 'qr', NULL, 'abc', NULL, '2026-11-19 21:40:00', NULL, NULL, NULL)",
            f"INSERT INTO waitlist_entries VALUES (1, '{uuid.uuid4().hex}', 1, 'Paula', 'paula@exemplo.com', NULL, 2, 'expired', NULL, NULL, NULL,"
            " '2026-11-05 09:00:00')",
            "INSERT INTO message_templates VALUES (1, 1, 'confirmation', 'Assunto {evento}', 'Título', 'Texto', 'Botão')",
            "INSERT INTO broadcasts VALUES (1, 1, 'tomorrow', 'done', 'Dono', 1, 1, 0, '2026-11-18 20:00:00', '2026-11-18 19:59:00')",
            "INSERT INTO event_members VALUES (1, 1, 2, 'checkin')",
            "INSERT INTO assets VALUES (1, x'89504e47')",
        ]
        for row in rows:
            conn.execute(text(row))
    engine.dispose()
    return url


@pytest.fixture
def actor(db):
    account = make_account(db, "pastor@exemplo.com", "Pastor Presidente", roles=[("senior_pastor", "church", None)])
    return access.build_context(db, account_id=account.id, person_id=account.person_id, is_member=True, mfa_verified=True, legal_pending=False)


def test_migration_copies_everything_and_checks_the_counts(client, db, source, actor, monkeypatch):
    monkeypatch.setattr(get_settings(), "events_qr_secret", type(get_settings().events_qr_secret)(SECRET))
    report = migration.migrate(db, source, actor)
    assert report.events == ["cantemos-2026"] and report.problems == []
    assert all(src == dst for src, dst in report.counts.values())
    assert report.counts["ingressos"] == (2, 2) and report.counts["entradas"] == (1, 1)
    assert report.sessions == [("Quinta", 2, 2, 1, 1)]
    assert report.images_not_migrated == 1

    # Dates: UTC without time zone became timestamptz; 21:30 UTC is 18:30 in São Paulo.
    session = db.scalar(select(EventSession))
    assert session.starts_at.astimezone(ZoneInfo("America/Sao_Paulo")).hour == 18
    # Public ids kept: the QR and the link sent by EVENTMER still work.
    assert verify_qr(old_qr(TICKET_A)) == TICKET_A
    assert verify_order_token(old_link(ORDER_ID)) == ORDER_ID
    assert client.get(f"/api/v1/public/event-orders/{old_link(ORDER_ID)}").json()["code"] == "CAN-7K3P9"
    assert db.scalar(select(EventCheckin.operator_name)) == "Ana"

    # The team: the owner administers, the event member stays at the reception; both sign in without password.
    levels = {db.scalar(select(UserAccount.email).where(UserAccount.person_id == m.person_id)): m.level for m in db.scalars(select(EventTeamMember))}
    assert levels == {"dono@exemplo.com": "admin", "porta@exemplo.com": "recepcao"}
    # Registrations become people (F1-28).
    order = db.scalar(select(EventOrder))
    assert order.buyer_person_id is not None and all(t.person_id for t in db.scalars(select(Ticket)))
    assert report.linked_orders == 1


def test_running_again_skips_what_exists(db, source, actor):
    migration.migrate(db, source, actor)
    again = migration.migrate(db, source, actor)
    assert again.events == [] and again.skipped == ["cantemos-2026"]
    assert len(list(db.scalars(select(Event)))) == 1


def test_a_count_that_does_not_match_stops_the_migration(db, source, actor, monkeypatch):
    original = migration._copy_event

    def lossy(db_, conn, ev, *args):
        original(db_, conn, ev, *args)
        db_.delete(db_.scalar(select(EventCheckin)))  # one entry lost on the way
        db_.flush()

    monkeypatch.setattr(migration, "_copy_event", lossy)
    with pytest.raises(migration.MigrationError) as error:
        migration.migrate(db, source, actor)
    assert "entradas: 1 no EVENTMER, 0 no sistema" in str(error.value)


def test_migrated_team_member_reaches_the_reception(client, db, source, actor):
    migration.migrate(db, source, actor)
    porta = db.scalar(select(UserAccount).where(UserAccount.email == "porta@exemplo.com"))
    sign_in(client, db, porta)
    assert client.get("/api/v1/event-reception/cantemos-2026/me").json()["name"] == "Voluntária da Porta"
