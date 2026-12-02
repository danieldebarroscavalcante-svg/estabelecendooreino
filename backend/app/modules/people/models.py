from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class PersonStatus(IdMixin, Base):
    """Configurable registration status (visitante, membro...)."""

    __tablename__ = "person_status"

    key: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # Grants the member permissions of the matrix (column "Mem") instead of the visitor ones.
    counts_as_member: Mapped[bool] = mapped_column(Boolean, default=False)
    # Transferred or deceased people keep their history but cannot sign in.
    allows_login: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Person(IdMixin, PublicIdMixin, TimestampMixin, Base):
    __tablename__ = "person"
    __table_args__ = (
        Index("uq_person_cpf", "cpf", unique=True, postgresql_where=text("cpf is not null")),
        Index("ix_person_email", "email"),
    )

    full_name: Mapped[str] = mapped_column(String(150))
    social_name: Mapped[str | None] = mapped_column(String(150))
    nickname: Mapped[str | None] = mapped_column(String(60))
    birth_date: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str | None] = mapped_column(String(20))
    cpf: Mapped[str | None] = mapped_column(String(11))
    # Not unique: family members may share an e-mail. Accounts have their own unique e-mail.
    email: Mapped[str | None] = mapped_column(CITEXT)
    phone: Mapped[str | None] = mapped_column(String(20))
    cep: Mapped[str | None] = mapped_column(String(8))
    street: Mapped[str | None] = mapped_column(String(150))
    number: Mapped[str | None] = mapped_column(String(20))
    complement: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    city: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(2))
    status_id: Mapped[int] = mapped_column(ForeignKey("person_status.id"))
    baptism_date: Mapped[date | None] = mapped_column(Date)
    membership_date: Mapped[date | None] = mapped_column(Date)
    marital_status: Mapped[str | None] = mapped_column(String(20))
    custom_fields: Mapped[dict] = mapped_column(JSONB, default=dict)
    deceased_at: Mapped[date | None] = mapped_column(Date)
    anonymized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    # Set when this record was joined into another one; the record is then anonymized.
    merged_into_id: Mapped[int | None] = mapped_column(BigInteger)

    @property
    def display_name(self) -> str:
        return self.social_name or self.full_name


class Household(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A family. A person may belong to more than one (children of separated parents)."""

    __tablename__ = "household"

    name: Mapped[str] = mapped_column(String(150))


class HouseholdMember(IdMixin, TimestampMixin, Base):
    __tablename__ = "household_member"
    __table_args__ = (UniqueConstraint("household_id", "person_id"), Index("ix_household_member_person", "person_id"))

    household_id: Mapped[int] = mapped_column(ForeignKey("household.id", ondelete="CASCADE"))
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    # responsavel and conjuge manage the family; filho and outro do not.
    relation: Mapped[str] = mapped_column(String(20))


class CustomFieldDefinition(IdMixin, TimestampMixin, Base):
    """Extra registration field configured in the panel. Values live in person.custom_fields[key]."""

    __tablename__ = "custom_field_definition"

    key: Mapped[str] = mapped_column(String(40), unique=True)
    label: Mapped[str] = mapped_column(String(80))
    field_type: Mapped[str] = mapped_column(String(20))  # text, number, date, boolean, select
    options: Mapped[list] = mapped_column(JSONB, default=list)
    required: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class TimelineEntry(IdMixin, Base):
    """One fact in the history of a person. Other modules write here through the people service."""

    __tablename__ = "timeline_entry"
    __table_args__ = (Index("ix_timeline_entry_person_occurred", "person_id", "occurred_at"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    kind: Mapped[str] = mapped_column(String(40))
    # Pastoral entries are stored encrypted ("enc:" + token), which is longer than the plain 200 characters.
    title: Mapped[str] = mapped_column(Text)
    ref_type: Mapped[str | None] = mapped_column(String(40))
    ref_id: Mapped[int | None] = mapped_column(BigInteger)
    # "pastoral" entries are shown only to pastoral roles.
    sensitivity: Mapped[str] = mapped_column(String(20), default="geral")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actor_account_id: Mapped[int | None] = mapped_column(BigInteger)


class RegistrationReview(IdMixin, TimestampMixin, Base):
    """A registration the secretariat confirms: self sign-ups, visitor cards and possible duplicates (F1-10, F1-12)."""

    __tablename__ = "registration_review"
    __table_args__ = (Index("ix_registration_review_status", "status", "created_at"),)

    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    kind: Mapped[str] = mapped_column(String(20))  # cadastro, visitante, duplicado
    source: Mapped[str] = mapped_column(String(30))  # app, familia, visitante_site, visitante_qr
    matched_person_id: Mapped[int | None] = mapped_column(ForeignKey("person.id"))
    details: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="pendente")  # pendente, confirmado, juntado, descartado
    resolved_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
