"""Notification center, Web Push, segmented announcements and bounces (M6: F1-32 to F1-34)."""

from datetime import date, timedelta
from email.message import EmailMessage

import pytest
from pydantic import SecretStr
from sqlalchemy import select

from app.core import email as core_email
from app.core.config import get_settings
from app.core.email import Email, memory_sender, send_email
from app.core.time import local_tz, utcnow
from app.modules.cells import service as cells
from app.modules.giving import service as giving
from app.modules.ministries import service as ministries
from app.modules.ministries.models import Ministry
from app.modules.notifications import service as notifications
from app.modules.notifications.models import Notification, PushSubscription
from app.modules.outbox import service as outbox
from app.modules.people import service as people
from app.modules.privacy import service as privacy
from tests.conftest import make_account, sign_in

ME = "/api/v1/me/notifications"
ANN = "/api/v1/announcements"


@pytest.fixture
def pushes(monkeypatch):
    """Turn Web Push on with fake keys and capture what would go to the browsers."""
    sent = []
    monkeypatch.setattr(get_settings(), "vapid_public_key", "BPublicKeyForTests")
    monkeypatch.setattr(get_settings(), "vapid_private_key", SecretStr("private-key-for-tests"))
    monkeypatch.setattr(notifications, "push_sender", lambda subscription, payload: sent.append((subscription.endpoint, payload)))
    return sent


def consent(db, account):
    privacy.set_consent(db, person_id=account.person_id, purpose="comunicacao", granted=True, given_by_person_id=account.person_id, actor_account_id=None)


def subscribe(client, endpoint="https://push.example.com/abc"):
    return client.post("/api/v1/me/push/subscribe", json={"endpoint": endpoint, "p256dh": "key", "auth": "secret"})


def test_center_unread_and_read(client, db):
    maria = make_account(db, "maria@exemplo.com", "Maria")
    notifications.notify(db, {maria.person_id}, "avisos", "Culto especial", "Domingo às 18h")
    notifications.notify(db, {maria.person_id}, "escalas", "Você foi escalada", "Louvor, domingo")
    sign_in(client, db, maria)
    data = client.get(ME).json()
    assert [i["title"] for i in data["items"]] == ["Você foi escalada", "Culto especial"] and data["unread"] == 2
    assert client.post(f"{ME}/read", json={"id": data["items"][0]["id"]}).json() == {"unread": 1}
    assert client.post(f"{ME}/read", json={}).json() == {"unread": 0}


def test_push_respects_preferences_and_forgets_dead_devices(client, db, pushes):
    maria = make_account(db, "maria@exemplo.com", "Maria")
    sign_in(client, db, maria)
    assert subscribe(client).json() == {"devices": 1}
    assert client.get(ME).json()["push_key"] == "BPublicKeyForTests"
    assert client.post("/api/v1/me/push/test").status_code == 200
    assert pushes[0][0] == "https://push.example.com/abc" and pushes[0][1]["title"] == "Notificações ligadas"

    # Muted topic: still in the center, no push.
    prefs = client.put(f"{ME}/preferences", json={"topics": {"escalas": False}}).json()
    assert prefs["escalas"] is False and prefs["avisos"] is True
    pushes.clear()
    notifications.notify(db, {maria.person_id}, "escalas", "Escala nova", "Louvor")
    outbox.commit(db)
    assert pushes == [] and client.get(ME).json()["unread"] == 2

    # The browser dropped the subscription: it is forgotten.
    def gone(subscription, payload):
        raise notifications.PushGone

    notifications.push_sender = gone
    notifications.notify(db, {maria.person_id}, "avisos", "Aviso", "Texto")
    outbox.commit(db)
    assert db.scalar(select(PushSubscription.id)) is None


def test_whole_church_announcement_reaches_center_and_push_only_with_consent(client, db, pushes):
    secretary = make_account(db, "sec@exemplo.com", "Secretaria", roles=[("secretary", "church", None)])
    yes = make_account(db, "sim@exemplo.com", "Quer Avisos")
    no = make_account(db, "nao@exemplo.com", "Sem Avisos")
    consent(db, yes)
    sign_in(client, db, yes)
    subscribe(client, "https://push.example.com/yes")
    sign_in(client, db, no)
    subscribe(client, "https://push.example.com/no")

    sign_in(client, db, secretary)
    meta = client.get(f"{ANN}/meta").json()
    assert meta["everyone"] is True
    memory_sender.sent.clear()
    body = {"title": "Culto de Natal", "body": "Dia 24, às 19h.\n\nTraga sua família!", "audience": {"everyone": True}, "send_email": True}
    created = client.post(ANN, json=body).json()
    assert created["status"] == "enviado" and created["recipients"] >= 3
    # Center for everyone, push and e-mail only for who consented to "Avisos e comunicados".
    for account in (yes, no):
        assert db.scalar(select(Notification.title).where(Notification.person_id == account.person_id)) == "Culto de Natal"
    assert [endpoint for endpoint, _ in pushes] == ["https://push.example.com/yes"]
    mails = [m for m in memory_sender.sent if m.subject == "Culto de Natal"]
    assert [m.to for m in mails] == ["sim@exemplo.com"] and mails[0].bulk
    # The center shows the whole text and the author.
    sign_in(client, db, no)
    item = client.get(ME).json()["items"][0]
    assert client.get(f"{ME}/{item['id']}").json()["author"] == "Secretaria"


def test_cell_leader_reaches_only_the_cell(client, db):
    cell = cells.save_cell(db, {"name": "MER HOME Guaianases", "meeting_weekday": 3, "meeting_time": "20:00"})
    other = cells.save_cell(db, {"name": "MER HOME Lajeado", "meeting_weekday": 4, "meeting_time": "20:00"})
    leader = make_account(db, "lider@exemplo.com", "Líder", roles=[("cell_leader", "cell", cell.id)])
    member = make_account(db, "membro@exemplo.com", "Membro da Célula")
    outsider = make_account(db, "fora@exemplo.com", "De Fora")
    cells.add_member(db, cell, people.get_person(db, member.person_id))
    cells.add_member(db, other, people.get_person(db, outsider.person_id))
    sign_in(client, db, leader)
    meta = client.get(f"{ANN}/meta").json()
    assert meta["everyone"] is False and [c["name"] for c in meta["cells"]] == ["MER HOME Guaianases"]
    assert client.post(ANN, json={"title": "Para todos", "body": "Texto", "audience": {"everyone": True}}).status_code == 400
    assert client.post(ANN, json={"title": "Outra", "body": "Texto", "audience": {"cells": [str(other.public_id)]}}).status_code == 400
    audience = {"cells": [str(cell.public_id)]}
    assert client.post(f"{ANN}/count", json=audience).json() == {"people": 1}
    assert client.post(ANN, json={"title": "Reunião mudou", "body": "Quinta, na casa da Ana.", "audience": audience}).status_code == 201
    titles = lambda account: list(db.scalars(select(Notification.title).where(Notification.person_id == account.person_id)))  # noqa: E731
    assert titles(member) == ["Reunião mudou"] and titles(outsider) == []
    # A member never writes announcements.
    sign_in(client, db, member)
    assert client.get(f"{ANN}/meta").status_code == 403


def test_ministry_audience_with_age_and_status_filters(client, db):
    ministries.ensure_ministries(db)
    jovens = db.scalar(select(Ministry).where(Ministry.name == "JOVENS CONECTADOS"))
    leader = make_account(db, "lider@exemplo.com", "Líder Jovens", roles=[("ministry_leader", "ministry", jovens.id)])
    young = people.create_person(db, full_name="Jovem Membro", email=None, status_key="membro", birth_date=date(2006, 5, 1))
    older = people.create_person(db, full_name="Mais Velho", email=None, status_key="membro", birth_date=date(1980, 5, 1))
    visitor = people.create_person(db, full_name="Visitante Jovem", email=None, status_key="visitante", birth_date=date(2007, 1, 1))
    for person in (young, older, visitor):
        ministries.add_member(db, jovens, person, [], None)
    sign_in(client, db, leader)
    audience = {"ministries": [str(jovens.public_id)], "statuses": ["membro"], "age_min": 15, "age_max": 30}
    assert client.post(f"{ANN}/count", json=audience).json() == {"people": 1}


def test_scheduled_announcement_goes_when_the_time_comes(client, db):
    secretary = make_account(db, "sec@exemplo.com", "Secretaria", roles=[("secretary", "church", None)])
    sign_in(client, db, secretary)
    later = (utcnow() + timedelta(hours=2)).isoformat()
    created = client.post(ANN, json={"title": "Amanhã", "body": "Lembrete", "audience": {"everyone": True}, "send_at": later}).json()
    assert created["status"] == "agendado" and db.scalar(select(Notification.id)) is None
    assert notifications.send_due(db) == 0
    assert notifications.send_due(db, now=utcnow() + timedelta(hours=3)) == 1
    assert db.scalar(select(Notification.title)) == "Amanhã"
    # Cancelling works only before sending.
    other = client.post(ANN, json={"title": "Depois", "body": "Texto", "audience": {"everyone": True}, "send_at": later}).json()
    assert client.post(f"{ANN}/{other['id']}/cancel").json()["status"] == "cancelado"
    assert client.post(f"{ANN}/{created['id']}/cancel").status_code == 400


def test_schedules_and_receipts_land_in_the_center(client, db):
    giving.ensure_funds(db)
    maria = make_account(db, "maria@exemplo.com", "Maria Souza")
    fund = giving.funds(db)[0]
    donation = giving.start(db, person_id=maria.person_id, fund=fund, amount=giving.parse_amount("50"))
    giving.confirm(db, donation, paid_on=utcnow().astimezone(local_tz()).date(), amount=None, account_id=None)
    item = db.scalar(select(Notification).where(Notification.person_id == maria.person_id))
    assert (item.topic, item.title) == ("contribuicoes", "Contribuição recebida") and "R$ 50,00" in item.body


def test_bounces_are_read_and_bulk_email_skips_them(db, monkeypatch):
    report = EmailMessage()
    report["Subject"] = "Undelivered Mail Returned to Sender"
    report.set_content("This is the mail system.\n\n<sumiu@exemplo.com>: host said: 550 user unknown\n\nnao-responda@estabelecendooreino.com")
    assert notifications.bounced_addresses(report) == {"sumiu@exemplo.com"}
    notifications.record_bounce(db, "Sumiu@Exemplo.com", "550 user unknown")
    monkeypatch.setattr(core_email, "_suppressed", lambda address: address == "sumiu@exemplo.com")
    memory_sender.sent.clear()
    assert send_email(Email(to="sumiu@exemplo.com", subject="Aviso", text="t", html="h", bulk=True)) is False
    # A login code (not bulk) still tries.
    send_email(Email(to="sumiu@exemplo.com", subject="Código", text="t", html="h"))
    assert [m.subject for m in memory_sender.sent] == ["Código"]


def test_deceased_registrations_never_receive_notices(client, db):
    secretary = make_account(db, "sec@exemplo.com", "Secretaria", roles=[("secretary", "church", None)])
    people.create_person(db, full_name="Já Faleceu", email=None, status_key="falecido")
    alive = people.create_person(db, full_name="Está Viva", email=None, status_key="membro")
    sign_in(client, db, secretary)
    ids = notifications.audience_ids(db, {"everyone": True})
    assert alive.id in ids and not any(people.get_person(db, i).full_name == "Já Faleceu" for i in ids)
    assert "falecido" not in [s["key"] for s in client.get(f"{ANN}/meta").json()["statuses"]]
