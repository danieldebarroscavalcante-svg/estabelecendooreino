import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, Time, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class CellNetwork(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """Top level of the hierarchy (rede). Optional: screens hide it while none exists."""

    __tablename__ = "cell_network"

    name: Mapped[str] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class CellSupervision(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """Middle level (supervisão), optionally inside a network."""

    __tablename__ = "cell_supervision"

    network_id: Mapped[int | None] = mapped_column(ForeignKey("cell_network.id"))
    name: Mapped[str] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Cell(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """A small group, called MER HOME in the interface (label configurable)."""

    __tablename__ = "cell"

    supervision_id: Mapped[int | None] = mapped_column(ForeignKey("cell_supervision.id"))
    parent_cell_id: Mapped[int | None] = mapped_column(ForeignKey("cell.id"))
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    meeting_weekday: Mapped[int] = mapped_column(Integer)  # 0 = Monday ... 6 = Sunday
    meeting_time: Mapped[time] = mapped_column(Time)
    # Host address: shown to participants and, after acceptance, to whoever asked to join.
    cep: Mapped[str | None] = mapped_column(String(8))
    street: Mapped[str | None] = mapped_column(String(150))
    number: Mapped[str | None] = mapped_column(String(20))
    complement: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    city: Mapped[str | None] = mapped_column(String(100))
    # Exact pin set by the leader. The public map only gets the approximate point below.
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    public_latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    public_longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    status: Mapped[str] = mapped_column(String(20), default="ativa")  # ativa, multiplicando, pausada
    accepts_visitors: Mapped[bool] = mapped_column(Boolean, default=True)


class CellMembership(IdMixin, TimestampMixin, Base):
    __tablename__ = "cell_membership"
    __table_args__ = (
        Index("uq_cell_membership_active", "cell_id", "person_id", unique=True, postgresql_where=text("left_on is null")),
        Index("ix_cell_membership_person", "person_id"),
    )

    cell_id: Mapped[int] = mapped_column(ForeignKey("cell.id"))
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    role: Mapped[str] = mapped_column(String(20), default="participante")  # participante, anfitriao, auxiliar, visitante
    joined_on: Mapped[date] = mapped_column(Date)
    left_on: Mapped[date | None] = mapped_column(Date)


class CellJoinRequest(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """'Quero participar' from the map (F1-22). The exact address goes only after acceptance."""

    __tablename__ = "cell_join_request"
    __table_args__ = (Index("ix_cell_join_request_cell_status", "cell_id", "status"),)

    cell_id: Mapped[int] = mapped_column(ForeignKey("cell.id"))
    person_id: Mapped[int] = mapped_column(ForeignKey("person.id"))
    message: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="pendente")  # pendente, aceito, encaminhado, recusado
    forwarded_to_cell_id: Mapped[int | None] = mapped_column(ForeignKey("cell.id"))
    resolved_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CellMeeting(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """The weekly report of a group (F1-21). Presences live in ``attendance`` with context ``cell_meeting``."""

    __tablename__ = "cell_meeting"
    __table_args__ = (UniqueConstraint("cell_id", "held_on"),)

    cell_id: Mapped[int] = mapped_column(ForeignKey("cell.id"))
    held_on: Mapped[date] = mapped_column(Date)
    # Sent by the phone, so a report sent twice after a connection drop is stored once.
    client_id: Mapped[uuid.UUID] = mapped_column(Uuid, unique=True)
    visitors_count: Mapped[int] = mapped_column(Integer, default=0)
    # Note 5 of the matrix: the treasury sees only aggregates of the offering.
    offering_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    notes: Mapped[str | None] = mapped_column(Text)
    submitted_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
