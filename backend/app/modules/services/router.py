"""Services, check-in, reception, headcount and membership card (F1-15 to F1-19).

Reach comes from the permission matrix, row "Presença e check-in":
- members check themselves in (E·p);
- the reception volunteer reads QR codes and counts the audience (E, note 7);
- the secretariat and pastors also set up the services and fix presences.
"""

from datetime import datetime, time, timedelta

import segno
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import bad_request, forbidden, not_found
from app.core.time import utcnow
from app.modules.access.deps import client_ip, require
from app.modules.access.service import AccessContext
from app.modules.audit import service as audit
from app.modules.church import service as church
from app.modules.church.models import Site
from app.modules.people import records
from app.modules.people import service as people
from app.modules.privacy import service as privacy
from app.modules.services import service as services
from app.modules.services.models import Attendance, Service, ServiceTemplate

router = APIRouter(prefix="/services", tags=["cultos e presença"])
cards_router = APIRouter(prefix="/cards", tags=["carteirinha"])
me_router = APIRouter(prefix="/me", tags=["perfil"])


class TemplateIn(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    weekday: int | None = Field(default=None, ge=0, le=6)
    start_time: time | None = None
    duration_min: int | None = None
    takes_attendance: bool | None = None
    checkin_opens_min: int | None = None
    is_active: bool | None = None


class TemplateOut(BaseModel):
    id: str
    name: str
    weekday: int
    weekday_label: str
    start_time: time
    duration_min: int
    takes_attendance: bool
    checkin_opens_min: int
    is_active: bool


class ServiceOut(BaseModel):
    id: str
    name: str
    starts_at: datetime
    ends_at: datetime
    status: str
    takes_attendance: bool
    checkin_opens_at: datetime
    youtube_url: str | None
    notes: str | None
    checked_in: bool | None = None
    attendance_count: int | None = None
    headcount: dict | None = None


class ServiceUpdate(BaseModel):
    status: str | None = None
    starts_at: datetime | None = None
    youtube_url: str | None = Field(default=None, max_length=200)
    name: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=500)


class LocationIn(BaseModel):
    latitude: float
    longitude: float
    radius_m: int | None = None


class CheckinIn(BaseModel):
    """Position of the phone, used only to compare with the temple and never stored or logged."""

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy: float | None = Field(default=None, ge=0)
    confirm: bool = False


class ScanIn(BaseModel):
    code: str = Field(max_length=300)


class ManualIn(BaseModel):
    person_id: str


class HeadcountIn(BaseModel):
    adults: int = Field(ge=0)
    children: int = Field(ge=0)


# --- helpers --------------------------------------------------------------------------------


def _template_out(t: ServiceTemplate) -> TemplateOut:
    return TemplateOut(
        id=str(t.public_id),
        name=t.name,
        weekday=t.weekday,
        weekday_label=services.weekday_label(t.weekday),
        start_time=t.start_time,
        duration_min=t.duration_min,
        takes_attendance=t.takes_attendance,
        checkin_opens_min=t.checkin_opens_min,
        is_active=t.is_active,
    )


def _service_out(db: Session, s: Service, *, person_id: int | None = None, staff: bool = False) -> ServiceOut:
    opens, _ = services.window(s)
    out = ServiceOut(
        id=str(s.public_id),
        name=s.name,
        starts_at=s.starts_at,
        ends_at=s.ends_at,
        status=s.status,
        takes_attendance=s.takes_attendance,
        checkin_opens_at=opens,
        youtube_url=s.youtube_url,
        notes=s.notes,
    )
    if person_id is not None and s.takes_attendance:
        out.checked_in = services.current_attendance(db, person_id, s) is not None
    if staff and s.takes_attendance:
        out.attendance_count = services.attendance_count(db, s)
        hc = services.get_headcount(db, s)
        out.headcount = {"adults": hc.adults, "children": hc.children} if hc else None
    return out


def _manager(ctx: AccessContext) -> None:
    """Sets up services and fixes presences: secretariat and pastors (not the reception volunteer, note 7)."""
    # The member's own check-in grant has no note either, so only a church-wide grant without notes counts.
    full = any(
        g.permission == "attendance.write" and not g.notes and (g.reach == "church" or (g.reach == "assignment" and g.scope_type == "church"))
        for g in ctx.grants
    )
    if not full:
        raise forbidden()


def _reception(ctx: AccessContext) -> None:
    if not ctx.church_wide("attendance.write"):
        raise forbidden()


# --- agenda and self check-in ---------------------------------------------------------------


@router.get("")
def list_services(days: int = 14, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("self_profile.write"))) -> list[ServiceOut]:
    """The coming services, for the app agenda. The reception and the secretariat see the counts."""
    now = utcnow()
    staff = ctx.church_wide("attendance.write")
    items = services.upcoming(db, now - timedelta(hours=3), now + timedelta(days=max(1, min(days, 60))))
    return [_service_out(db, s, person_id=ctx.person_id, staff=staff) for s in items]


@router.get("/checkin")
def checkin_status(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> dict:
    """What the home screen needs to show the one-tap check-in (F1-17)."""
    if not ctx.can("attendance.write", owner_person_id=ctx.person_id):
        raise forbidden()
    site = church.primary_site(db)
    consent = "localizacao" in privacy.active_consents(db, ctx.person_id)
    return {
        "services": [_service_out(db, s, person_id=ctx.person_id) for s in services.open_services(db)],
        "location_consent": consent,
        "temple_ready": bool(site and site.latitude is not None),
    }


@router.post("/{service_id}/checkin")
def checkin(service_id: str, body: CheckinIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> dict:
    """With ``confirm`` false, only says whether the phone is inside the temple (to show the button)."""
    if not ctx.can("attendance.write", owner_person_id=ctx.person_id):
        raise forbidden()
    if "localizacao" not in privacy.active_consents(db, ctx.person_id):
        raise forbidden("Ative o check-in por localização em Eu → Privacidade e dados.")
    service = services.get_service(db, service_id)
    if not services.is_open(service):
        raise bad_request("checkin_closed", "O check-in deste culto não está aberto agora.")
    site = db.get(Site, service.site_id)
    assert site is not None
    inside = services.inside_temple(site, body.latitude, body.longitude, body.accuracy)
    if not body.confirm:
        return {"inside": inside}
    if not inside:
        raise bad_request("outside_temple", "Você precisa estar no templo para fazer o check-in.")
    person = people.get_person(db, ctx.person_id)
    assert person is not None
    result = services.record(db, person, service, "toque", ctx.account_id)
    db.commit()
    return {"inside": True, "status": "registrado" if result.created else "ja_registrado"}


# --- set-up ---------------------------------------------------------------------------------


@router.get("/templates")
def templates(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> list[TemplateOut]:
    _manager(ctx)
    return [_template_out(t) for t in services.list_templates(db)]


@router.post("/templates", status_code=201)
def create_template(
    body: TemplateIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))
) -> TemplateOut:
    _manager(ctx)
    template = services.save_template(db, body.model_dump(exclude_unset=True))
    services.generate(db)
    audit.record(db, actor_account_id=ctx.account_id, action="service_template.create", entity="service_template", entity_id=template.id, ip=client_ip(request))
    db.commit()
    return _template_out(template)


@router.patch("/templates/{template_id}")
def update_template(
    template_id: str, body: TemplateIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))
) -> TemplateOut:
    """Changes apply to the occurrences generated from now on; existing ones are edited one by one."""
    _manager(ctx)
    template = next((t for t in services.list_templates(db) if str(t.public_id) == template_id), None)
    if template is None:
        raise not_found("Culto fixo não encontrado.")
    services.save_template(db, body.model_dump(exclude_unset=True), template)
    services.generate(db)
    audit.record(db, actor_account_id=ctx.account_id, action="service_template.update", entity="service_template", entity_id=template.id, ip=client_ip(request))
    db.commit()
    return _template_out(template)


@router.get("/location")
def temple_location(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> dict:
    _manager(ctx)
    site = church.primary_site(db)
    assert site is not None
    return {
        "latitude": float(site.latitude) if site.latitude is not None else None,
        "longitude": float(site.longitude) if site.longitude is not None else None,
        "radius_m": site.checkin_radius_m,
    }


@router.put("/location")
def set_temple_location(body: LocationIn, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> dict:
    """The temple's own position (not a person's), pinned by the secretariat at the temple."""
    _manager(ctx)
    site = services.set_temple_location(db, body.latitude, body.longitude, body.radius_m)
    audit.record(db, actor_account_id=ctx.account_id, action="site.location", entity="site", entity_id=site.id, ip=client_ip(request))
    db.commit()
    return {"latitude": float(site.latitude), "longitude": float(site.longitude), "radius_m": site.checkin_radius_m}


@router.patch("/{service_id}")
def update_service(
    service_id: str, body: ServiceUpdate, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))
) -> ServiceOut:
    _manager(ctx)
    service = services.get_service(db, service_id)
    services.update_service(db, service, body.model_dump(exclude_unset=True))
    audit.record(db, actor_account_id=ctx.account_id, action="service.update", entity="service", entity_id=service.id, ip=client_ip(request))
    db.commit()
    return _service_out(db, service, staff=True)


# --- reception ------------------------------------------------------------------------------


@router.post("/{service_id}/scan")
def scan(service_id: str, body: ScanIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> dict:
    """Reads a membership card: green (registered), amber (already registered) or red (F1-16)."""
    _reception(ctx)
    service = services.get_service(db, service_id)
    if not service.takes_attendance or not services.is_open(service):
        return {"result": "red", "message": "O check-in deste culto não está aberto."}
    person = services.person_by_card(db, body.code)
    if person is None:
        return {"result": "red", "message": "Carteirinha inválida ou substituída. Procure pelo nome."}
    if not people.can_sign_in(db, person):
        return {"result": "red", "message": "Cadastro inativo. Encaminhe para a secretaria."}
    result = services.record(db, person, service, "qr", ctx.account_id)
    db.commit()
    return {
        "result": "green" if result.created else "amber",
        "name": person.display_name,
        "message": "Presença registrada" if result.created else "Já estava registrado",
    }


@router.get("/{service_id}/search")
def search(service_id: str, q: str = "", db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> list[dict]:
    _reception(ctx)
    service = services.get_service(db, service_id)
    if len(q.strip()) < 2:
        return []
    return [{"id": str(p.public_id), "name": p.display_name, "present": present} for p, present in services.search_for_checkin(db, service, q)]


@router.post("/{service_id}/attendance")
def manual(service_id: str, body: ManualIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> dict:
    _reception(ctx)
    service = services.get_service(db, service_id)
    person = records.by_public_id(db, body.person_id)
    result = services.record(db, person, service, "manual", ctx.account_id)
    db.commit()
    return {"result": "green" if result.created else "amber", "name": person.display_name}


@router.get("/{service_id}/attendance")
def attendance(service_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.read"))) -> dict:
    if not ctx.church_wide("attendance.read"):
        raise forbidden()
    service = services.get_service(db, service_id)
    rows = services.attendance_list(db, service)
    hc = services.get_headcount(db, service)
    return {
        "service": _service_out(db, service, staff=True),
        "headcount": {"adults": hc.adults, "children": hc.children} if hc else None,
        "items": [{"id": a.id, "person_id": str(p.public_id), "name": p.display_name, "source": a.source, "recorded_at": a.recorded_at} for a, p in rows],
    }


@router.delete("/{service_id}/attendance/{attendance_id}")
def void_attendance(
    service_id: str, attendance_id: int, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))
) -> dict:
    _manager(ctx)
    service = services.get_service(db, service_id)
    item = db.get(Attendance, attendance_id)
    if item is None or item.context_type != "service" or item.context_id != service.id:
        raise not_found("Presença não encontrada.")
    services.void(db, item, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="attendance.void", entity="attendance", entity_id=item.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


@router.get("/{service_id}/headcount")
def headcount(service_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> dict:
    _reception(ctx)
    service = services.get_service(db, service_id)
    hc = services.get_headcount(db, service)
    return {"adults": hc.adults if hc else 0, "children": hc.children if hc else 0, "checked_in": services.attendance_count(db, service)}


@router.put("/{service_id}/headcount")
def save_headcount(service_id: str, body: HeadcountIn, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> dict:
    """Audience counted at the door (F1-18). The counter saves as it goes, so the last value wins."""
    _reception(ctx)
    service = services.get_service(db, service_id)
    hc = services.save_headcount(db, service, body.adults, body.children, ctx.account_id)
    db.commit()
    return {"adults": hc.adults, "children": hc.children, "checked_in": services.attendance_count(db, service)}


@router.post("/generate")
def generate(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("attendance.write"))) -> dict:
    _manager(ctx)
    created = services.generate(db)
    db.commit()
    return {"created": created}


# --- membership card ------------------------------------------------------------------------


def _card_qr(token: str) -> str:
    return segno.make(token, error="m").svg_data_uri(scale=8, dark="#1D1D1F", border=2)


@me_router.get("/card")
def my_card(db: Session = Depends(get_db), ctx: AccessContext = Depends(require("secretariat.read"))) -> dict:
    """The person's own card (note 13): a QR with an opaque token, no personal data in it."""
    if not ctx.can("secretariat.read", owner_person_id=ctx.person_id):
        raise forbidden()
    person = people.get_person(db, ctx.person_id)
    assert person is not None
    token = services.card_token(db, person, ctx.account_id)
    db.commit()
    status = people.get_status(db, person)
    info = church.get_church(db)
    return {
        "name": person.display_name,
        "status": status.name,
        "membership_date": person.membership_date,
        "church": info.name if info else None,
        "qr": _card_qr(token),
        "issued_at": services.card_issued_at(db, person.id),
    }


@cards_router.get("/{person_id}")
def card_status(person_id: str, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("secretariat.write"))) -> dict:
    if not ctx.church_wide("secretariat.write"):
        raise forbidden()
    person = records.by_public_id(db, person_id)
    return {"issued_at": services.card_issued_at(db, person.id)}


@cards_router.post("/{person_id}/reissue")
def reissue(person_id: str, request: Request, db: Session = Depends(get_db), ctx: AccessContext = Depends(require("secretariat.write"))) -> dict:
    """Revoke the current card and issue a new one (lost phone, shared screenshot)."""
    if not ctx.church_wide("secretariat.write"):
        raise forbidden()
    person = records.by_public_id(db, person_id)
    services.reissue_card(db, person, ctx.account_id)
    audit.record(db, actor_account_id=ctx.account_id, action="member_card.reissue", entity="person", entity_id=person.id, ip=client_ip(request))
    db.commit()
    return {"issued_at": services.card_issued_at(db, person.id)}
