"""Contributions and service offerings (M6: F1-30, F1-31).

Following ADR 0011: the app generates a static Pix QR on the church's CNPJ key, with fund, amount and a
unique identifier. The money falls straight into the church's account, with no intermediary. The
contribution waits until the treasury confirms it against the bank statement; then the member receives
the receipt. Phase 2 automates the confirmation through the bank's API.
"""

import re
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import extract, func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import Email, render, send_email
from app.core.errors import bad_request, conflict, not_found
from app.core.time import local_tz, utcnow
from app.modules.giving import pix
from app.modules.giving.models import Donation, GivingFund, ReceiptCounter, ServiceOffering
from app.modules.identity.models import UserAccount
from app.modules.notifications import service as notifications
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people import service as people

SEED = [
    ("dizimo", "Dízimo", "A décima parte, entregue com gratidão."),
    ("oferta", "Oferta", "Ofertas voluntárias para a obra da igreja."),
    ("missoes", "Missões", "Sustento de missionários e projetos missionários."),
]
MIN_AMOUNT = Decimal("1.00")
MAX_AMOUNT = Decimal("100000.00")
TXID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
STALE_DAYS = 30  # an unpaid QR leaves the treasury list after this, as "não encontrada"
RECEIPT_EMAIL = "giving_receipt_email"
STATUS_LABEL = {"aguardando": "Aguardando confirmação", "confirmada": "Confirmada", "cancelada": "Cancelada", "nao_encontrada": "Não encontrada no extrato"}
METHOD_LABEL = {"pix": "Pix", "dinheiro": "Dinheiro", "transferencia": "Transferência"}


def ensure_funds(db: Session) -> None:
    if db.scalar(select(GivingFund.id).limit(1)) is not None:
        return
    for order, (key, name, description) in enumerate(SEED):
        db.add(GivingFund(key=key, name=name, description=description, sort_order=order))
    db.flush()


def funds(db: Session, active_only: bool = True) -> list[GivingFund]:
    stmt = select(GivingFund).order_by(GivingFund.sort_order, GivingFund.name)
    if active_only:
        stmt = stmt.where(GivingFund.is_active.is_(True))
    return list(db.scalars(stmt))


def fund_by_public_id(db: Session, public_id: str) -> GivingFund:
    uid = records._uuid(public_id)
    fund = db.scalar(select(GivingFund).where(GivingFund.public_id == uid)) if uid else None
    if fund is None:
        raise not_found("Fundo não encontrado.")
    return fund


def _key(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return "_".join(re.findall(r"[a-z0-9]+", plain))[:40] or "fundo"


def save_fund(db: Session, data: dict, fund: GivingFund | None = None) -> GivingFund:
    name = " ".join((data.get("name") or (fund.name if fund else "")).split())[:80]
    if len(name) < 2:
        raise bad_request("invalid_name", "Informe o nome do fundo.")
    if fund is None:
        key = _key(name)
        if db.scalar(select(GivingFund.id).where(GivingFund.key == key)) is not None:
            raise conflict("fund_exists", "Já existe um fundo com esse nome.")
        fund = GivingFund(key=key, name=name, sort_order=len(funds(db, active_only=False)))
        db.add(fund)
    fund.name = name
    if "description" in data:
        fund.description = (data["description"] or "").strip()[:200] or None
    if data.get("is_active") is not None:
        fund.is_active = data["is_active"]
    db.flush()
    return fund


def parse_amount(value: str | float | Decimal) -> Decimal:
    try:
        amount = Decimal(str(value).replace(",", ".")).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise bad_request("invalid_amount", "Valor inválido.") from exc
    if not MIN_AMOUNT <= amount <= MAX_AMOUNT:
        raise bad_request("invalid_amount", "Informe um valor entre R$ 1,00 e R$ 100.000,00.")
    return amount


# --- contributions from the app -------------------------------------------------------------


def _new_txid(db: Session) -> str:
    for _ in range(10):
        txid = "MER" + "".join(secrets.choice(TXID_ALPHABET) for _ in range(12))
        if db.scalar(select(Donation.id).where(Donation.txid == txid)) is None:
            return txid
    raise RuntimeError("Não foi possível gerar um identificador único.")


def pix_payload(donation: Donation, fund: GivingFund) -> str:
    settings = get_settings()
    return pix.payload(
        key=settings.pix_key, name=settings.pix_name, city=settings.pix_city, amount=donation.amount, txid=donation.txid or "***", description=fund.name
    )


def start(db: Session, *, person_id: int, fund: GivingFund, amount: Decimal) -> Donation:
    """A contribution from the app: the QR is generated now and the treasury confirms it later."""
    if not fund.is_active:
        raise bad_request("inactive_fund", "Esse fundo não recebe contribuições agora.")
    donation = Donation(person_id=person_id, fund_id=fund.id, amount=amount, status="aguardando", source="app", method="pix", txid=_new_txid(db))
    db.add(donation)
    db.flush()
    return donation


def by_public_id(db: Session, public_id: str) -> Donation:
    uid = records._uuid(public_id)
    donation = db.scalar(select(Donation).where(Donation.public_id == uid)) if uid else None
    if donation is None:
        raise not_found("Contribuição não encontrada.")
    return donation


def cancel_mine(db: Session, donation: Donation, person_id: int) -> None:
    """The member did not pay the QR: it leaves the treasury's list."""
    if donation.person_id != person_id:
        raise not_found("Contribuição não encontrada.")
    if donation.status != "aguardando":
        raise conflict("not_waiting", "Essa contribuição não está mais aguardando.")
    donation.status = "cancelada"
    db.flush()


def history(db: Session, person_id: int, limit: int = 100) -> list[Donation]:
    return list(
        db.scalars(select(Donation).where(Donation.person_id == person_id, Donation.status != "cancelada").order_by(Donation.created_at.desc()).limit(limit))
    )


# --- treasury -------------------------------------------------------------------------------


def _next_receipt(db: Session, year: int) -> str:
    """Sequential per year, safe under concurrency (row lock on the counter)."""
    counter = db.scalar(select(ReceiptCounter).where(ReceiptCounter.year == year).with_for_update())
    if counter is None:
        counter = ReceiptCounter(year=year, last_number=0)
        db.add(counter)
        db.flush()
    counter.last_number += 1
    db.flush()
    return f"{year}-{counter.last_number:06d}"


def confirm(db: Session, donation: Donation, *, paid_on: date, amount: Decimal | None, account_id: int | None) -> None:
    """The treasury found the payment in the statement. The amount can be corrected (the member typed one
    value and paid another); the receipt goes out with what really came in."""
    if donation.status not in ("aguardando", "nao_encontrada"):
        raise conflict("not_waiting", "Essa contribuição não está aguardando confirmação.")
    if paid_on > utcnow().astimezone(local_tz()).date():
        raise bad_request("future_date", "A data do pagamento não pode ser no futuro.")
    if amount is not None:
        donation.amount = amount
    donation.status = "confirmada"
    donation.paid_on = paid_on
    donation.confirmed_at = utcnow()
    donation.confirmed_by_account_id = account_id
    donation.receipt_number = _next_receipt(db, paid_on.year)
    db.flush()
    if donation.person_id is not None:
        outbox.enqueue(db, RECEIPT_EMAIL, {"donation_id": donation.id})
        notifications.notify(
            db,
            {donation.person_id},
            "contribuicoes",
            "Contribuição recebida",
            f"{brl(donation.amount)} · recibo {donation.receipt_number}",
            f"/app/contribuir/{donation.public_id}",
        )


def not_found_in_statement(db: Session, donation: Donation) -> None:
    if donation.status != "aguardando":
        raise conflict("not_waiting", "Essa contribuição não está aguardando confirmação.")
    donation.status = "nao_encontrada"
    db.flush()


def record_manual(
    db: Session, *, person_id: int | None, fund: GivingFund, amount: Decimal, method: str, paid_on: date, note: str | None, account_id: int | None
) -> Donation:
    """A contribution received outside the app (an envelope with name, a Pix straight to the key)."""
    if method not in METHOD_LABEL:
        raise bad_request("invalid_method", "Forma de pagamento inválida.")
    donation = Donation(
        person_id=person_id, fund_id=fund.id, amount=amount, status="aguardando", source="manual", method=method, note=(note or "").strip()[:200] or None
    )
    db.add(donation)
    db.flush()
    confirm(db, donation, paid_on=paid_on, amount=None, account_id=account_id)
    return donation


def waiting(db: Session) -> list[Donation]:
    return list(db.scalars(select(Donation).where(Donation.status == "aguardando").order_by(Donation.created_at)))


def list_donations(db: Session, *, status: str | None, month: date | None, limit: int = 500) -> list[Donation]:
    stmt = select(Donation).where(Donation.status != "cancelada")
    if status:
        stmt = stmt.where(Donation.status == status)
    if month:
        stmt = stmt.where(extract("year", Donation.paid_on) == month.year, extract("month", Donation.paid_on) == month.month)
    return list(db.scalars(stmt.order_by(Donation.created_at.desc()).limit(limit)))


def expire_stale(db: Session, now: datetime | None = None) -> int:
    """QR codes never paid leave the waiting list after 30 days (the treasury can still confirm them)."""
    limit = (now or utcnow()) - timedelta(days=STALE_DAYS)
    result = db.execute(
        update(Donation).where(Donation.status == "aguardando", Donation.source == "app", Donation.created_at < limit).values(status="nao_encontrada")
    )
    return result.rowcount or 0


# --- service offerings ----------------------------------------------------------------------


def record_offering(
    db: Session,
    *,
    received_on: date,
    service_id: int | None,
    fund: GivingFund,
    method: str,
    amount: Decimal,
    counted_by: str | None,
    note: str | None,
    account_id: int | None,
) -> ServiceOffering:
    if method not in ("dinheiro", "pix"):
        raise bad_request("invalid_method", "Use dinheiro ou Pix.")
    if received_on > utcnow().astimezone(local_tz()).date():
        raise bad_request("future_date", "A data não pode ser no futuro.")
    offering = ServiceOffering(
        received_on=received_on,
        service_id=service_id,
        fund_id=fund.id,
        method=method,
        amount=amount,
        counted_by=(counted_by or "").strip()[:150] or None,
        note=(note or "").strip()[:500] or None,
        recorded_by_account_id=account_id,
    )
    db.add(offering)
    db.flush()
    return offering


def offering_by_public_id(db: Session, public_id: str) -> ServiceOffering:
    uid = records._uuid(public_id)
    offering = db.scalar(select(ServiceOffering).where(ServiceOffering.public_id == uid)) if uid else None
    if offering is None:
        raise not_found("Lançamento não encontrado.")
    return offering


def offerings(db: Session, month: date) -> list[ServiceOffering]:
    return list(
        db.scalars(
            select(ServiceOffering)
            .where(extract("year", ServiceOffering.received_on) == month.year, extract("month", ServiceOffering.received_on) == month.month)
            .order_by(ServiceOffering.received_on.desc(), ServiceOffering.id.desc())
        )
    )


# --- totals ---------------------------------------------------------------------------------


@dataclass
class FundTotal:
    fund: GivingFund
    contributions: Decimal
    offerings: Decimal

    @property
    def total(self) -> Decimal:
        return self.contributions + self.offerings


def month_totals(db: Session, month: date) -> list[FundTotal]:
    """Money in per fund in the month: confirmed contributions (by payment date) plus offerings. Aggregates only (note 10)."""
    contributions = dict(
        db.execute(
            select(Donation.fund_id, func.coalesce(func.sum(Donation.amount), 0))
            .where(Donation.status == "confirmada", extract("year", Donation.paid_on) == month.year, extract("month", Donation.paid_on) == month.month)
            .group_by(Donation.fund_id)
        ).all()
    )
    offered = dict(
        db.execute(
            select(ServiceOffering.fund_id, func.coalesce(func.sum(ServiceOffering.amount), 0))
            .where(extract("year", ServiceOffering.received_on) == month.year, extract("month", ServiceOffering.received_on) == month.month)
            .group_by(ServiceOffering.fund_id)
        ).all()
    )
    return [FundTotal(f, Decimal(contributions.get(f.id, 0)), Decimal(offered.get(f.id, 0))) for f in funds(db, active_only=False)]


# --- receipt ------------------------------------------------------------------------------


def brl(value: Decimal) -> str:
    whole, cents = f"{value:.2f}".split(".")
    return f"R$ {int(whole):,}".replace(",", ".") + f",{cents}"


@outbox.handler(RECEIPT_EMAIL)
def _send_receipt(db: Session, payload: dict) -> None:
    donation = db.get(Donation, payload["donation_id"])
    if donation is None or donation.status != "confirmada" or donation.person_id is None:
        return
    person = people.get_person(db, donation.person_id)
    to = (person.email if person else None) or db.scalar(select(UserAccount.email).where(UserAccount.person_id == donation.person_id))
    fund = db.get(GivingFund, donation.fund_id)
    if person is None or not to or fund is None:
        return
    paragraphs = [
        f"Olá, {person.display_name.split()[0]}! Recebemos sua contribuição. Obrigado pela fidelidade e generosidade.",
        f"{fund.name} · {brl(donation.amount)} · pago em {donation.paid_on:%d/%m/%Y}.",
        "O comprovante fica guardado no app, em Contribuir.",
    ]
    text, html = render(
        "Contribuição recebida", paragraphs, highlight=donation.receipt_number, button=("Ver no app", f"{get_settings().public_url}/app/contribuir")
    )
    send_email(Email(to=to, subject=f"Comprovante {donation.receipt_number} · {fund.name}", text=text, html=html))


# --- data retention (LGPD, 12 months) ---------------------------------------------------------


def donor_ids(db: Session) -> set[int]:
    """People with any donation: the records stay for the tax period, so the person stays too."""
    return set(db.scalars(select(Donation.person_id).where(Donation.person_id.is_not(None))))
