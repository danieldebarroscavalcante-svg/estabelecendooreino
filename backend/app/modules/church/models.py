from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class Church(IdMixin, TimestampMixin, Base):
    """The church itself. Exactly one row; filiais become new ``site`` rows."""

    __tablename__ = "church"

    name: Mapped[str] = mapped_column(String(150))
    short_name: Mapped[str] = mapped_column(String(40))
    cnpj: Mapped[str | None] = mapped_column(String(14))
    dpo_person_id: Mapped[int | None] = mapped_column(ForeignKey("person.id", ondelete="SET NULL"))
    privacy_contact_email: Mapped[str | None] = mapped_column(String(255))
    youtube_url: Mapped[str | None] = mapped_column(String(255))
    settings: Mapped[dict] = mapped_column(JSONB, default=dict)


class Site(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A place where the church meets. Starts with the Sede only."""

    __tablename__ = "site"

    name: Mapped[str] = mapped_column(String(100))
    street: Mapped[str] = mapped_column(String(150))
    number: Mapped[str] = mapped_column(String(20))
    district: Mapped[str] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(2))
    cep: Mapped[str] = mapped_column(String(8))
    # Set by pinning the temple on the panel map (milestone M2), never geocoded by a third party.
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    checkin_radius_m: Mapped[int] = mapped_column(Integer, default=80)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
