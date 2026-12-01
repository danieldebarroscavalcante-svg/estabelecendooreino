from datetime import date, datetime, time

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, Time, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class ServiceTemplate(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A fixed weekly service, such as Sunday 10h. It generates the occurrences of the next weeks."""

    __tablename__ = "service_template"

    site_id: Mapped[int] = mapped_column(ForeignKey("site.id"))
    name: Mapped[str] = mapped_column(String(80))
    weekday: Mapped[int] = mapped_column(Integer)  # 0 = Monday ... 6 = Sunday
    start_time: Mapped[time] = mapped_column(Time)
    duration_min: Mapped[int] = mapped_column(Integer, default=90)
    # The Sunday coffee is on the schedule but has no attendance.
    takes_attendance: Mapped[bool] = mapped_column(Boolean, default=True)
    checkin_opens_min: Mapped[int] = mapped_column(Integer, default=30)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Service(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """One occurrence: a date and time when the church meets."""

    __tablename__ = "service"
    __table_args__ = (
        # One generated occurrence per template and week: generating again never duplicates.
        UniqueConstraint("template_id", "generated_for"),
        Index("ix_service_starts_at", "starts_at"),
    )

    template_id: Mapped[int | None] = mapped_column(ForeignKey("service_template.id"))
    generated_for: Mapped[date | None] = mapped_column(Date)
    site_id: Mapped[int] = mapped_column(ForeignKey("site.id"))
    name: Mapped[str] = mapped_column(String(80))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    takes_attendance: Mapped[bool] = mapped_column(Boolean, default=True)
    checkin_opens_min: Mapped[int] = mapped_column(Integer, default=30)
    status: Mapped[str] = mapped_column(String(20), default="agendado")  # agendado, cancelado
    youtube_url: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)


class Attendance(IdMixin, Base):
    """Presence of a person in a context (a service now; cell meetings, lessons and event sessions later)."""

    __tablename__ = "attendance"
    __table_args__ = (
        # One valid presence per person and context, whatever the source (QR, tap, manual).
        Index(
            "uq_attendance_person_context",
            "person_id",
            "context_type",
            "context_id",
            unique=True,
            postgresql_where=text("voided_at is null"),
        ),
        Index("ix_attendance_context", "context_type", "context_id"),
    )

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    context_type: Mapped[str] = mapped_column(String(20))  # service
    context_id: Mapped[int] = mapped_column(BigInteger)
    source: Mapped[str] = mapped_column(String(20))  # qr, toque, manual
    recorded_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by_account_id: Mapped[int | None] = mapped_column(BigInteger)


class Headcount(IdMixin, TimestampMixin, Base):
    """Audience of a service counted at the door, including those who do not check in."""

    __tablename__ = "headcount"

    service_id: Mapped[int] = mapped_column(ForeignKey("service.id", ondelete="CASCADE"), unique=True)
    adults: Mapped[int] = mapped_column(Integer, default=0)
    children: Mapped[int] = mapped_column(Integer, default=0)
    recorded_by_account_id: Mapped[int | None] = mapped_column(BigInteger)


class MemberCard(IdMixin, TimestampMixin, Base):
    """Digital membership card. The QR carries an opaque, revocable token with no personal data."""

    __tablename__ = "member_card"
    __table_args__ = (Index("uq_member_card_active", "person_id", unique=True, postgresql_where=text("revoked_at is null")),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # Kept encrypted so the app can show the same QR again (ADR 0009).
    token_enc: Mapped[str] = mapped_column(Text)
    issued_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
