"""Registrations become people (M5: F1-28).

- The responsible person: the same e-mail links straight to the registration that exists. A new
  one enters as Visitante; when the phone matches someone else, it goes to the review queue of the
  secretariat (never merged automatically).
- The family: each child attendee becomes a person in the responsible's family; adult attendees stay only on the ticket. Someone already in that
  family with the same name is reused, so a family going to several events is not duplicated.
- Linking never blocks a registration: any problem leaves the ticket unlinked.
"""

import logging
import unicodedata

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import br
from app.core.errors import AppError
from app.modules.events.models import Event, EventOrder, Ticket
from app.modules.identity.models import UserAccount
from app.modules.people import records, reviews
from app.modules.people.models import Person

log = logging.getLogger(__name__)
SOURCE = "evento"


def _key(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return " ".join(plain.split())


def _by_email(db: Session, email: str) -> Person | None:
    """The living registration with this e-mail. More than one: prefer the one with an account."""
    rows = list(
        db.scalars(
            select(Person).where(func.lower(Person.email) == email.lower(), Person.anonymized_at.is_(None), Person.merged_into_id.is_(None)).order_by(Person.id)
        )
    )
    if len(rows) <= 1:
        return rows[0] if rows else None
    with_account = set(db.scalars(select(UserAccount.person_id).where(UserAccount.person_id.in_([p.id for p in rows]))))
    return next((p for p in rows if p.id in with_account), rows[0])


def _buyer(db: Session, order: EventOrder, event: Event) -> Person:
    person = _by_email(db, order.buyer_email)
    if person is not None:
        return person
    phone = br.normalize_phone(order.buyer_phone or "") if order.buyer_phone else None
    data = {"full_name": order.buyer_name, "email": order.buyer_email, "phone": phone, "status_key": "visitante"}
    person = records.create(db, data, allowed=records.STAFF_FIELDS, actor_account_id=None, title=f"Cadastro pela inscrição no {event.title}")
    # Same phone as someone else: maybe the same person with another e-mail. The secretariat decides.
    reviews.recheck_duplicates(db, person, source=SOURCE)
    return person


def _family_member(db: Session, buyer: Person, name: str, age_group: str, event: Event) -> Person | None:
    key = _key(name)
    if key == _key(buyer.full_name):
        return buyer
    families = records.families_of(db, buyer.id)
    for family in families:
        for member in family.members:
            if _key(member.person.full_name) == key or (member.person.social_name and _key(member.person.social_name) == key):
                return member.person
    # Adults enter the church record only by their own account (LGPD: nobody registers another adult).
    if age_group != "crianca":
        return None
    try:
        person = records.create(
            db,
            {"full_name": name, "status_key": "visitante"},
            allowed=records.STAFF_FIELDS,
            actor_account_id=None,
            title=f"Cadastro pela inscrição no {event.title}",
        )
    except AppError:
        return None  # a name too short to register (e.g. only a nickname)
    household = families[0].household if families else records.create_household(db, buyer, actor_account_id=None)
    records.add_member(db, household, person, "filho" if age_group == "crianca" else "outro", actor_account_id=None)
    return person


def link_order(db: Session, order: EventOrder) -> None:
    """Link the responsible person and each attendee of a registration to the registry."""
    if order.is_test or order.buyer_person_id is not None:
        return
    event = db.get(Event, order.event_id)
    if event is None:
        return
    savepoint = db.begin_nested()
    try:
        buyer = _buyer(db, order, event)
        order.buyer_person_id = buyer.id
        linked = {buyer.id}
        for ticket in db.scalars(select(Ticket).where(Ticket.order_id == order.id, Ticket.person_id.is_(None)).order_by(Ticket.id)):
            person = _family_member(db, buyer, ticket.attendee_name, ticket.age_group, event)
            if person is not None:
                ticket.person_id = person.id
                linked.add(person.id)
        for person_id in linked:
            records.add_timeline(db, person_id, "evento", f"Inscrição no {event.title}", ref_type="event", ref_id=event.id, actor_account_id=None)
        db.flush()
        savepoint.commit()
    except Exception:
        savepoint.rollback()
        log.warning("inscrição não ligada ao cadastro", extra={"data": {"order_id": order.id}}, exc_info=True)


def link_pending(db: Session) -> int:
    """Link every registration not linked yet (after the EVENTMER migration, or a failure)."""
    orders = list(db.scalars(select(EventOrder).where(EventOrder.buyer_person_id.is_(None), EventOrder.is_test.is_(False)).order_by(EventOrder.id)))
    for order in orders:
        link_order(db, order)
    return sum(1 for o in orders if o.buyer_person_id is not None)


def attended(db: Session, ticket: Ticket) -> None:
    """The person's timeline shows they came."""
    if ticket.person_id is None:
        return
    order = db.get(EventOrder, ticket.order_id)
    event = db.get(Event, order.event_id) if order else None
    if event is not None:
        records.add_timeline(db, ticket.person_id, "evento", f"Esteve no {event.title}", ref_type="event", ref_id=event.id, actor_account_id=None)
