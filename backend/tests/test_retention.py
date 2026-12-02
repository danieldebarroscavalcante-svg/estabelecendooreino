"""12-month retention: visitors and event registrations of outsiders are erased, ties to the church keep them (LGPD)."""

from datetime import timedelta

from sqlalchemy import select, update

from app.core.time import utcnow
from app.modules.audit.models import AuditLog
from app.modules.church import service as church
from app.modules.events.models import Event, EventOrder, EventSession, Ticket
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import Person
from app.modules.privacy import service as privacy
from app.modules.services.models import Attendance, Service


def age(db, person, days):
    """Make the registration look untouched for ``days`` days."""
    past = utcnow() - timedelta(days=days)
    db.execute(update(Person).where(Person.id == person.id).values(created_at=past, updated_at=past))
    db.flush()
    db.refresh(person)


def visitor(db, name):
    person = people.create_person(db, full_name=name, email=f"{name.split()[0].lower()}@exemplo.com")
    age(db, person, 400)
    return person


def test_untouched_visitor_is_erased_and_the_audit_has_no_name(db):
    old = visitor(db, "Vera Visitante")
    result = privacy.purge_expired(db)
    db.refresh(old)
    assert result["people"] == 1
    assert old.full_name == "Pessoa anonimizada" and old.email is None and old.anonymized_at is not None
    entry = db.scalar(select(AuditLog).where(AuditLog.action == "privacy.retention.person"))
    assert entry.entity_id == old.id and "Vera" not in str(entry.details)
    assert privacy.purge_expired(db)["people"] == 0  # nothing left to erase


def test_ties_to_the_church_keep_the_person(db):
    recent = people.create_person(db, full_name="Rita Recente", email=None)  # new registration: inside the 12 months
    member = people.create_person(db, full_name="Mário Membro", email=None, status_key="membro")
    age(db, member, 400)
    present = visitor(db, "Paulo Presente")
    service = Service(
        site_id=church.primary_site(db).id, name="Culto", starts_at=utcnow() - timedelta(days=30), ends_at=utcnow() - timedelta(days=30, hours=-2)
    )
    db.add(service)
    db.flush()
    db.add(Attendance(person_id=present.id, context_type="service", context_id=service.id, source="manual", recorded_at=service.starts_at))
    with_account = visitor(db, "Aline Acesso")
    from app.modules.identity.models import UserAccount

    db.add(UserAccount(person_id=with_account.id, email="aline.conta@exemplo.com"))
    kin = visitor(db, "Kátia Parente")
    household = records.create_household(db, member, actor_account_id=None)
    records.add_member(db, household, kin, "filho", actor_account_id=None)
    db.flush()

    result = privacy.purge_expired(db)
    assert result["people"] == 0
    for person in (recent, member, present, with_account, kin):
        db.refresh(person)
        assert person.anonymized_at is None


def test_old_event_registrations_of_outsiders_are_erased_but_members_are_kept(db):
    event = Event(slug="antigo", title="Evento antigo", status="open")
    db.add(event)
    db.flush()
    db.add(EventSession(event_id=event.id, name="Noite", starts_at=utcnow() - timedelta(days=400), capacity=10))
    db.flush()
    member = people.create_person(db, full_name="Mário Membro", email="mario@exemplo.com", status_key="membro")
    outsider = EventOrder(code="ANT-00001", event_id=event.id, buyer_name="Otávio Outsider", buyer_email="otavio@exemplo.com", buyer_phone="11999990000")
    kept = EventOrder(code="ANT-00002", event_id=event.id, buyer_name="Mário Membro", buyer_email="mario@exemplo.com", buyer_person_id=member.id)
    db.add_all([outsider, kept])
    db.flush()
    db.add(Ticket(order_id=outsider.id, ticket_type_id=_ticket_type(db, event), session_id=_session(db, event), attendee_name="Otávio Outsider"))
    db.flush()

    result = privacy.purge_expired(db)
    assert result["registrations"] == 1
    db.refresh(outsider)
    db.refresh(kept)
    assert outsider.buyer_name == "Pessoa anonimizada" and outsider.buyer_phone is None and "otavio" not in outsider.buyer_email
    assert db.scalar(select(Ticket.attendee_name).where(Ticket.order_id == outsider.id)) == "Pessoa anonimizada"
    assert kept.buyer_name == "Mário Membro"


def test_recent_event_registrations_stay(db):
    event = Event(slug="novo", title="Evento novo", status="open")
    db.add(event)
    db.flush()
    db.add(EventSession(event_id=event.id, name="Noite", starts_at=utcnow() + timedelta(days=10), capacity=10))
    order = EventOrder(code="NOV-00001", event_id=event.id, buyer_name="Nina Nova", buyer_email="nina@exemplo.com")
    db.add(order)
    db.flush()
    assert privacy.purge_expired(db)["registrations"] == 0
    assert order.buyer_name == "Nina Nova"


def _session(db, event):
    return db.scalar(select(EventSession.id).where(EventSession.event_id == event.id))


def _ticket_type(db, event):
    from app.modules.events.models import TicketType

    kind = TicketType(session_id=_session(db, event), name="Geral", kind="public", quantity=10)
    db.add(kind)
    db.flush()
    return kind.id
