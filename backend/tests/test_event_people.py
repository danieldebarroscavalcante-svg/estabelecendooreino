"""Registrations become people (M5: F1-28)."""

from sqlalchemy import func, select

from app.modules.events import people_link
from app.modules.events import service as events
from app.modules.events.models import EventOrder, Ticket
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import HouseholdMember, Person, RegistrationReview
from tests.test_events import ORDERS, PANEL, RECEPTION, make_event, payload, staff


def family_payload(email="maria@example.com", phone="(11) 99999-0000"):
    data = payload(email=email, people=("Maria Silva", "Joãozinho Silva", "Rosa Silva"))
    data["buyer_phone"] = phone
    data["attendees"][1]["age_group"] = "crianca"
    data["attendees"][2].update(age_group="idoso", priority=True)
    return data


def people_named(db, name):
    return list(db.scalars(select(Person).where(Person.full_name == name)))


def test_new_family_enters_the_registry_as_visitors(client, db):
    make_event(db)
    client.post(ORDERS, json=family_payload())
    order = db.scalar(select(EventOrder))
    buyer = db.get(Person, order.buyer_person_id)
    assert (buyer.full_name, buyer.email, buyer.phone) == ("Maria Silva", "maria@example.com", "11999990000")
    assert people.get_status(db, buyer).key == "visitante"
    tickets = list(db.scalars(select(Ticket).order_by(Ticket.id)))
    # The responsible and the child enter the registry; an adult guest stays only on the ticket.
    assert tickets[0].person_id == buyer.id
    assert [t.attendee_name for t in tickets if t.person_id is None] == ["Rosa Silva"]
    [family] = records.families_of(db, buyer.id)
    assert sorted((m.person.full_name, m.relation) for m in family.members) == [
        ("Joãozinho Silva", "filho"),
        ("Maria Silva", "responsavel"),
    ]
    titles = [e.title for e in records.timeline(db, buyer.id, include_pastoral=False)]
    assert "Inscrição no CANTEMOS 2026" in titles
    # A new person with no match goes straight to the registry, not to the review queue.
    assert db.scalar(select(func.count()).select_from(RegistrationReview)) == 0


def test_same_email_links_to_the_existing_person_and_reuses_the_family(client, db):
    existing = records.create(db, {"full_name": "Maria Silva", "email": "Maria@Example.com"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    make_event(db, capacity=20)
    client.post(ORDERS, json=family_payload())
    assert db.scalar(select(EventOrder.buyer_person_id)) == existing.id
    # Another registration of the same family (cancel and register again) creates nobody new.
    order = db.scalar(select(EventOrder))
    events.cancel(db, order, [])
    client.post(ORDERS, json=family_payload())
    assert len(people_named(db, "Joãozinho Silva")) == 1 and len(people_named(db, "Rosa Silva")) == 0
    assert db.scalar(select(func.count()).select_from(HouseholdMember)) == 2


def test_same_phone_with_another_email_goes_to_the_review_queue(client, db):
    other = records.create(db, {"full_name": "Maria S.", "phone": "11999990000"}, allowed=records.STAFF_FIELDS, actor_account_id=None)
    make_event(db)
    client.post(ORDERS, json=family_payload(email="outra@example.com"))
    order = db.scalar(select(EventOrder))
    assert order.buyer_person_id != other.id  # never merged automatically
    review = db.scalar(select(RegistrationReview))
    assert (review.kind, review.source, review.person_id, review.matched_person_id) == ("duplicado", "evento", order.buyer_person_id, other.id)


def test_test_registrations_never_enter_the_registry(client, db):
    make_event(db)
    staff(client, db)
    before = db.scalar(select(func.count()).select_from(Person))
    client.post(f"{PANEL}/test-registration")
    assert db.scalar(select(func.count()).select_from(Person)) == before
    assert db.scalar(select(EventOrder.buyer_person_id)) is None


def test_entry_at_the_door_shows_on_the_timeline(client, db):
    make_event(db)
    body = client.post(ORDERS, json=family_payload()).json()
    token = client.post(f"{RECEPTION}/login", json={"code": "K7P3QX", "name": "Ana"}).json()["token"]
    client.post(f"{RECEPTION}/scan", json={"qr": body["tickets"][1]["qr"]}, headers={"X-Reception-Token": token})
    child = people_named(db, "Joãozinho Silva")[0]
    assert "Esteve no CANTEMOS 2026" in [e.title for e in records.timeline(db, child.id, include_pastoral=False)]


def test_link_pending_catches_up_unlinked_registrations(client, db):
    make_event(db)
    client.post(ORDERS, json=family_payload())
    order = db.scalar(select(EventOrder))
    # As after the EVENTMER migration: registrations without people.
    order.buyer_person_id = None
    for ticket in db.scalars(select(Ticket)):
        ticket.person_id = None
    db.flush()
    assert people_link.link_pending(db) == 1
    assert db.scalar(select(EventOrder.buyer_person_id)) is not None
    assert len(people_named(db, "Maria Silva")) == 1  # the same e-mail found the person created before
