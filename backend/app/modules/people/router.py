"""People, families, registration settings and the timeline (F1-08, F1-09, F1-11).

Reach comes from the permission matrix: the secretariat and pastors see the whole church; the
treasury sees only name and CPF (note 1); leaders see their cell, network or ministry, which
exist from milestone M3 on; everyone edits their own profile and the dependents of their family.
"""

import csv
import io
from datetime import date, datetime
from typing import Literal

import segno
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core import br, ratelimit
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError, bad_request, forbidden, not_found
from app.modules.access.deps import client_ip, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.people import records, reviews
from app.modules.people import service as base
from app.modules.people.models import CustomFieldDefinition, Person, PersonStatus
from app.modules.privacy import service as privacy

router = APIRouter(prefix="/people", tags=["pessoas"])
me_router = APIRouter(prefix="/me", tags=["perfil"])
public_router = APIRouter(prefix="/public", tags=["público"])

# Note 1 of the matrix: the treasury sees name and CPF only, to issue receipts.
TREASURY_NOTE = 1

Gender = Literal["feminino", "masculino"]
Marital = Literal["solteiro", "casado", "uniao_estavel", "divorciado", "viuvo"]
Relation = Literal["responsavel", "conjuge", "filho", "outro"]


class PersonFields(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    social_name: str | None = Field(default=None, max_length=150)
    nickname: str | None = Field(default=None, max_length=60)
    birth_date: date | None = None
    gender: Gender | None = None
    cpf: str | None = Field(default=None, max_length=14)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    cep: str | None = Field(default=None, max_length=9)
    street: str | None = Field(default=None, max_length=150)
    number: str | None = Field(default=None, max_length=20)
    complement: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=2)
    marital_status: Marital | None = None
    custom_fields: dict | None = None


class StaffPersonFields(PersonFields):
    status_key: str | None = None
    baptism_date: date | None = None
    membership_date: date | None = None


class PersonSummary(BaseModel):
    id: str
    name: str
    full_name: str
    status: str | None = None
    status_key: str | None = None
    email: str | None = None
    phone: str | None = None
    cpf: str | None = None
    birth_date: date | None = None


class PersonDetail(BaseModel):
    id: str
    full_name: str
    social_name: str | None
    nickname: str | None
    birth_date: date | None
    gender: str | None
    cpf: str | None
    email: str | None
    phone: str | None
    cep: str | None
    street: str | None
    number: str | None
    complement: str | None
    district: str | None
    city: str | None
    state: str | None
    marital_status: str | None
    status: str
    status_key: str
    baptism_date: date | None
    membership_date: date | None
    custom_fields: dict
    has_account: bool
    is_minor: bool
    created_at: datetime


class FamilyMemberOut(BaseModel):
    id: str
    name: str
    relation: str
    relation_label: str
    birth_date: date | None
    is_minor: bool
    has_account: bool
    editable: bool
    is_you: bool = False


class FamilyOut(BaseModel):
    id: str
    name: str
    manages: bool
    members: list[FamilyMemberOut]


class TimelineOut(BaseModel):
    id: int
    kind: str
    title: str
    occurred_at: datetime
    sensitivity: str


class StatusIn(BaseModel):
    name: str | None = Field(default=None, max_length=60)
    counts_as_member: bool | None = None
    allows_login: bool | None = None
    is_active: bool | None = None
    sort_order: int | None = None


class StatusOut(BaseModel):
    key: str
    name: str
    counts_as_member: bool
    allows_login: bool
    is_active: bool
    sort_order: int


class FieldIn(BaseModel):
    label: str | None = Field(default=None, max_length=80)
    field_type: Literal["text", "number", "date", "boolean", "select"] | None = None
    options: list[str] | None = Field(default=None, max_length=50)
    required: bool | None = None
    is_active: bool | None = None
    sort_order: int | None = None


class FieldOut(BaseModel):
    key: str
    label: str
    field_type: str
    options: list[str]
    required: bool
    is_active: bool
    sort_order: int


class NewMember(BaseModel):
    """A relative added to the family. A minor child needs the guardian's consent (LGPD art. 14)."""

    full_name: str = Field(max_length=150)
    relation: Relation
    birth_date: date | None = None
    gender: Gender | None = None
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    guardian_consent: bool = False


class StaffMemberIn(BaseModel):
    person_id: str
    relation: Relation
    guardian_consent: bool = False


class StaffHouseholdIn(BaseModel):
    name: str | None = Field(default=None, max_length=150)
    relation: Relation = "responsavel"


class ReviewPerson(BaseModel):
    id: str
    name: str
    status: str
    email: str | None
    phone: str | None
    birth_date: date | None
    has_account: bool
    created_at: datetime


class ReviewOut(BaseModel):
    id: int
    kind: str
    kind_label: str
    source: str
    source_label: str
    status: str
    created_at: datetime
    person: ReviewPerson
    matched: ReviewPerson | None
    details: dict


class ConfirmIn(BaseModel):
    status_key: str | None = None


class MergeIn(BaseModel):
    keep: Literal["existing", "new"]


HowFound = Literal["convite", "familia", "redes_sociais", "youtube", "passando", "evento", "outro"]


class VisitorIn(BaseModel):
    """The "Sou visitante" card (F1-12). ``website`` is a trap field that people never see."""

    full_name: str = Field(min_length=3, max_length=150)
    phone: str = Field(max_length=20)
    email: EmailStr | None = None
    how_found: HowFound | None = None
    message: str | None = Field(default=None, max_length=500)
    contact_consent: bool
    source: Literal["site", "qr"] = "site"
    website: str = ""


# --- helpers --------------------------------------------------------------------------------


def _summary(person: Person, status: PersonStatus, *, limited: bool) -> PersonSummary:
    if limited:
        return PersonSummary(id=str(person.public_id), name=person.display_name, full_name=person.full_name, cpf=person.cpf)
    return PersonSummary(
        id=str(person.public_id),
        name=person.display_name,
        full_name=person.full_name,
        status=status.name,
        status_key=status.key,
        email=person.email,
        phone=person.phone,
        birth_date=person.birth_date,
    )


def _detail(db: Session, person: Person) -> PersonDetail:
    status = base.get_status(db, person)
    return PersonDetail(
        id=str(person.public_id),
        full_name=person.full_name,
        social_name=person.social_name,
        nickname=person.nickname,
        birth_date=person.birth_date,
        gender=person.gender,
        cpf=person.cpf,
        email=person.email,
        phone=person.phone,
        cep=person.cep,
        street=person.street,
        number=person.number,
        complement=person.complement,
        district=person.district,
        city=person.city,
        state=person.state,
        marital_status=person.marital_status,
        status=status.name,
        status_key=status.key,
        baptism_date=person.baptism_date,
        membership_date=person.membership_date,
        custom_fields=person.custom_fields or {},
        has_account=records.has_account(db, person.id),
        is_minor=base.is_minor(person),
        created_at=person.created_at,
    )


def _families(db: Session, person_id: int, viewer_person_id: int | None, *, staff: bool) -> list[FamilyOut]:
    out = []
    for family in records.families_of(db, person_id):
        manages = staff or (
            viewer_person_id is not None and any(m.person.id == viewer_person_id and m.relation in records.MANAGING_RELATIONS for m in family.members)
        )
        out.append(
            FamilyOut(
                id=str(family.household.public_id),
                name=family.household.name,
                manages=manages,
                members=[
                    FamilyMemberOut(
                        id=str(m.person.public_id),
                        name=m.person.display_name,
                        relation=m.relation,
                        relation_label=records.RELATIONS[m.relation],
                        birth_date=m.person.birth_date,
                        is_minor=base.is_minor(m.person),
                        has_account=m.has_account,
                        editable=staff or (manages and not m.has_account) or m.person.id == viewer_person_id,
                        is_you=m.person.id == viewer_person_id,
                    )
                    for m in family.members
                ],
            )
        )
    return out


def _review_person(db: Session, person: Person, status: PersonStatus) -> ReviewPerson:
    return ReviewPerson(
        id=str(person.public_id),
        name=person.display_name,
        status=status.name,
        email=person.email,
        phone=person.phone,
        birth_date=person.birth_date,
        has_account=records.has_account(db, person.id),
        created_at=person.created_at,
    )


def _review_out(db: Session, row: reviews.ReviewRow) -> ReviewOut:
    r = row.review
    return ReviewOut(
        id=r.id,
        kind=r.kind,
        kind_label=reviews.KINDS.get(r.kind, r.kind),
        source=r.source,
        source_label=reviews.SOURCES.get(r.source, r.source),
        status=r.status,
        created_at=r.created_at,
        person=_review_person(db, row.person, row.status),
        matched=_review_person(db, row.matched, row.matched_status) if row.matched and row.matched_status else None,
        details={k: v for k, v in (r.details or {}).items() if k != "other_matches"},
    )


def _staff_write(ctx: AccessContext) -> None:
    if not ctx.church_wide("people.write"):
        raise forbidden()


def _read_scope(db: Session, ctx: AccessContext) -> set[int] | None:
    """People the caller may read: None for the whole church, or those of their MER HOME (leaders,
    supervisors) and of their ministries (ministry leaders)."""
    if ctx.church_wide("people.read"):
        return None
    from app.modules.cells import service as cells  # cells and ministries read people: import here to avoid a cycle
    from app.modules.ministries import service as ministries

    return (cells.people_in_scope(db, ctx, "people.read") or set()) | (ministries.people_in_scope(db, ctx, "people.read") or set())


def _readable(db: Session, ctx: AccessContext, person_id: str) -> Person:
    scope = _read_scope(db, ctx)
    person = records.by_public_id(db, person_id)
    if scope is not None and person.id not in scope:
        raise not_found("Pessoa não encontrada.")
    return person


def _limited(ctx: AccessContext) -> bool:
    return TREASURY_NOTE in ctx.notes("people.read")


def _require_guardian_consent(db: Session, child: Person, guardian: Person, given: bool, actor_account_id: int | None, ip: str | None) -> None:
    if not base.is_minor(child) and child.birth_date is not None:
        return
    if not given:
        raise bad_request("guardian_consent_required", "Para cadastrar uma criança, o responsável precisa autorizar o uso dos dados dela.")
    if base.is_minor(guardian):
        raise bad_request("guardian_minor", "O responsável precisa ser maior de idade.")
    privacy.set_consent(db, person_id=child.id, purpose="dados_crianca", granted=True, given_by_person_id=guardian.id, actor_account_id=actor_account_id, ip=ip)


# --- staff: people --------------------------------------------------------------------------


@router.get("")
def list_people(
    q: str = "",
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    ctx: AccessContext = Depends(require("people.read")),
) -> dict:
    scope = _read_scope(db, ctx)
    limit = max(1, min(limit, 200))
    rows, total = records.search(db, q, None if _limited(ctx) else status, limit=limit, offset=max(0, offset), only_ids=scope)
    return {"total": total, "items": [_summary(p, s, limited=_limited(ctx)) for p, s in rows]}


@router.get("/export.csv")
def export_people(
    request: Request, q: str = "", status: str | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.export"))
) -> Response:
    if not ctx.church_wide("people.export"):
        raise forbidden()
    rows, total = records.search(db, q, status, limit=10_000)
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Nome", "Situação", "E-mail", "Telefone", "Nascimento", "Bairro", "Cidade"])
    for person, st in rows:
        writer.writerow(
            [
                person.full_name,
                st.name,
                person.email or "",
                person.phone or "",
                person.birth_date.strftime("%d/%m/%Y") if person.birth_date else "",
                person.district or "",
                person.city or "",
            ]
        )
    audit.record(
        db,
        actor_account_id=ctx.account_id,
        action="people.export",
        entity="person",
        ip=client_ip(request),
        details={"count": total, "filtered": bool(q or status)},
    )
    db.commit()
    # BOM so Excel opens the accents correctly.
    return Response(
        "﻿" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="pessoas-{date.today().isoformat()}.csv"', "Cache-Control": "no-store"},
    )


@router.post("", status_code=201)
def create_person(
    body: StaffPersonFields, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))
) -> PersonDetail:
    _staff_write(ctx)
    data = body.model_dump(exclude_unset=True)
    person = records.create(db, data, allowed=records.STAFF_FIELDS, actor_account_id=ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="person.create", entity="person", entity_id=person.id, ip=client_ip(request))
    db.commit()
    return _detail(db, person)


@router.get("/cep/{cep}")
def cep_lookup(cep: str, ctx: AccessContext = Depends(require("self_profile.write", allow_legal_pending=True))) -> dict:
    address = br.lookup_cep(cep)
    if address is None:
        raise not_found("CEP não encontrado. Preencha o endereço manualmente.")
    return address


@router.get("/statuses")
def statuses(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.read"))) -> list[StatusOut]:
    return [StatusOut.model_validate(s, from_attributes=True) for s in records.list_statuses(db)]


@router.post("/statuses", status_code=201)
def create_status(body: StatusIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))) -> StatusOut:
    _staff_write(ctx)
    status = records.save_status(db, body.model_dump(exclude_unset=True))
    audit.record(db, actor_account_id=ctx.account_id, action="person_status.create", entity="person_status", entity_id=status.id, ip=client_ip(request))
    db.commit()
    return StatusOut.model_validate(status, from_attributes=True)


@router.patch("/statuses/{key}")
def update_status(
    key: str, body: StatusIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))
) -> StatusOut:
    _staff_write(ctx)
    status = next((s for s in records.list_statuses(db) if s.key == key), None)
    if status is None:
        raise not_found("Situação não encontrada.")
    records.save_status(db, body.model_dump(exclude_unset=True), status)
    audit.record(db, actor_account_id=ctx.account_id, action="person_status.update", entity="person_status", entity_id=status.id, ip=client_ip(request))
    db.commit()
    return StatusOut.model_validate(status, from_attributes=True)


@router.get("/fields")
def fields(
    all: bool = False, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write", allow_legal_pending=True))
) -> list[FieldOut]:
    """Active fields for any form; inactive ones too for whoever configures them."""
    include_inactive = all and ctx.church_wide("people.write")
    return [FieldOut.model_validate(f, from_attributes=True) for f in records.list_fields(db, active_only=not include_inactive)]


@router.post("/fields", status_code=201)
def create_field(body: FieldIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))) -> FieldOut:
    _staff_write(ctx)
    field = records.save_field(db, body.model_dump(exclude_unset=True))
    audit.record(db, actor_account_id=ctx.account_id, action="custom_field.create", entity="custom_field_definition", entity_id=field.id, ip=client_ip(request))
    db.commit()
    return FieldOut.model_validate(field, from_attributes=True)


@router.patch("/fields/{key}")
def update_field(key: str, body: FieldIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))) -> FieldOut:
    _staff_write(ctx)
    field = db.query(CustomFieldDefinition).filter_by(key=key).one_or_none()
    if field is None:
        raise not_found("Campo não encontrado.")
    data = body.model_dump(exclude_unset=True)
    data.pop("field_type", None)
    records.save_field(db, data, field)
    audit.record(db, actor_account_id=ctx.account_id, action="custom_field.update", entity="custom_field_definition", entity_id=field.id, ip=client_ip(request))
    db.commit()
    return FieldOut.model_validate(field, from_attributes=True)


@router.get("/reviews")
def list_reviews(
    status: Literal["pendente", "confirmado", "juntado", "descartado"] = "pendente",
    db: Session = Depends(get_db),
    ctx: AccessContext = Depends(require("people.write")),
) -> list[ReviewOut]:
    _staff_write(ctx)
    return [_review_out(db, row) for row in reviews.list_reviews(db, status)]


@router.get("/reviews/count")
def count_reviews(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))) -> dict:
    _staff_write(ctx)
    return {"pending": reviews.pending_count(db)}


@router.post("/reviews/{review_id}/confirm")
def confirm_review(
    review_id: int, body: ConfirmIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))
) -> dict:
    _staff_write(ctx)
    review = reviews.get_review(db, review_id)
    person = reviews.confirm(db, review, body.status_key, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="registration.confirm", entity="person", entity_id=person.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.post("/reviews/{review_id}/merge")
def merge_review(review_id: int, body: MergeIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))) -> dict:
    _staff_write(ctx)
    review = reviews.get_review(db, review_id)
    removed = review.matched_person_id if body.keep == "new" else review.person_id
    target = reviews.merge(db, review, body.keep, ctx.account_id)
    audit.record(
        db,
        actor_account_id=ctx.account_id,
        action="registration.merge",
        entity="person",
        entity_id=target.id,
        ip=client_ip(request),
        details={"merged_person_id": removed},
    )
    db.commit()
    return {"ok": True, "person_id": str(target.public_id)}


@router.post("/reviews/{review_id}/discard")
def discard_review(review_id: int, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))) -> dict:
    _staff_write(ctx)
    review = reviews.get_review(db, review_id)
    reviews.discard(db, review, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="registration.discard", entity="person", entity_id=review.person_id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.get("/campaign")
def campaign(ctx: AccessContext = Depends(require("people.write"))) -> dict:
    """Links and QR codes to project in the service and send to the groups."""
    _staff_write(ctx)
    base_url = get_settings().public_url.rstrip("/")
    links = {"signup": f"{base_url}/cadastro", "visitor": f"{base_url}/visitante?origem=qr"}
    return {key: {"url": url, "qr": segno.make(url, error="m").svg_data_uri(scale=10, dark="#1D1D1F", border=2)} for key, url in links.items()}


@router.get("/{person_id}")
def get_person(person_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.read"))) -> PersonDetail | PersonSummary:
    person = _readable(db, ctx, person_id)
    if _limited(ctx):
        return _summary(person, base.get_status(db, person), limited=True)
    return _detail(db, person)


@router.patch("/{person_id}")
def update_person(
    person_id: str, body: StaffPersonFields, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))
) -> PersonDetail:
    _staff_write(ctx)
    person = records.by_public_id(db, person_id)
    changed = records.apply_changes(db, person, body.model_dump(exclude_unset=True), allowed=records.STAFF_FIELDS, actor_account_id=ctx.account_id)
    if changed:
        audit.record(
            db,
            actor_account_id=ctx.account_id,
            action="person.update",
            entity="person",
            entity_id=person.id,
            ip=client_ip(request),
            details={"fields": changed},
        )
    db.commit()
    return _detail(db, person)


@router.get("/{person_id}/timeline")
def person_timeline(
    person_id: str, before_id: int | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.read"))
) -> list[TimelineOut]:
    if _limited(ctx):
        raise forbidden()
    person = _readable(db, ctx, person_id)
    entries = records.timeline(db, person.id, include_pastoral=ctx.unrestricted("pastoral_care.read"), before_id=before_id)
    out = [TimelineOut.model_validate(e, from_attributes=True) for e in entries]
    for item, entry in zip(out, entries, strict=True):
        item.title = records.timeline_title(entry)
    return out


@router.get("/{person_id}/families")
def person_families(person_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.read"))) -> list[FamilyOut]:
    if _limited(ctx):
        raise forbidden()
    person = _readable(db, ctx, person_id)
    return _families(db, person.id, None, staff=ctx.church_wide("people.write"))


@router.post("/{person_id}/families", status_code=201)
def staff_create_household(
    person_id: str, body: StaffHouseholdIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))
) -> list[FamilyOut]:
    """Start a new family with this person in it."""
    _staff_write(ctx)
    person = records.by_public_id(db, person_id)
    household = records.create_household(db, person, body.name, actor_account_id=ctx.account_id)
    if body.relation != "responsavel":
        records.set_relation(db, household, person, body.relation)
    db.commit()
    return _families(db, person.id, None, staff=True)


@router.post("/households/{household_id}/members", status_code=201)
def staff_add_member(
    household_id: str, body: StaffMemberIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))
) -> dict:
    _staff_write(ctx)
    household = records.household_by_public_id(db, household_id)
    person = records.by_public_id(db, body.person_id)
    if body.relation == "filho" or base.is_minor(person):
        manager = records.first_manager(db, household.id)
        if manager is None:
            raise bad_request("guardian_required", "Cadastre primeiro o responsável da família.")
        _require_guardian_consent(db, person, manager, body.guardian_consent, ctx.account_id, client_ip(request))
    records.add_member(db, household, person, body.relation, actor_account_id=ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="household.add_member", entity="household", entity_id=household.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.delete("/households/{household_id}/members/{person_id}")
def staff_remove_member(
    household_id: str, person_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("people.write"))
) -> dict:
    _staff_write(ctx)
    household = records.household_by_public_id(db, household_id)
    person = records.by_public_id(db, person_id)
    records.remove_member(db, household, person, actor_account_id=ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="household.remove_member", entity="household", entity_id=household.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


# --- self: own profile and family -----------------------------------------------------------


@me_router.get("/profile")
def my_profile(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> PersonDetail:
    person = base.get_person(db, ctx.person_id)
    assert person is not None
    return _detail(db, person)


@me_router.patch("/profile")
def update_my_profile(
    body: PersonFields, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))
) -> PersonDetail:
    person = base.get_person(db, ctx.person_id)
    assert person is not None
    data = body.model_dump(exclude_unset=True)
    # The e-mail of the account is the login; it changes through the secretariat, not here.
    if "email" in data and records.has_account(db, person.id):
        data.pop("email")
    changed = records.apply_changes(db, person, data, allowed=records.SELF_FIELDS, actor_account_id=ctx.account_id)
    if {"email", "phone"} & set(changed):
        reviews.recheck_duplicates(db, person)
    if changed:
        audit.record(
            db,
            actor_account_id=ctx.account_id,
            action="person.self_update",
            entity="person",
            entity_id=person.id,
            ip=client_ip(request),
            details={"fields": changed},
        )
    db.commit()
    return _detail(db, person)


@me_router.get("/family")
def my_family(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> list[FamilyOut]:
    return _families(db, ctx.person_id, ctx.person_id, staff=False)


@me_router.post("/family/members", status_code=201)
def add_my_family_member(
    body: NewMember, request: Request, household: str | None = None, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))
) -> list[FamilyOut]:
    me = base.get_person(db, ctx.person_id)
    assert me is not None
    if base.is_minor(me):
        raise forbidden("Quem cadastra a família é um adulto responsável.")
    if household:
        target = records.household_by_public_id(db, household)
        if not records.manages(db, me.id, target.id):
            raise forbidden("Só o responsável ou o cônjuge cadastram pessoas nessa família.")
    else:
        own = [f for f in records.families_of(db, me.id) if any(m.person.id == me.id and m.relation in records.MANAGING_RELATIONS for m in f.members)]
        target = own[0].household if own else records.create_household(db, me, actor_account_id=ctx.account_id)
    # Without a birth date, a child is treated as a minor until the date is filled in.
    child = (body.relation == "filho" and body.birth_date is None) or base.is_minor(Person(full_name=body.full_name, birth_date=body.birth_date))
    if not child:
        raise bad_request("adult_needs_own_account", "Cônjuge e outros adultos precisam ter a própria conta. Peça para entrarem no app com o próprio e-mail.")
    if child and not body.guardian_consent:
        raise bad_request("guardian_consent_required", "Para cadastrar uma criança, o responsável precisa autorizar o uso dos dados dela.")
    data = body.model_dump(exclude_unset=True, exclude={"relation", "guardian_consent"})
    relative = records.create(db, data, allowed=records.SELF_FIELDS, actor_account_id=ctx.account_id, title=f"Cadastrado por {me.display_name}")
    if body.relation == "filho" or base.is_minor(relative):
        _require_guardian_consent(db, relative, me, body.guardian_consent, ctx.account_id, client_ip(request))
    records.add_member(db, target, relative, body.relation, actor_account_id=ctx.account_id)
    reviews.enqueue(db, relative, "cadastro", "familia", {"registered_by": me.display_name})
    audit.record(db, actor_account_id=ctx.account_id, action="household.add_member", entity="household", entity_id=target.id, ip=client_ip(request))
    db.commit()
    return _families(db, me.id, me.id, staff=False)


@me_router.get("/family/members/{person_id}")
def my_family_member(person_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> PersonDetail:
    relative = records.by_public_id(db, person_id)
    if not records.manages_person(db, ctx.person_id, relative.id):
        raise not_found("Pessoa não encontrada.")
    return _detail(db, relative)


@me_router.patch("/family/members/{person_id}")
def update_my_family_member(
    person_id: str, body: PersonFields, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))
) -> PersonDetail:
    relative = records.by_public_id(db, person_id)
    if not records.manages_person(db, ctx.person_id, relative.id):
        raise not_found("Pessoa não encontrada.")
    changed = records.apply_changes(db, relative, body.model_dump(exclude_unset=True), allowed=records.SELF_FIELDS, actor_account_id=ctx.account_id)
    if changed:
        audit.record(
            db,
            actor_account_id=ctx.account_id,
            action="person.family_update",
            entity="person",
            entity_id=relative.id,
            ip=client_ip(request),
            details={"fields": changed},
        )
    db.commit()
    return _detail(db, relative)


@me_router.delete("/family/{household_id}/members/{person_id}")
def remove_my_family_member(
    household_id: str, person_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))
) -> list[FamilyOut]:
    household = records.household_by_public_id(db, household_id)
    relative = records.by_public_id(db, person_id)
    if relative.id != ctx.person_id and not records.manages(db, ctx.person_id, household.id):
        raise forbidden("Só o responsável ou o cônjuge tiram pessoas da família.")
    records.remove_member(db, household, relative, actor_account_id=ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="household.remove_member", entity="household", entity_id=household.id, ip=client_ip(request))
    db.commit()
    return _families(db, ctx.person_id, ctx.person_id, staff=False)


# --- public: "Sou visitante" ----------------------------------------------------------------

VISITOR_LIMIT_PER_HOUR = 5


@public_router.post("/visitors", status_code=202)
def visitor_card(body: VisitorIn, request: Request, db: Session = Depends(get_db)) -> dict:
    """A visitor leaves name and phone so the church can welcome them (F1-12). No login."""
    ip = client_ip(request)
    if ip and not ratelimit.allow(f"visitor-ip:{ip}", VISITOR_LIMIT_PER_HOUR, 3600):
        raise AppError(429, "too_many", "Recebemos vários cadastros deste aparelho. Tente de novo mais tarde ou fale com a recepção.")
    if body.website:
        # Filled by bots only; answer as if it worked.
        return {"ok": True}
    if not body.contact_consent:
        raise bad_request("consent_required", "Para a igreja procurar você, marque a autorização de contato.")
    origin = "QR no culto" if body.source == "qr" else "site"
    person = reviews.create_visitor(
        db,
        full_name=body.full_name,
        phone=body.phone,
        email=body.email,
        source=f"visitante_{body.source}",
        title=f"Deixou o contato como visitante ({origin})",
        details={"how_found": body.how_found, "message": (body.message or "").strip() or None},
        ip=ip,
    )
    audit.record(db, actor_account_id=None, action="visitor.create", entity="person", entity_id=person.id, ip=ip)
    db.commit()
    return {"ok": True}
