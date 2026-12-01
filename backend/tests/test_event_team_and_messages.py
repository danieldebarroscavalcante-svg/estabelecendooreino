"""Events, second delivery (M5: F1-27), ported from the EVENTMER tests test_messages_identity,
test_broadcasts_stats, test_test_registration and test_team."""

from sqlalchemy import select

from app.core.email import memory_sender
from app.modules.events import emails as event_emails
from app.modules.events.models import EventCheckin, EventOrder, EventTeamMember
from app.modules.people import service as people
from tests.conftest import make_account, sign_in
from tests.test_events import EVENT, ORDERS, PANEL, RECEPTION, counts, make_event, payload, staff, team

MSG = f"{PANEL}/messages"
TEXTS = {
    "subject": "Olá {nome}, seu lugar no {evento} ({codigo})",
    "heading": "Tudo certo, {nome}!",
    "body": "Linha 1 com {data}.\n\nLinha 2 com {hora}.",
    "button_label": "Abrir ingressos",
}


# --- messages (test_messages_identity) ------------------------------------------------------


def test_lists_all_messages_with_defaults_and_fields(client, db):
    make_event(db)
    staff(client, db)
    items = client.get(MSG).json()
    assert [i["kind"] for i in items] == ["confirmation", "reminder_confirm", "reminder_tomorrow", "waitlist_joined", "waitlist_invite"]
    confirmation = items[0]
    assert confirmation["custom"] is False and confirmation["subject"] == "Seu ingresso · {evento} · {codigo}"
    assert {"key": "codigo", "label": "Código da inscrição"} in confirmation["fields"]
    assert {"key": "prazo", "label": "Prazo da vaga guardada"} in items[-1]["fields"]


def test_preview_renders_live_draft_with_sample_data(client, db):
    make_event(db)
    staff(client, db)
    preview = client.post(f"{MSG}/confirmation/preview", json=TEXTS).json()
    assert preview["subject"] == "Olá Maria, seu lugar no CANTEMOS 2026 (CAN-EXEMP)"
    assert "Tudo certo, Maria!" in preview["html"] and "data:image/png;base64," in preview["html"]  # sample QR embedded
    waitlist = client.post(f"{MSG}/waitlist_invite/preview", json={**TEXTS, "body": "Vaga até {prazo} para {pessoas}."}).json()
    assert "Vaga até " in waitlist["html"] and "para 2." in waitlist["html"]


def test_saved_template_is_used_on_real_email_and_can_be_reset(client, db):
    make_event(db)
    staff(client, db)
    assert client.put(f"{MSG}/confirmation", json=TEXTS).json()["custom"] is True
    memory_sender.sent.clear()
    order = client.post(ORDERS, json=payload()).json()
    [mail] = [m for m in memory_sender.sent if m.to == "maria@example.com"]
    assert mail.subject == f"Olá Maria, seu lugar no CANTEMOS 2026 ({order['code']})" and "Abrir ingressos" in mail.html
    reset = client.delete(f"{MSG}/confirmation").json()
    assert reset["custom"] is False and reset["subject"].startswith("Seu ingresso")


def test_send_test_message_to_myself(client, db):
    make_event(db)
    staff(client, db)
    memory_sender.sent.clear()
    assert client.post(f"{MSG}/reminder_tomorrow/test", json=TEXTS).json() == {"sent_to": "sec@exemplo.com"}
    [mail] = memory_sender.sent
    assert mail.to == "sec@exemplo.com" and mail.subject.startswith("[TESTE] ") and mail.attachments  # sample QR inline


def test_production_can_preview_but_not_save(client, db):
    event = make_event(db)
    team(client, db, event, "producao", "producao@exemplo.com")
    assert client.post(f"{MSG}/confirmation/preview", json=TEXTS).status_code == 200
    assert client.put(f"{MSG}/confirmation", json=TEXTS).status_code == 403
    assert client.post(f"{MSG}/inexistente/preview", json=TEXTS).status_code == 404


def test_title_and_theme_show_on_the_public_page(client, db):
    make_event(db)
    staff(client, db)
    current = client.get(PANEL).json()
    keep = {
        k: current[k] for k in ("starts_at", "doors_open_at", "capacity", "overbooking_percent", "max_tickets_per_order", "priority_quota", "reserved_quotas")
    }
    body = client.put(PANEL, json={**keep, "title": " CANTEMOS  2026 ", "subtitle": "O maior presente"}).json()
    assert body["title"] == "CANTEMOS 2026"
    assert client.get(EVENT).json()["subtitle"] == "O maior presente"


# --- reminders and numbers (test_broadcasts_stats) ------------------------------------------


def _three_registrations(client):
    a = client.post(ORDERS, json=payload("a@x.com", ("Ana", "Bia"), source="instagram")).json()
    client.post(ORDERS, json=payload("b@x.com", ("Caio",)))
    c = client.post(ORDERS, json=payload("c@x.com", ("Davi",))).json()
    client.post(f"/api/v1/public/event-orders/{c['token']}/cancel", json={})
    return a


def test_reminder_goes_to_active_registrations_with_qr(client, db):
    make_event(db, capacity=20)
    _three_registrations(client)
    staff(client, db)
    assert client.get(f"{PANEL}/broadcasts").json()["recipients"] == 2
    memory_sender.sent.clear()
    assert client.post(f"{PANEL}/broadcasts", json={"kind": "tomorrow"}).status_code == 202
    sent = [m for m in memory_sender.sent if m.subject == "É amanhã! · CANTEMOS 2026"]
    assert sorted(m.to for m in sent) == ["a@x.com", "b@x.com"]
    assert all(m.attachments and m.bulk for m in sent)  # the QR codes again, to use without internet
    last = client.get(f"{PANEL}/broadcasts").json()["items"][0]
    assert (last["status"], last["sent"], last["failed"], last["total"]) == ("done", 2, 0, 2)


def test_one_failure_does_not_stop_the_others(client, db, monkeypatch):
    make_event(db, capacity=20)
    _three_registrations(client)
    staff(client, db)
    real = event_emails.send_email

    def flaky(message):
        if message.to == "a@x.com":
            raise ConnectionError("falhou")
        return real(message)

    monkeypatch.setattr(event_emails, "send_email", flaky)
    client.post(f"{PANEL}/broadcasts", json={"kind": "confirm"})
    last = client.get(f"{PANEL}/broadcasts").json()["items"][0]
    assert (last["status"], last["sent"], last["failed"]) == ("done", 1, 1)


def test_stats(client, db):
    make_event(db, capacity=20)
    _three_registrations(client)
    staff(client, db)
    body = client.get(f"{PANEL}/stats").json()
    assert (body["registered"], body["cancelled"], body["orders"]) == (3, 1, 2)
    assert {c["label"]: c["people"] for c in body["by_source"]} == {"instagram": 2, "Link direto": 1}
    assert body["by_age"][0] == {"label": "Adultos", "people": 3}
    assert body["emails_not_sent"] == 0
    # Treasury sees the numbers (note 5).
    staff(client, db, "tes@exemplo.com", roles=(("treasurer", "church", None),))
    assert client.get(f"{PANEL}/stats").json()["registered"] == 3


# --- "Teste geral" (test_test_registration) -------------------------------------------------


def test_full_flow_with_test_registration(client, db):
    event = make_event(db, capacity=10, priority=2, status="draft")
    staff(client, db)
    memory_sender.sent.clear()
    # 1) works with the event in draft and sends the ticket to whoever is in the panel
    created = client.post(f"{PANEL}/test-registration")
    assert created.status_code == 201
    body = created.json()
    assert (body["email"], body["people"], body["email_sent"]) == ("sec@exemplo.com", 3, True)
    [mail] = memory_sender.sent
    assert mail.to == "sec@exemplo.com" and len(mail.attachments) == 3
    types, session_total = counts(db)
    assert session_total == 3 and types["priority"] == 1  # the elderly one in the priority quota

    # 2) the tickets open by the link and the reception reads the QR
    order = client.get(f"/api/v1/public/event-orders/{body['token']}").json()
    assert order["tickets"][0]["attendee_name"].startswith("TESTE · ")
    volunteer = client.post(f"{RECEPTION}/login", json={"code": "K7P3QX", "name": "Ana"}).json()["token"]
    scan = client.post(f"{RECEPTION}/scan", json={"qr": order["tickets"][0]["qr"]}, headers={"X-Reception-Token": volunteer}).json()
    assert scan["result"] == "ok"
    assert client.get(f"{PANEL}/test-registrations").json()[0]["present"] == 1

    # 3) does not block the real registration with the same e-mail and gets no reminders
    event.status = "open"
    db.flush()
    assert client.post(ORDERS, json=payload(email="sec@exemplo.com", people=("Sec Real",))).status_code == 201
    memory_sender.sent.clear()
    client.post(f"{PANEL}/broadcasts", json={"kind": "tomorrow"})
    assert len([m for m in memory_sender.sent if m.subject.startswith("É amanhã")]) == 1  # only the real one

    # 4) removing gives the seats back and erases the test entries
    assert client.delete(f"{PANEL}/test-registrations").json() == {"removed": 1}
    types, session_total = counts(db)
    assert session_total == 1 and types["priority"] == 0
    assert db.scalar(select(EventCheckin.id)) is None
    assert len(list(db.scalars(select(EventOrder.id)))) == 1


def test_only_admins_create_or_remove_tests(client, db):
    event = make_event(db)
    team(client, db, event, "producao", "producao@exemplo.com")
    assert client.post(f"{PANEL}/test-registration").status_code == 403
    assert client.delete(f"{PANEL}/test-registrations").status_code == 403
    assert client.get(f"{PANEL}/test-registrations").status_code == 200


# --- event team (test_team) -----------------------------------------------------------------


def test_admin_adds_team_member_with_level_and_they_get_an_email(client, db):
    make_event(db)
    volunteer = make_account(db, "ana@exemplo.com", "Ana Voluntária")
    no_account = people.create_person(db, full_name="Sem Conta", email=None)
    db.flush()
    staff(client, db)
    found = {c["name"]: c for c in client.get(f"{PANEL}/team/candidates", params={"q": "ana vol"}).json()}
    assert found["Ana Voluntária"]["has_account"] is True
    memory_sender.sent.clear()
    pid = str(people.get_person(db, volunteer.person_id).public_id)
    rows = client.post(f"{PANEL}/team", json={"person_id": pid, "level": "recepcao"}).json()
    assert [(r["name"], r["level"]) for r in rows] == [("Ana Voluntária", "recepcao")]
    assert [m.subject for m in memory_sender.sent if m.to == "ana@exemplo.com"] == ["Equipe do CANTEMOS 2026: seu acesso"]
    assert client.post(f"{PANEL}/team", json={"person_id": pid, "level": "producao"}).status_code == 409
    missing = client.post(f"{PANEL}/team", json={"person_id": str(no_account.public_id), "level": "recepcao"})
    assert missing.json()["detail"]["code"] == "no_account"

    # The volunteer now reaches only this event, at the reception level.
    sign_in(client, db, volunteer)
    assert client.get(f"{RECEPTION}/me").json()["can_undo_any"] is False
    assert [e["slug"] for e in client.get("/api/v1/events").json()["items"]] == ["cantemos-2026"]
    assert client.get(f"{PANEL}/registrations").status_code == 403


def test_level_changes_and_removal_revokes_access(client, db):
    event = make_event(db)
    volunteer = make_account(db, "ana@exemplo.com", "Ana Voluntária")
    pid = str(people.get_person(db, volunteer.person_id).public_id)
    staff(client, db)
    client.post(f"{PANEL}/team", json={"person_id": pid, "level": "recepcao"})
    assert client.put(f"{PANEL}/team/{pid}", json={"level": "producao"}).json()[0]["level"] == "producao"
    sign_in(client, db, volunteer)
    assert client.get(f"{PANEL}/registrations").status_code == 200
    staff(client, db, "sec2@exemplo.com")
    assert client.delete(f"{PANEL}/team/{pid}").json() == []
    assert db.scalar(select(EventTeamMember.id)) is None
    sign_in(client, db, volunteer)
    assert client.get(PANEL).status_code in (403, 404)
    assert event.id  # the event stays


def test_only_admins_manage_the_team(client, db):
    event = make_event(db)
    team(client, db, event, "producao", "producao@exemplo.com")
    assert client.get(f"{PANEL}/team").status_code == 403
    other = make_account(db, "outro@exemplo.com", "Outro")
    pid = str(people.get_person(db, other.person_id).public_id)
    assert client.post(f"{PANEL}/team", json={"person_id": pid, "level": "recepcao"}).status_code == 403
