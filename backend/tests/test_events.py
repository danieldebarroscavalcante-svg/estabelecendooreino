"""Events (M5: F1-27), ported from the EVENTMER tests (test_orders, test_event_settings, test_waitlist,
test_checkin and test_registrations). Same scenarios, against the system's API and roles."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.email import memory_sender
from app.core.time import local_tz, utcnow
from app.modules.events import emails as event_emails
from app.modules.events import service as events
from app.modules.events.models import Event, EventCheckin, EventOrder, EventSession, EventTeamMember, Ticket, TicketType, WaitlistEntry
from app.modules.events.tokens import sign_qr, sign_waitlist_token, verify_qr
from app.modules.ministries import service as ministries
from app.modules.ministries.models import Ministry
from tests.conftest import make_account, sign_in

SLUG = "cantemos-2026"
ORDERS = f"/api/v1/public/events/{SLUG}/orders"
EVENT = f"/api/v1/public/events/{SLUG}"
PANEL = f"/api/v1/events/{SLUG}"
RECEPTION = f"/api/v1/event-reception/{SLUG}"


def local(*args) -> datetime:
    return datetime(*args, tzinfo=local_tz())


def make_event(db, *, capacity=10, overbooking=0, priority=2, reserved=(), status="open", ministry_id=None) -> Event:
    event = Event(slug=SLUG, title="CANTEMOS 2026", venue_name="Templo", status="draft", checkin_code="K7P3QX", ministry_id=ministry_id)
    db.add(event)
    db.flush()
    db.add(EventSession(event_id=event.id, name="Quinta", starts_at=local(2026, 11, 19), capacity=1))
    db.flush()
    events.update_settings(
        db,
        event,
        events.SettingsIn(
            starts_at=local(2026, 11, 19, 18, 30),
            doors_open_at=local(2026, 11, 19, 18, 0),
            capacity=capacity,
            overbooking_percent=overbooking,
            max_tickets_per_order=5,
            priority_quota=priority,
            reserved_quotas=[{"name": n, "quantity": q} for n, q in reserved],
            status=status,
        ),
    )
    return event


def payload(email="maria@example.com", people=("Maria Silva", "João Silva"), **extra):
    return {
        "buyer_name": "Maria Silva",
        "buyer_email": email,
        "buyer_phone": "(11) 99999-0000",
        "attendees": [{"name": n, "age_group": "adulto"} for n in people],
        "consent": True,
        **extra,
    }


def counts(db):
    db.expire_all()
    types = {t.kind: t.reserved_count for t in db.scalars(select(TicketType))}
    return types, db.scalar(select(EventSession.reserved_count))


def staff(client, db, email="sec@exemplo.com", roles=(("secretary", "church", None),)):
    account = make_account(db, email, email.split("@")[0].title(), roles=list(roles))
    sign_in(client, db, account)
    return account


def team(client, db, event, level, email):
    account = make_account(db, email, email.split("@")[0].title(), roles=[("volunteer", "event", event.id)])
    db.add(EventTeamMember(event_id=event.id, person_id=account.person_id, level=level))
    db.flush()
    sign_in(client, db, account)
    return account


def ticket_mails(to=None):
    return [m for m in memory_sender.sent if m.subject.startswith("Seu ingresso") and (to is None or m.to == to)]


# --- public page and registration (test_orders) ---------------------------------------------


def test_public_event_hides_drafts(client, db):
    make_event(db, status="draft")
    assert client.get(EVENT).status_code == 404


def test_public_event_shows_availability_without_reserved_quotas(client, db):
    make_event(db, capacity=10, overbooking=20, priority=2, reserved=[("Coral", 3)])
    body = client.get(EVENT).json()
    # 10 + 20% = 12 accepted; 3 reserved stay out of the public registration
    assert body["available"] == 9
    assert body["priority_available"] == 2
    assert datetime.fromisoformat(body["starts_at"]) == local(2026, 11, 19, 18, 30)


def test_family_registration_creates_tickets_and_sends_email(client, db):
    make_event(db)
    response = client.post(ORDERS, json=payload(people=("Maria", "João", "Ana")))
    assert response.status_code == 201
    body = response.json()
    assert body["code"].startswith("CAN-")
    assert [t["attendee_name"] for t in body["tickets"]] == ["Maria", "João", "Ana"]
    assert all(verify_qr(t["qr"]) == t["id"] for t in body["tickets"])
    assert body["email_sent"] is True
    assert body["event"]["available"] == 10 - 3
    [message] = ticket_mails()
    assert message.to == "maria@example.com"
    assert len(message.attachments) == 3  # one QR per person
    assert all(a.cid and a.content_type == "image/png" for a in message.attachments)
    assert body["token"] in message.html


def test_priority_attendees_use_priority_quota(client, db):
    make_event(db, priority=2)
    data = payload(people=("Maria", "Vovó Rosa"))
    data["attendees"][1].update(priority=True, age_group="idoso", accessibility_need="Cadeirante")
    body = client.post(ORDERS, json=data).json()
    assert [t["priority"] for t in body["tickets"]] == [False, True]
    types, session_total = counts(db)
    assert types["priority"] == 1 and types["general"] == 1 and session_total == 2


def test_priority_falls_back_to_general_when_quota_is_full(client, db):
    make_event(db, priority=1)
    data = payload(people=("Ana", "Bia"))
    for attendee in data["attendees"]:
        attendee["priority"] = True
    body = client.post(ORDERS, json=data).json()
    assert all(t["priority"] for t in body["tickets"])  # still marked for the reception
    types, _ = counts(db)
    assert types["priority"] == 0 and types["general"] == 2


def test_cannot_exceed_capacity(client, db):
    make_event(db, capacity=4, priority=0)
    assert client.post(ORDERS, json=payload("a@x.com", ("Ana", "Bia", "Caio"))).status_code == 201
    response = client.post(ORDERS, json=payload("b@x.com", ("Davi", "Eva")))
    assert response.status_code == 409 and "Restam apenas 1" in response.json()["detail"]["message"]
    assert client.post(ORDERS, json=payload("c@x.com", ("Davi",))).status_code == 201
    assert client.post(ORDERS, json=payload("d@x.com", ("Fábio",))).json()["detail"]["message"] == "Inscrições esgotadas."
    types, session_total = counts(db)
    assert types["general"] == 4 and session_total == 4


def test_overbooking_margin_allows_more_registrations_than_seats(client, db):
    make_event(db, capacity=4, overbooking=50, priority=0)
    assert client.post(ORDERS, json=payload("a@x.com", ("Ana", "Bia", "Caio"))).status_code == 201
    assert client.post(ORDERS, json=payload("b@x.com", ("Davi", "Eva", "Fábio"))).status_code == 201
    assert client.post(ORDERS, json=payload("c@x.com", ("Gabi",))).status_code == 409


def test_limit_per_order_and_one_order_per_email(client, db):
    make_event(db)
    assert client.post(ORDERS, json=payload(people=[f"P{i}" for i in range(6)])).status_code == 422
    assert client.post(ORDERS, json=payload()).status_code == 201
    again = client.post(ORDERS, json=payload(email="MARIA@example.com"))
    assert again.status_code == 409 and "Já existe uma inscrição" in again.json()["detail"]["message"]


def test_registration_requires_open_status_and_consent(client, db):
    event = make_event(db, status="published")
    assert client.post(ORDERS, json=payload()).status_code == 409
    event.status = "open"
    db.flush()
    assert client.post(ORDERS, json=payload(consent=False)).status_code == 422


def test_honeypot_blocks_bots(client, db):
    make_event(db)
    assert client.post(ORDERS, json=payload(website="spam")).status_code == 400
    assert db.scalar(select(EventOrder.id)) is None


def test_email_failure_keeps_the_registration(client, db, monkeypatch):
    make_event(db)

    def fail(message):
        raise ConnectionError("servidor de e-mail fora do ar")

    monkeypatch.setattr(event_emails, "send_email", fail)
    response = client.post(ORDERS, json=payload())
    assert response.status_code == 201 and response.json()["email_sent"] is False


def test_view_and_cancel_one_ticket_then_all(client, db):
    make_event(db)
    body = client.post(ORDERS, json=payload(people=("Maria", "João"))).json()
    token = body["token"]
    assert client.get(f"/api/v1/public/event-orders/{token}").json()["code"] == body["code"]
    assert client.get("/api/v1/public/event-orders/forjado.123").status_code == 404

    joao = body["tickets"][1]["id"]
    after = client.post(f"/api/v1/public/event-orders/{token}/cancel", json={"ticket_ids": [joao]}).json()
    assert [t["status"] for t in after["tickets"]] == ["valid", "cancelled"]
    assert after["tickets"][1]["qr"] is None and after["status"] == "confirmed"
    assert counts(db)[1] == 1

    final = client.post(f"/api/v1/public/event-orders/{token}/cancel", json={"ticket_ids": []}).json()
    assert final["status"] == "cancelled"
    types, session_total = counts(db)
    assert types["general"] == 0 and session_total == 0
    # The seat is back: the same e-mail may register again.
    assert client.post(ORDERS, json=payload()).status_code == 201


def test_used_ticket_cannot_be_cancelled(client, db):
    make_event(db)
    body = client.post(ORDERS, json=payload(people=("Maria",))).json()
    db.scalar(select(Ticket)).status = "used"
    db.flush()
    assert client.post(f"/api/v1/public/event-orders/{body['token']}/cancel", json={}).status_code == 409


def test_resend_is_generic_and_sends_only_when_registered(client, db):
    make_event(db)
    client.post(ORDERS, json=payload())
    memory_sender.sent.clear()
    unknown = client.post(f"{EVENT}/resend", json={"email": "ninguem@example.com"})
    known = client.post(f"{EVENT}/resend", json={"email": "maria@example.com"})
    assert unknown.status_code == known.status_code == 202
    assert unknown.json() == known.json()
    assert [m.to for m in ticket_mails()] == ["maria@example.com"]


def test_settings_can_open_registrations_and_set_venue(client, db):
    make_event(db, status="draft")
    staff(client, db)
    current = client.get(PANEL).json()
    data = {
        **{
            k: current[k]
            for k in ("starts_at", "doors_open_at", "capacity", "overbooking_percent", "max_tickets_per_order", "priority_quota", "reserved_quotas")
        },
        "status": "open",
        "venue_name": "Igreja Estabelecendo o Reino",
        "venue_address": "Rua Exemplo, 123, São Paulo/SP",
    }
    body = client.put(PANEL, json=data).json()
    assert body["status"] == "open" and body["venue_name"] == "Igreja Estabelecendo o Reino"
    assert client.get(EVENT).json()["venue_address"] == "Rua Exemplo, 123, São Paulo/SP"


# --- settings (test_event_settings) ---------------------------------------------------------

BASE = {
    "starts_at": "2026-11-19T18:30:00",
    "doors_open_at": "2026-11-19T18:00:00",
    "capacity": 120,
    "overbooking_percent": 20,
    "max_tickets_per_order": 5,
    "priority_quota": 10,
    "reserved_quotas": [],
}


def put(client, **changes):
    return client.put(PANEL, json={**BASE, **changes})


@pytest.fixture
def big_event(client, db):
    event = make_event(db, status="draft")
    staff(client, db)
    assert put(client).status_code == 200
    return event


def test_defaults_give_144_registrations_and_times_are_kept_in_utc(client, db, big_event):
    body = client.get(PANEL).json()
    assert body["registration_limit"] == 144
    assert body["general"]["quantity"] == 134 and body["priority"]["quantity"] == 10
    assert datetime.fromisoformat(body["starts_at"]) == local(2026, 11, 19, 18, 30)
    session = db.scalar(select(EventSession))
    db.refresh(session)
    assert session.starts_at.astimezone(local_tz()).hour == 18 and session.starts_at.utcoffset() == timedelta(0)


def test_limits_can_go_up_and_down(client, big_event):
    body = put(client, max_tickets_per_order=8, priority_quota=20).json()
    assert (body["max_tickets_per_order"], body["priority"]["quantity"], body["general"]["quantity"]) == (8, 20, 124)
    body = put(client, max_tickets_per_order=2, priority_quota=0).json()
    assert (body["max_tickets_per_order"], body["general"]["quantity"]) == (2, 144)


def test_custom_reserved_quotas_are_created_updated_and_removed(client, big_event):
    body = put(client, reserved_quotas=[{"name": "Família do coral", "quantity": 15}, {"name": "Equipe e convidados", "quantity": 5}]).json()
    assert [q["name"] for q in body["reserved_quotas"]] == ["Família do coral", "Equipe e convidados"]
    assert body["general"]["quantity"] == 144 - 10 - 20
    coral = body["reserved_quotas"][0]
    body = put(client, reserved_quotas=[{"id": coral["id"], "name": "Coral", "quantity": 25}]).json()
    assert body["reserved_quotas"] == [{"id": coral["id"], "name": "Coral", "quantity": 25, "issued": 0}]
    assert body["general"]["quantity"] == 144 - 10 - 25


def test_overbooking_margin_changes_total(client, big_event):
    body = put(client, overbooking_percent=50).json()
    assert (body["registration_limit"], body["capacity"]) == (180, 120)


def test_quotas_cannot_exceed_total(client, big_event):
    response = put(client, priority_quota=100, overbooking_percent=0, reserved_quotas=[{"name": "Coral", "quantity": 30}])
    assert response.status_code == 422 and "ultrapassam" in response.json()["detail"]["message"]


def test_cannot_shrink_below_issued(client, db, big_event):
    db.scalar(select(TicketType).where(TicketType.kind == "priority")).reserved_count = 8
    db.flush()
    response = put(client, priority_quota=5)
    assert response.status_code == 422 and "já emitidos" in response.json()["detail"]["message"]


def test_doors_must_open_before_start(client, big_event):
    assert put(client, doors_open_at="2026-11-19T19:00:00").status_code == 422


def test_levels_of_the_event_team(client, db, big_event):
    team(client, db, big_event, "recepcao", "porta@exemplo.com")
    assert client.get(f"{PANEL}/registrations").status_code == 403  # reception does not see contacts
    assert put(client).status_code == 403
    team(client, db, big_event, "producao", "prod@exemplo.com")
    assert client.get(PANEL).status_code == 200
    assert put(client).status_code == 403
    # Someone outside the team does not even see the event.
    staff(client, db, "membro@exemplo.com", roles=())
    assert client.get("/api/v1/events").status_code == 403


def test_list_events_and_create(client, db, big_event):
    items = client.get("/api/v1/events").json()["items"]
    assert [(i["slug"], i["level"], i["registration_limit"], i["registered"]) for i in items] == [(SLUG, "admin", 144, 0)]
    created = client.post("/api/v1/events", json={"title": "Conferência de Jovens", "starts_at": "2027-03-20T19:00:00", "capacity": 300}).json()
    assert created["slug"] == "conferencia-de-jovens" and created["status"] == "draft" and created["registration_limit"] == 300


def test_ministry_leader_manages_only_events_of_the_ministry(client, db):
    ministries.ensure_ministries(db)
    jovens = db.scalar(select(Ministry).where(Ministry.name == "JOVENS CONECTADOS"))
    louvor = db.scalar(select(Ministry).where(Ministry.name == "LOUVOR MER"))
    make_event(db, ministry_id=louvor.id)
    staff(client, db, "lider@exemplo.com", roles=(("ministry_leader", "ministry", jovens.id),))
    data = client.get("/api/v1/events").json()
    assert data["items"] == [] and data["ministry_required"] is True
    assert [m["name"] for m in data["ministries"]] == ["JOVENS CONECTADOS"]
    assert client.get(PANEL).status_code == 404
    assert client.post("/api/v1/events", json={"title": "Acampamento", "starts_at": "2027-01-10T08:00:00", "capacity": 80}).status_code == 403
    created = client.post(
        "/api/v1/events", json={"title": "Acampamento", "starts_at": "2027-01-10T08:00:00", "capacity": 80, "ministry_id": str(jovens.public_id)}
    ).json()
    assert created["ministry"] == "JOVENS CONECTADOS" and created["level"] == "admin"


def test_treasury_sees_totals_only(client, db, big_event):
    staff(client, db, "tes@exemplo.com", roles=(("treasurer", "church", None),))
    assert client.get(PANEL).json()["registration_limit"] == 144
    assert client.get(f"{PANEL}/registrations").status_code == 403
    assert client.get(f"{PANEL}/attendees").status_code == 403


# --- waiting list (test_waitlist) -----------------------------------------------------------


def join(client, email, quantity=1, name="Fila Silva"):
    return client.post(f"{EVENT}/waitlist", json={"name": name, "email": email, "quantity": quantity, "consent": True})


def fill(client, n_people=4):
    return client.post(ORDERS, json=payload(email="cheio@x.com", people=[f"Pessoa {i}" for i in range(n_people)])).json()


def waitlist_mails():
    return [m for m in memory_sender.sent if m.subject.startswith(("Lista de espera", "Abriu vaga"))]


def test_cannot_join_while_seats_are_available(client, db):
    make_event(db, capacity=4, priority=0)
    response = join(client, "a@x.com")
    assert response.status_code == 409 and "Ainda há vagas" in response.json()["detail"]["message"]


def test_join_when_sold_out_returns_position_and_is_idempotent(client, db):
    make_event(db, capacity=4, priority=0)
    fill(client)
    first = join(client, "a@x.com", 2).json()
    second = join(client, "b@x.com").json()
    again = join(client, "A@x.com").json()
    assert (first["position"], second["position"]) == (1, 2)
    assert again == {"position": 1, "quantity": 2, "already": True}
    assert [m.subject for m in waitlist_mails()] == ["Lista de espera · CANTEMOS 2026"] * 2
    assert client.get(EVENT).json()["waitlist_waiting"] == 2


def test_cancellation_invites_next_and_holds_the_seats(client, db):
    make_event(db, capacity=4, priority=0)
    order = fill(client)
    join(client, "a@x.com", 2)
    join(client, "b@x.com", 1)
    memory_sender.sent.clear()

    # Two people cancel: the first in line (2 people) is called.
    ids = [t["id"] for t in order["tickets"][:2]]
    client.post(f"/api/v1/public/event-orders/{order['token']}/cancel", json={"ticket_ids": ids})
    invites = waitlist_mails()
    assert [m.to for m in invites] == ["a@x.com"] and invites[0].subject.startswith("Abriu vaga!")
    entry = db.scalar(select(WaitlistEntry).where(WaitlistEntry.email == "a@x.com"))
    token = sign_waitlist_token(str(entry.public_id))
    assert token in invites[0].html

    # The public does not see the held seats...
    public = client.get(EVENT).json()
    assert public["available"] == 0 and public["invite"] is None
    blocked = client.post(ORDERS, json=payload(email="intruso@x.com", people=("Intruso",)))
    assert blocked.json()["detail"]["message"] == "Inscrições esgotadas."

    # ...but whoever has the link sees them and registers.
    invited_view = client.get(EVENT, params={"lista": token}).json()
    assert invited_view["available"] == 2 and invited_view["invite"]["quantity"] == 2
    assert client.post(ORDERS, json=payload(email="a@x.com", people=("Ana", "Beto"), waitlist_token=token)).status_code == 201
    db.refresh(entry)
    assert entry.status == "registered"


def test_expired_hold_passes_to_next(client, db):
    make_event(db, capacity=4, priority=0)
    order = fill(client)
    join(client, "a@x.com", 1)
    join(client, "b@x.com", 1)
    client.post(f"/api/v1/public/event-orders/{order['token']}/cancel", json={"ticket_ids": [order["tickets"][0]["id"]]})
    first = db.scalar(select(WaitlistEntry).where(WaitlistEntry.email == "a@x.com"))
    first.hold_until = utcnow() - timedelta(minutes=1)  # the 24 h are over
    db.flush()
    memory_sender.sent.clear()

    client.get(EVENT)  # opening the page passes the expired seat on
    db.refresh(first)
    assert first.status == "expired"
    assert [m.to for m in waitlist_mails()] == ["b@x.com"]
    assert client.get(EVENT, params={"lista": sign_waitlist_token(str(first.public_id))}).json()["invite"] is None


def test_worker_sweep_also_passes_expired_holds_on(client, db):
    make_event(db, capacity=1, priority=0)
    order = client.post(ORDERS, json=payload(email="cheio@x.com", people=("Só",))).json()
    join(client, "a@x.com")
    join(client, "b@x.com")
    client.post(f"/api/v1/public/event-orders/{order['token']}/cancel", json={})
    first = db.scalar(select(WaitlistEntry).where(WaitlistEntry.email == "a@x.com"))
    first.hold_until = utcnow() - timedelta(minutes=1)
    db.flush()
    assert events.sweep(db) == 1
    assert db.scalar(select(WaitlistEntry.status).where(WaitlistEntry.email == "b@x.com")) == "notified"


def test_larger_group_waits_while_smaller_fits(client, db):
    make_event(db, capacity=4, priority=0)
    order = fill(client)
    join(client, "grupo@x.com", 3)
    join(client, "sozinho@x.com", 1)
    memory_sender.sent.clear()
    client.post(f"/api/v1/public/event-orders/{order['token']}/cancel", json={"ticket_ids": [order["tickets"][0]["id"]]})
    assert [m.to for m in waitlist_mails()] == ["sozinho@x.com"]


def test_admin_sees_queue_and_can_notify_after_raising_capacity(client, db):
    make_event(db, capacity=4, priority=0)
    fill(client)
    join(client, "a@x.com", 2)
    staff(client, db)
    rows = client.get(f"{PANEL}/waitlist").json()
    assert rows[0]["position"] == 1 and rows[0]["email"] == "a@x.com"
    settings = client.get(PANEL).json()
    body = {
        k: settings[k] for k in ("starts_at", "doors_open_at", "capacity", "overbooking_percent", "max_tickets_per_order", "priority_quota", "reserved_quotas")
    }
    body["capacity"] = 6
    memory_sender.sent.clear()
    client.put(PANEL, json=body)
    assert [m.to for m in waitlist_mails()] == ["a@x.com"]  # more seats call the list
    assert client.post(f"{PANEL}/waitlist/notify").json() == {"notified": 0, "free_seats": 0}


# --- reception (test_checkin) ---------------------------------------------------------------


def volunteer(client, name="Ana", code="k7p3qx"):
    response = client.post(f"{RECEPTION}/login", json={"code": code, "name": name})
    assert response.status_code == 200, response.text
    return {"X-Reception-Token": response.json()["token"]}


def register(client, email="maria@example.com", people=("Maria", "João", "Vovó Rosa")):
    data = payload(email=email, people=people)
    data["attendees"][-1]["priority"] = True
    return client.post(ORDERS, json=data).json()


def test_volunteer_login_requires_correct_code(client, db):
    make_event(db)
    assert client.post(f"{RECEPTION}/login", json={"code": "ERRADO", "name": "Ana"}).status_code == 401
    me = client.get(f"{RECEPTION}/me", headers=volunteer(client)).json()
    assert me == {"name": "Ana", "event_slug": SLUG, "event_title": "CANTEMOS 2026", "can_undo_any": False}


def test_regenerating_code_logs_out_volunteers(client, db):
    make_event(db)
    headers = volunteer(client)
    staff(client, db)
    new = client.post(f"{PANEL}/reception/code").json()
    assert new["code"] != "K7P3QX" and len(new["code"]) == 6
    client.cookies.clear()
    assert client.get(f"{RECEPTION}/summary", headers=headers).status_code == 401
    volunteer(client, code=new["code"])


def test_scan_ok_then_already_then_family(client, db):
    make_event(db)
    order = register(client)
    headers = volunteer(client)
    maria = order["tickets"][0]
    first = client.post(f"{RECEPTION}/scan", json={"qr": maria["qr"]}, headers=headers).json()
    assert first["result"] == "ok" and first["ticket"]["name"] == "Maria"
    assert (first["summary"]["present"], first["summary"]["registered"]) == (1, 3)
    assert {t["name"]: t["status"] for t in first["order"]["tickets"]} == {"Maria": "used", "João": "valid", "Vovó Rosa": "valid"}

    again = client.post(f"{RECEPTION}/scan", json={"qr": maria["qr"]}, headers=headers).json()
    assert again["result"] == "already" and again["message"].startswith("Já entrou às ") and again["message"].endswith("por Ana")

    brief = client.post(f"{RECEPTION}/orders/{order['code']}/checkin", headers=headers).json()
    assert all(t["status"] == "used" for t in brief["tickets"])
    summary = client.get(f"{RECEPTION}/summary", headers=headers).json()
    assert (summary["present"], summary["priority_present"]) == (3, 1)


def test_invalid_and_cancelled_tickets(client, db):
    make_event(db)
    order = register(client)
    headers = volunteer(client)
    assert client.post(f"{RECEPTION}/scan", json={"qr": "EVM1.abc.0000"}, headers=headers).json()["result"] == "invalid"
    assert client.post(f"{RECEPTION}/scan", json={"qr": "https://exemplo.com"}, headers=headers).json()["result"] == "invalid"
    joao = order["tickets"][1]
    client.post(f"/api/v1/public/event-orders/{order['token']}/cancel", json={"ticket_ids": [joao["id"]]})
    cancelled = client.post(f"{RECEPTION}/scan", json={"qr": joao["qr"]}, headers=headers).json()
    assert cancelled["result"] == "cancelled" and cancelled["summary"]["registered"] == 2


def test_ticket_from_another_event_is_rejected(client, db):
    make_event(db)
    other = Event(slug="outro", title="Outro", status="open")
    db.add(other)
    db.flush()
    session = EventSession(event_id=other.id, name="X", starts_at=local(2026, 12, 1), capacity=5)
    db.add(session)
    db.flush()
    ticket_type = TicketType(session_id=session.id, name="Geral", quantity=5, reserved_count=0)
    order = EventOrder(code="OUT-AAAAA", event_id=other.id, buyer_name="X", buyer_email="x@x.com")
    db.add_all([ticket_type, order])
    db.flush()
    ticket = Ticket(order_id=order.id, ticket_type_id=ticket_type.id, session_id=session.id, attendee_name="X")
    db.add(ticket)
    db.flush()
    result = client.post(f"{RECEPTION}/scan", json={"qr": sign_qr(str(ticket.public_id))}, headers=volunteer(client))
    assert result.json()["result"] == "other_event"


def test_search_by_attendee_buyer_or_code_without_contact_data(client, db):
    make_event(db)
    order = register(client)
    register(client, email="pedro@example.com", people=("Pedro Lima",))
    headers = volunteer(client)
    assert [o["code"] for o in client.get(f"{RECEPTION}/search", params={"q": "joao"}, headers=headers).json()] == [order["code"]]
    by_code = client.get(f"{RECEPTION}/search", params={"q": order["code"].lower()}, headers=headers)
    assert len(by_code.json()) == 1 and "maria@example.com" not in by_code.text  # the volunteer sees no e-mail
    assert client.get(f"{RECEPTION}/search", params={"q": "lima"}, headers=headers).json()[0]["buyer_name"] == "Maria Silva"


def test_volunteer_undoes_only_own_checkin_staff_undoes_any(client, db):
    make_event(db)
    order = register(client)
    ana, bia = volunteer(client, "Ana"), volunteer(client, "Bia")
    maria = order["tickets"][0]
    client.post(f"{RECEPTION}/scan", json={"qr": maria["qr"]}, headers=ana)
    assert client.post(f"{RECEPTION}/tickets/{maria['id']}/undo", headers=bia).status_code == 403
    assert client.post(f"{RECEPTION}/tickets/{maria['id']}/undo", headers=ana).status_code == 200
    client.post(f"{RECEPTION}/scan", json={"qr": maria["qr"]}, headers=bia)
    staff(client, db, "coord@exemplo.com")
    brief = client.post(f"{RECEPTION}/tickets/{maria['id']}/undo").json()
    assert brief["tickets"][0]["status"] == "valid"
    history = list(db.scalars(select(EventCheckin).order_by(EventCheckin.id)))
    assert [(c.operator_name, c.undone_by_name) for c in history] == [("Ana", "Ana"), ("Bia", "Coord")]


def test_staff_login_works_for_reception_but_not_strangers(client, db):
    make_event(db)
    staff(client, db)
    assert client.get(f"{RECEPTION}/me").json()["can_undo_any"] is True
    client.cookies.clear()
    assert client.get(f"{RECEPTION}/summary").status_code == 401
    staff(client, db, "estranho@exemplo.com", roles=())
    assert client.get(f"{RECEPTION}/summary").status_code == 403


def test_attendee_export_for_staff_only(client, db):
    event = make_event(db)
    register(client)
    staff(client, db)
    assert [r["attendee_name"] for r in client.get(f"{PANEL}/attendees").json()] == ["Maria", "João", "Vovó Rosa"]
    csv = client.get(f"{PANEL}/attendees.csv")
    assert csv.status_code == 200
    text = csv.content.decode("utf-8-sig")
    assert text.splitlines()[0].startswith("Inscrição;Responsável;E-mail") and "Vovó Rosa" in text and "Sim" in text
    team(client, db, event, "recepcao", "recepcao@exemplo.com")
    assert client.get(f"{PANEL}/attendees").status_code == 403
    # Production reads on screen; the spreadsheet stays with the secretariat and the senior pastor.
    team(client, db, event, "producao", "producao@exemplo.com")
    assert client.get(f"{PANEL}/attendees").status_code == 200
    assert client.get(f"{PANEL}/attendees.csv").status_code == 403


# --- registrations screen (test_registrations) ----------------------------------------------

REGS = f"{PANEL}/registrations"


def test_lists_registrations_grouped_by_family_newest_first(client, db):
    make_event(db)
    first = client.post(ORDERS, json=payload()).json()
    second = client.post(ORDERS, json=payload(email="ana@example.com", people=("Ana Souza",))).json()
    staff(client, db)
    regs = client.get(REGS).json()
    assert [r["code"] for r in regs] == [second["code"], first["code"]]
    maria = regs[1]
    assert (maria["buyer_email"], maria["buyer_phone"], maria["status"], maria["is_test"]) == ("maria@example.com", "(11) 99999-0000", "confirmed", False)
    assert [t["attendee_name"] for t in maria["tickets"]] == ["Maria Silva", "João Silva"]


def test_fix_contact_and_names(client, db):
    make_event(db)
    order = client.post(ORDERS, json=payload()).json()
    other = client.post(ORDERS, json=payload(email="ana@example.com", people=("Ana Souza",))).json()
    staff(client, db)
    joao = order["tickets"][1]["id"]
    body = {
        "buyer_name": "  Maria   da Silva ",
        "buyer_email": "Maria.Nova@Example.com",
        "buyer_phone": "",
        "attendees": [{"id": joao, "name": "João Pedro Silva"}],
    }
    data = client.put(f"{REGS}/{order['code']}", json=body).json()
    assert (data["buyer_name"], data["buyer_email"], data["buyer_phone"]) == ("Maria da Silva", "maria.nova@example.com", None)
    assert data["tickets"][1]["attendee_name"] == "João Pedro Silva"
    # The new e-mail follows the one-registration-per-e-mail rule.
    body["buyer_email"] = "ana@example.com"
    response = client.put(f"{REGS}/{order['code']}", json=body)
    assert response.status_code == 409 and other["code"] in response.json()["detail"]["message"]


def test_resend_and_cancel_one_person_then_all(client, db):
    make_event(db)
    order = client.post(ORDERS, json=payload()).json()
    staff(client, db)
    memory_sender.sent.clear()
    assert client.post(f"{REGS}/{order['code']}/resend").status_code == 200
    assert [m.to for m in ticket_mails()] == ["maria@example.com"]
    joao = order["tickets"][1]["id"]
    assert [t["status"] for t in client.post(f"{REGS}/{order['code']}/cancel", json={"ticket_ids": [joao]}).json()["tickets"]] == ["valid", "cancelled"]
    assert client.post(f"{REGS}/{order['code']}/cancel", json={"ticket_ids": []}).json()["status"] == "cancelled"
    assert client.post(f"{REGS}/{order['code']}/resend").status_code == 409


def test_registration_permissions_by_level(client, db):
    event = make_event(db)
    order = client.post(ORDERS, json=payload()).json()
    team(client, db, event, "producao", "prod@exemplo.com")
    assert client.get(REGS).status_code == 200
    assert client.post(f"{REGS}/{order['code']}/resend").status_code == 200
    assert client.post(f"{REGS}/{order['code']}/cancel", json={"ticket_ids": []}).status_code == 403
    assert client.post(f"{REGS}/XXX-00000/resend").status_code == 404
    team(client, db, event, "recepcao", "porta@exemplo.com")
    assert client.get(REGS).status_code == 403


# --- tokens (test_security) -----------------------------------------------------------------


def test_qr_and_links_are_signed():
    qr = sign_qr("abc")
    assert qr.startswith("EVM1.abc.") and verify_qr(qr) == "abc"
    assert verify_qr(qr[:-1] + ("0" if qr[-1] != "0" else "1")) is None
    assert verify_qr("EVM2.abc.0000") is None


def test_configured_secret_keeps_eventmer_links_valid(monkeypatch):
    """With EVENTMER's QR_SECRET copied over, QR codes already sent stay valid (same HMAC)."""
    import hashlib
    import hmac

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "events_qr_secret", type(get_settings().events_qr_secret)("segredo-antigo"))
    expected = hmac.new(b"segredo-antigo", b"abc", hashlib.sha256).hexdigest()[:16]
    assert sign_qr("abc") == f"EVM1.abc.{expected}"
