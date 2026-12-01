"""Contributions by Pix on the church's CNPJ key and the service offerings (M6: F1-30, F1-31, ADR 0011)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, PublicIdMixin, TimestampMixin


class GivingFund(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """Where the money goes: dízimo, oferta, missões. The treasury adds and turns off funds."""

    __tablename__ = "giving_fund"

    key: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Donation(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """One contribution. From the app it starts "aguardando" with a static Pix QR; the treasury confirms it
    against the bank statement. A manual one (cash, Pix straight to the key) starts confirmed."""

    __tablename__ = "donation"
    __table_args__ = (Index("ix_donation_status_created", "status", "created_at"), Index("ix_donation_person", "person_id"))

    person_id: Mapped[int | None] = mapped_column(ForeignKey("person.id", ondelete="SET NULL"))  # null = anonymous
    fund_id: Mapped[int] = mapped_column(ForeignKey("giving_fund.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    # aguardando (QR generated), confirmada, cancelada (by the member), nao_encontrada (treasury did not find it)
    status: Mapped[str] = mapped_column(String(20), default="aguardando")
    source: Mapped[str] = mapped_column(String(20), default="app")  # app, manual
    method: Mapped[str] = mapped_column(String(20), default="pix")  # pix, dinheiro, transferencia
    txid: Mapped[str | None] = mapped_column(String(25), unique=True)  # identifier inside the Pix QR
    paid_on: Mapped[date | None] = mapped_column(Date)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    receipt_number: Mapped[str | None] = mapped_column(String(20), unique=True)  # 2026-000123
    note: Mapped[str | None] = mapped_column(String(200))


class ServiceOffering(IdMixin, PublicIdMixin, TimestampMixin, Base):
    """Money received during a service, counted by the treasury (F1-31). No names: only totals."""

    __tablename__ = "service_offering"
    __table_args__ = (Index("ix_service_offering_date", "received_on"),)

    received_on: Mapped[date] = mapped_column(Date)
    service_id: Mapped[int | None] = mapped_column(ForeignKey("service.id", ondelete="SET NULL"))
    fund_id: Mapped[int] = mapped_column(ForeignKey("giving_fund.id"))
    method: Mapped[str] = mapped_column(String(20))  # dinheiro, pix
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    counted_by: Mapped[str | None] = mapped_column(String(150))  # who counted, as written on the envelope
    note: Mapped[str | None] = mapped_column(Text)
    recorded_by_account_id: Mapped[int | None] = mapped_column(BigInteger)


class ReceiptCounter(IdMixin, Base):
    """Sequential receipt numbers per year, without gaps."""

    __tablename__ = "receipt_counter"
    __table_args__ = (UniqueConstraint("year"),)

    year: Mapped[int] = mapped_column(Integer)
    last_number: Mapped[int] = mapped_column(Integer, default=0)
