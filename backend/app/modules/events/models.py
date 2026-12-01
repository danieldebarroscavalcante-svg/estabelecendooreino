"""Events, ported from EVENTMER (M5: F1-27). See docs/fase-0/08-analise-eventmer.md."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin

# Event status: draft (only the team sees it), published (page on, registration closed), open, closed, finished.
EVENT_STATUSES = ("draft", "published", "open", "closed", "finished")


class Event(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "event"

    slug: Mapped[str] = mapped_column(String(80), unique=True)
    title: Mapped[str] = mapped_column(String(150))
    subtitle: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    venue_name: Mapped[str | None] = mapped_column(String(150))
    venue_address: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    max_tickets_per_order: Mapped[int] = mapped_column(Integer, default=5)
    # Shared with reception volunteers who have no account; changing it signs them out.
    checkin_code: Mapped[str | None] = mapped_column(String(12))
    # Optional owner ministry: its leader manages the event (matrix "Eventos: gestão", V E·m).
    ministry_id: Mapped[int | None] = mapped_column(ForeignKey("ministry.id", ondelete="SET NULL"))
    site_id: Mapped[int | None] = mapped_column(ForeignKey("site.id"))
    created_by_account_id: Mapped[int | None] = mapped_column(BigInteger)


class EventSession(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "event_session"

    event_id: Mapped[int] = mapped_column(ForeignKey("event.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    doors_open_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    capacity: Mapped[int] = mapped_column(Integer)  # physical seats
    # Registrations above capacity to make up for no-shows.
    overbooking_percent: Mapped[int] = mapped_column(Integer, default=0)
    # Changed only by conditional UPDATEs, so two people never take the last seat.
    reserved_count: Mapped[int] = mapped_column(Integer, default=0)

    @property
    def registration_limit(self) -> int:
        return registration_limit(self.capacity, self.overbooking_percent)


def registration_limit(capacity: int, overbooking_percent: int) -> int:
    """Registrations accepted = seats + margin."""
    return capacity + (capacity * overbooking_percent) // 100


class TicketType(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A quota of the session: general (public), priority (PCD, elderly, pregnant) or reserved (choir, team, guests)."""

    __tablename__ = "ticket_type"

    session_id: Mapped[int] = mapped_column(ForeignKey("event_session.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="general")  # general, priority, reserved
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(String(300))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    quantity: Mapped[int] = mapped_column(Integer)
    reserved_count: Mapped[int] = mapped_column(Integer, default=0)
    max_per_order: Mapped[int | None] = mapped_column(Integer)
    is_priority: Mapped[bool] = mapped_column(Boolean, default=False)
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class EventOrder(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """One registration: a responsible person and the tickets of their family or group."""

    __tablename__ = "event_order"
    __table_args__ = (Index("ix_event_order_event_email", "event_id", "buyer_email"),)

    code: Mapped[str] = mapped_column(String(16), unique=True)  # e.g. CAN-7K3P9
    event_id: Mapped[int] = mapped_column(ForeignKey("event.id"), index=True)
    # Filled by the deduplication of F1-28 (registrations become people).
    buyer_person_id: Mapped[int | None] = mapped_column(ForeignKey("person.id", ondelete="SET NULL"))
    buyer_name: Mapped[str] = mapped_column(String(150))
    buyer_email: Mapped[str] = mapped_column(String(255))
    buyer_phone: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="confirmed")  # confirmed, cancelled
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    source: Mapped[str | None] = mapped_column(String(80))
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Created by the panel's "Teste geral" and removable at once.
    is_test: Mapped[bool] = mapped_column(Boolean, default=False)


class Ticket(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "ticket"

    order_id: Mapped[int] = mapped_column(ForeignKey("event_order.id", ondelete="CASCADE"), index=True)
    ticket_type_id: Mapped[int] = mapped_column(ForeignKey("ticket_type.id"))
    session_id: Mapped[int] = mapped_column(ForeignKey("event_session.id"), index=True)
    person_id: Mapped[int | None] = mapped_column(ForeignKey("person.id", ondelete="SET NULL"))
    attendee_name: Mapped[str] = mapped_column(String(150))
    age_group: Mapped[str] = mapped_column(String(10), default="adulto")  # adulto, crianca, idoso
    accessibility_need: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="valid")  # valid, used, cancelled
    # Set by a conditional UPDATE (valid -> used): no double entry.
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EventCheckin(IdMixin, Base):
    """History of entries, undone ones included."""

    __tablename__ = "event_checkin"

    ticket_id: Mapped[int] = mapped_column(ForeignKey("ticket.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("event_session.id"), index=True)
    # Team with an account has the account; a volunteer with the reception code has only a name.
    operator_account_id: Mapped[int | None] = mapped_column(BigInteger)
    operator_name: Mapped[str | None] = mapped_column(String(100))
    method: Mapped[str] = mapped_column(String(10))  # qr, manual
    gate: Mapped[str | None] = mapped_column(String(50))
    device_id: Mapped[str | None] = mapped_column(String(64))
    # Idempotency for offline sync.
    client_uuid: Mapped[str | None] = mapped_column(String(36), unique=True)
    checked_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    undone_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    undone_by_name: Mapped[str | None] = mapped_column(String(100))


class WaitlistEntry(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """First come, first served. A freed seat is held 24 h for whoever is called."""

    __tablename__ = "waitlist_entry"

    event_id: Mapped[int] = mapped_column(ForeignKey("event.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(30))
    quantity: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="waiting")  # waiting, notified, registered, expired, left
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hold_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EventTeamMember(IdMixin, TimestampMixin, Base):
    """Someone on the team of one event. Access comes from the volunteer role scoped to the event;
    the level says what they do there (EVENTMER's admin, production and reception)."""

    __tablename__ = "event_team_member"
    __table_args__ = (UniqueConstraint("event_id", "person_id"),)

    event_id: Mapped[int] = mapped_column(ForeignKey("event.id", ondelete="CASCADE"), index=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    level: Mapped[str] = mapped_column(String(20))  # administracao, producao, recepcao
    role_assignment_id: Mapped[int | None] = mapped_column(BigInteger)


class EventMessageTemplate(IdMixin, TimestampMixin, Base):
    """Custom text of one e-mail of the event. No row means the default text."""

    __tablename__ = "event_message_template"
    __table_args__ = (UniqueConstraint("event_id", "kind"),)

    event_id: Mapped[int] = mapped_column(ForeignKey("event.id", ondelete="CASCADE"), index=True)
    # confirmation, reminder_confirm, reminder_tomorrow, waitlist_joined, waitlist_invite
    kind: Mapped[str] = mapped_column(String(30))
    subject: Mapped[str] = mapped_column(String(200))
    heading: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    button_label: Mapped[str] = mapped_column(String(60))


class EventBroadcast(IdMixin, TimestampMixin, Base):
    """A reminder sent to everyone registered, with its progress."""

    __tablename__ = "event_broadcast"

    event_id: Mapped[int] = mapped_column(ForeignKey("event.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # confirm ("faltam poucos dias"), tomorrow ("é amanhã")
    status: Mapped[str] = mapped_column(String(20), default="running")  # running, done
    requested_by: Mapped[str] = mapped_column(String(150))
    total: Mapped[int] = mapped_column(Integer, default=0)
    sent: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
