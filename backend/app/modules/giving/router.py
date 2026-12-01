"""Contributions and offerings (F1-30, F1-31).

Matrix rows:
- "Contribuições próprias" (own_giving, V E·p): members and above give and see their own history;
- "Contribuições de todos" (all_giving):
  - treasury: V E ⤓ (confirms, records offerings, exports);
  - fiscal council and pastors: V¹⁰, totals per fund and month only (note 10);
  - senior pastor: V ⤓, names and amounts included.
"""

import csv
import io
from datetime import date, timedelta
from decimal import Decimal

import segno
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import forbidden, not_found
from app.core.time import local_tz, utcnow
from app.modules.access.deps import client_ip, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.giving import service as giving
from app.modules.giving.models import Donation, GivingFund, ServiceOffering
from app.modules.outbox import service as outbox
from app.modules.people import records
from app.modules.people import service as people
from app.modules.services import service as services

router = APIRouter(prefix="/giving", tags=["contribuições"])
me_router = APIRouter(prefix="/me", tags=["perfil"])

treasury_reader = require("all_giving.read")
treasury_writer = require("all_giving.write")
treasury_exporter = require("all_giving.export")
own_reader = require("own_giving.read")
own_writer = require("own_giving.write")


class GiveIn(BaseModel):
    fund_id: str
    amount: str = Field(max_length=20)


class ConfirmIn(BaseModel):
    paid_on: date
    amount: str | None = Field(default=None, max_length=20)


class ManualIn(BaseModel):
    person_id: str | None = None
    fund_id: str
    amount: str = Field(max_length=20)
    method: str = Field(pattern="^(pix|dinheiro|transferencia)$")
    paid_on: date
    note: str | None = Field(default=None, max_length=200)


class OfferingIn(BaseModel):
    received_on: date
    service_id: str | None = None
    fund_id: str
    method: str = Field(pattern="^(dinheiro|pix)$")
    amount: str = Field(max_length=20)
    counted_by: str | None = Field(default=None, max_length=150)
    note: str | None = Field(default=None, max_length=500)


class FundIn(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None


# --- reach ----------------------------------------------------------------------------------


def _full(ctx: AccessContext, permission: str) -> bool:
    """A whole-church grant without notes: names and amounts of each contribution."""
    return any(
        g.permission == permission and not g.notes and (g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church")) for g in ctx.grants
    )


def _names(ctx: AccessContext) -> None:
    if not _full(ctx, "all_giving.read"):
        raise forbidden("Você vê só os totais por fundo e mês.")


def _month(value: str | None) -> date:
    today = utcnow().astimezone(local_tz()).date()
    if not value:
        return today.replace(day=1)
    year, month = (int(x) for x in value.split("-")[:2])
    return date(year, month, 1)


# --- output ---------------------------------------------------------------------------------


def _fund_out(f: GivingFund) -> dict:
    return {"id": str(f.public_id), "name": f.name, "description": f.description, "is_active": f.is_active}


def _donation_out(db: Session, d: Donation, *, with_person: bool = False, with_pix: bool = False) -> dict:
    fund = db.get(GivingFund, d.fund_id)
    out = {
        "id": str(d.public_id),
        "fund": fund.name if fund else "",
        "amount": f"{d.amount:.2f}",
        "status": d.status,
        "status_label": giving.STATUS_LABEL[d.status],
        "source": d.source,
        "method": giving.METHOD_LABEL.get(d.method, d.method),
        "txid": d.txid,
        "created_at": d.created_at,
        "paid_on": d.paid_on,
        "receipt_number": d.receipt_number,
        "note": d.note,
    }
    if with_person:
        person = people.get_person(db, d.person_id) if d.person_id else None
        out["person"] = {"id": str(person.public_id), "name": person.display_name, "cpf": person.cpf} if person else None
    if with_pix and d.status == "aguardando" and d.txid and fund is not None:
        code = giving.pix_payload(d, fund)
        out["pix"] = {"copy_paste": code, "qr_image": segno.make(code, error="m").svg_data_uri(scale=6, border=2)}
    return out


def _offering_out(db: Session, o: ServiceOffering) -> dict:
    fund = db.get(GivingFund, o.fund_id)
    service = services.service_by_id(db, o.service_id) if o.service_id else None
    return {
        "id": str(o.public_id),
        "received_on": o.received_on,
        "service": {"id": str(service.public_id), "name": service.name, "starts_at": service.starts_at} if service else None,
        "fund": fund.name if fund else "",
        "method": giving.METHOD_LABEL.get(o.method, o.method),
        "amount": f"{o.amount:.2f}",
        "counted_by": o.counted_by,
        "note": o.note,
    }


# --- the member -----------------------------------------------------------------------------


@me_router.get("/giving")
def my_giving(db: Session = Depends(get_db), ctx: AccessContext = Depends(own_reader)) -> dict:
    items = giving.history(db, ctx.person_id)
    confirmed = [d for d in items if d.status == "confirmada"]
    year = utcnow().astimezone(local_tz()).year
    return {
        "funds": [_fund_out(f) for f in giving.funds(db)],
        "items": [_donation_out(db, d) for d in items],
        "year_total": f"{sum((d.amount for d in confirmed if d.paid_on and d.paid_on.year == year), start=Decimal(0)):.2f}",
    }


@me_router.post("/giving", status_code=201)
def give(body: GiveIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(own_writer)) -> dict:
    donation = giving.start(db, person_id=ctx.person_id, fund=giving.fund_by_public_id(db, body.fund_id), amount=giving.parse_amount(body.amount))
    db.commit()
    return _donation_out(db, donation, with_pix=True)


@me_router.get("/giving/{donation_id}")
def my_donation(donation_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(own_reader)) -> dict:
    donation = giving.by_public_id(db, donation_id)
    if donation.person_id != ctx.person_id:
        raise not_found("Contribuição não encontrada.")
    out = _donation_out(db, donation, with_pix=True)
    person = people.get_person(db, ctx.person_id)
    out["person"] = {"name": person.full_name if person else "", "cpf": person.cpf if person else None}
    return out


@me_router.post("/giving/{donation_id}/cancel")
def cancel_mine(donation_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(own_writer)) -> dict:
    donation = giving.by_public_id(db, donation_id)
    giving.cancel_mine(db, donation, ctx.person_id)
    db.commit()
    return _donation_out(db, donation)


# --- treasury -------------------------------------------------------------------------------


@router.get("/summary")
def summary(month: str | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_reader)) -> dict:
    """Totals per fund in the month. Everyone with "Contribuições de todos" sees this (note 10)."""
    first = _month(month)
    totals = giving.month_totals(db, first)
    return {
        "month": first.strftime("%Y-%m"),
        "can_see_names": _full(ctx, "all_giving.read"),
        "can_edit": ctx.has_any("all_giving.write"),
        "can_export": ctx.has_any("all_giving.export"),
        "waiting": len(giving.waiting(db)) if _full(ctx, "all_giving.read") else None,
        "funds": [
            {"fund": t.fund.name, "contributions": f"{t.contributions:.2f}", "offerings": f"{t.offerings:.2f}", "total": f"{t.total:.2f}"}
            for t in totals
            if t.fund.is_active or t.total
        ],
        "total": f"{sum((t.total for t in totals), start=Decimal(0)):.2f}",
    }


@router.get("/donations")
def list_donations(
    status: str | None = Query(default=None, pattern="^(aguardando|confirmada|nao_encontrada)$"),
    month: str | None = None,
    db: Session = Depends(get_db),
    ctx: AccessContext = Depends(treasury_reader),
) -> list[dict]:
    _names(ctx)
    items = giving.list_donations(db, status=status, month=_month(month) if month else None)
    return [_donation_out(db, d, with_person=True) for d in items]


@router.post("/donations/{donation_id}/confirm")
def confirm(donation_id: str, body: ConfirmIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_writer)) -> dict:
    donation = giving.by_public_id(db, donation_id)
    giving.confirm(db, donation, paid_on=body.paid_on, amount=giving.parse_amount(body.amount) if body.amount else None, account_id=ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="giving.confirm", entity="donation", entity_id=donation.id, ip=client_ip(request))
    outbox.commit(db)
    return _donation_out(db, donation, with_person=True)


@router.post("/donations/{donation_id}/not-found")
def mark_not_found(donation_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_writer)) -> dict:
    donation = giving.by_public_id(db, donation_id)
    giving.not_found_in_statement(db, donation)
    audit.record(db, actor_account_id=ctx.account_id, action="giving.not_found", entity="donation", entity_id=donation.id, ip=client_ip(request))
    db.commit()
    return _donation_out(db, donation, with_person=True)


@router.post("/donations", status_code=201)
def record_manual(body: ManualIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_writer)) -> dict:
    person = records.by_public_id(db, body.person_id) if body.person_id else None
    donation = giving.record_manual(
        db,
        person_id=person.id if person else None,
        fund=giving.fund_by_public_id(db, body.fund_id),
        amount=giving.parse_amount(body.amount),
        method=body.method,
        paid_on=body.paid_on,
        note=body.note,
        account_id=ctx.account_id,
    )
    audit.record(db, actor_account_id=ctx.account_id, action="giving.manual", entity="donation", entity_id=donation.id, ip=client_ip(request))
    outbox.commit(db)
    return _donation_out(db, donation, with_person=True)


@router.get("/people")
def find_person(q: str = "", db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_writer)) -> list[dict]:
    """Name and CPF only, to attach a manual contribution to someone (note 1)."""
    if len(q.strip()) < 2:
        return []
    rows, _ = records.search(db, q, limit=10)
    return [{"id": str(p.public_id), "name": p.display_name, "cpf": p.cpf} for p, _ in rows]


@router.get("/donations.csv")
def export_donations(
    request: Request, month: str | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_exporter)
) -> StreamingResponse:
    first = _month(month)
    buffer = io.StringIO()
    buffer.write("﻿")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Recibo", "Data do pagamento", "Fundo", "Valor", "Forma", "Origem", "Nome", "CPF", "Identificador Pix"])
    for d in giving.list_donations(db, status="confirmada", month=first):
        row = _donation_out(db, d, with_person=True)
        person = row["person"] or {}
        writer.writerow(
            [
                d.receipt_number,
                f"{d.paid_on:%d/%m/%Y}",
                row["fund"],
                row["amount"].replace(".", ","),
                row["method"],
                d.source,
                person.get("name", "Anônimo"),
                person.get("cpf") or "",
                d.txid or "",
            ]
        )
    audit.record(db, actor_account_id=ctx.account_id, action="giving.export", entity="donation", entity_id=None, ip=client_ip(request))
    db.commit()
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="contribuicoes-{first:%Y-%m}.csv"'},
    )


@router.get("/funds")
def list_funds(db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_reader)) -> list[dict]:
    return [_fund_out(f) for f in giving.funds(db, active_only=False)]


@router.post("/funds", status_code=201)
def create_fund(body: FundIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_writer)) -> dict:
    fund = giving.save_fund(db, body.model_dump(exclude_unset=True))
    db.commit()
    return _fund_out(fund)


@router.patch("/funds/{fund_id}")
def update_fund(fund_id: str, body: FundIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_writer)) -> dict:
    fund = giving.save_fund(db, body.model_dump(exclude_unset=True), giving.fund_by_public_id(db, fund_id))
    db.commit()
    return _fund_out(fund)


@router.get("/offerings")
def list_offerings(month: str | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_reader)) -> list[dict]:
    _names(ctx)
    return [_offering_out(db, o) for o in giving.offerings(db, _month(month))]


@router.post("/offerings", status_code=201)
def record_offering(body: OfferingIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_writer)) -> dict:
    service = services.get_service(db, body.service_id) if body.service_id else None
    offering = giving.record_offering(
        db,
        received_on=body.received_on,
        service_id=service.id if service else None,
        fund=giving.fund_by_public_id(db, body.fund_id),
        method=body.method,
        amount=giving.parse_amount(body.amount),
        counted_by=body.counted_by,
        note=body.note,
        account_id=ctx.account_id,
    )
    audit.record(db, actor_account_id=ctx.account_id, action="giving.offering", entity="service_offering", entity_id=offering.id, ip=client_ip(request))
    db.commit()
    return _offering_out(db, offering)


@router.delete("/offerings/{offering_id}")
def delete_offering(offering_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_writer)) -> dict:
    offering = giving.offering_by_public_id(db, offering_id)
    audit.record(db, actor_account_id=ctx.account_id, action="giving.offering_delete", entity="service_offering", entity_id=offering.id, ip=client_ip(request))
    db.delete(offering)
    db.commit()
    return {"ok": True}


@router.get("/services")
def recent_services(db: Session = Depends(get_db), ctx: AccessContext = Depends(treasury_writer)) -> list[dict]:
    """Services of the last 3 weeks, to attach an offering."""
    now = utcnow()
    items = services.upcoming(db, now - timedelta(days=21), now + timedelta(hours=12), include_cancelled=False)
    return [{"id": str(s.public_id), "name": s.name, "starts_at": s.starts_at} for s in reversed(items)]
