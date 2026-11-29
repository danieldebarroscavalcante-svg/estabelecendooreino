from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, text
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

    @property
    def display_name(self) -> str:
        return self.social_name or self.full_name
