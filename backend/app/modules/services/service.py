"""Services, attendance, headcount and the membership card (milestone M2: F1-15 to F1-19)."""

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import crypto
from app.core.errors import bad_request, conflict, not_found
from app.core.security import hash_token, new_opaque_token
from app.core.time import local_tz, utcnow
from app.modules.church import service as church
from app.modules.church.models import Site
from app.modules.people import records
from app.modules.people import service as people
from app.modules.people.models import Person
from app.modules.services.models import Attendance, Headcount, MemberCard, Service, ServiceTemplate

WEEKS_AHEAD = 8
SUNDAY = 6
# Answer of Phase 0 (docs/fase-0/10-dados-iniciais.md): name, start, minutes, takes attendance.
SUNDAY_SEED = [
    ("Estudo Bíblico", time(8, 0), 60, True),
    ("Café", time(9, 0), 60, False),
    ("Culto", time(10, 0), 120, True),
]
CARD_PREFIX = "MER1."
# GPS on phones is often off by tens of meters indoors; at most this much of the reported
# accuracy is added to the radius, so a vague position cannot widen the area too much.
MAX_ACCURACY_BONUS_M = 50
WEEKDAYS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


# --- templates and occurrences --------------------------------------------------------------


def ensure_templates(db: Session) -> None:
    """The Sunday schedule the church starts with. Only creates what is missing."""
    site = church.primary_site(db)
    if site is None or db.scalar(select(ServiceTemplate.id).limit(1)) is not None:
        return
    for name, start, minutes, attendance in SUNDAY_SEED:
        db.add(ServiceTemplate(site_id=site.id, name=name, weekday=SUNDAY, start_time=start, duration_min=minutes, takes_attendance=attendance))
    db.flush()


def list_templates(db: Session) -> list[ServiceTemplate]:
    return list(db.scalars(select(ServiceTemplate).order_by(ServiceTemplate.weekday, ServiceTemplate.start_time)))


def save_template(db: Session, data: dict, template: ServiceTemplate | None = None) -> ServiceTemplate:
    if template is None:
        site = church.primary_site(db)
        assert site is not None
        for key in ("name", "weekday", "start_time"):
            if data.get(key) is None:
                raise bad_request("missing_field", "Informe nome, dia e horário do culto.")
        template = ServiceTemplate(
            site_id=site.id, name="", weekday=0, start_time=time(0, 0), duration_min=90, takes_attendance=True, checkin_opens_min=30, is_active=True
        )
        db.add(template)
    for key in ("name", "weekday", "start_time", "duration_min", "takes_attendance", "checkin_opens_min", "is_active"):
        if data.get(key) is not None:
            setattr(template, key, data[key])
    if not (template.name or "").strip():
        raise bad_request("missing_field", "Informe o nome do culto.")
    if not 0 <= template.weekday <= 6 or not 15 <= template.duration_min <= 600 or not 0 <= template.checkin_opens_min <= 180:
        raise bad_request("invalid_template", "Confira o dia, a duração e a abertura do check-in.")
    db.flush()
    return template


def _occurrence_start(template: ServiceTemplate, day: date) -> datetime:
    return datetime.combine(day, template.start_time, tzinfo=local_tz())


def generate(db: Session, today: date | None = None, weeks: int = WEEKS_AHEAD) -> int:
    """Create the occurrences of the next weeks for every active template. Safe to run again."""
    today = today or utcnow().astimezone(local_tz()).date()
    created = 0
    for template in db.scalars(select(ServiceTemplate).where(ServiceTemplate.is_active.is_(True))):
        day = today + timedelta(days=(template.weekday - today.weekday()) % 7)
        while day < today + timedelta(weeks=weeks):
            exists = db.scalar(select(Service.id).where(Service.template_id == template.id, Service.generated_for == day))
            if exists is None:
                starts = _occurrence_start(template, day)
                db.add(
                    Service(
                        template_id=template.id,
                        generated_for=day,
                        site_id=template.site_id,
                        name=template.name,
                        starts_at=starts,
                        ends_at=starts + timedelta(minutes=template.duration_min),
                        takes_attendance=template.takes_attendance,
                        checkin_opens_min=template.checkin_opens_min,
                    )
                )
                created += 1
            day += timedelta(weeks=1)
    db.flush()
    return created


def upcoming(db: Session, start: datetime, end: datetime, include_cancelled: bool = True) -> list[Service]:
    stmt = select(Service).where(Service.ends_at >= start, Service.starts_at < end)
    if not include_cancelled:
        stmt = stmt.where(Service.status == "agendado")
    return list(db.scalars(stmt.order_by(Service.starts_at, Service.id)))


def get_service(db: Session, public_id: str) -> Service:
    service = db.scalar(select(Service).where(Service.public_id == records._uuid(public_id))) if records._uuid(public_id) else None
    if service is None:
        raise not_found("Culto não encontrado.")
    return service


def update_service(db: Session, service: Service, data: dict) -> Service:
    """Cancel, move or annotate one occurrence without touching the fixed schedule."""
    if "status" in data and data["status"] is not None:
        if data["status"] not in {"agendado", "cancelado"}:
            raise bad_request("invalid_status", "Situação inválida.")
        service.status = data["status"]
    if data.get("starts_at") is not None:
        length = service.ends_at - service.starts_at
        service.starts_at = data["starts_at"]
        service.ends_at = data["starts_at"] + length
    if "youtube_url" in data:
        url = (data["youtube_url"] or "").strip() or None
        if url and not url.startswith(("https://www.youtube.com/", "https://youtube.com/", "https://youtu.be/", "https://m.youtube.com/")):
            raise bad_request("invalid_youtube", "Use um link do YouTube.")
        service.youtube_url = url
    if data.get("name"):
        service.name = data["name"].strip()[:80]
    if "notes" in data:
        service.notes = (data["notes"] or "").strip() or None
    db.flush()
    return service


# --- check-in window and location -----------------------------------------------------------


def window(service: Service) -> tuple[datetime, datetime]:
    return service.starts_at - timedelta(minutes=service.checkin_opens_min), service.ends_at


def is_open(service: Service, now: datetime | None = None) -> bool:
    now = now or utcnow()
    opens, closes = window(service)
    return service.status == "agendado" and service.takes_attendance and opens <= now <= closes


def open_services(db: Session, now: datetime | None = None) -> list[Service]:
    now = now or utcnow()
    candidates = upcoming(db, now - timedelta(hours=12), now + timedelta(hours=12), include_cancelled=False)
    return [s for s in candidates if is_open(s, now)]


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (haversine)."""
    radius = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def inside_temple(site: Site, latitude: float, longitude: float, accuracy: float | None) -> bool:
    """Whether a position is within the check-in radius. The position is used here and discarded."""
    if site.latitude is None or site.longitude is None:
        raise conflict("temple_location_missing", "A localização do templo ainda não foi marcada no painel.")
    bonus = min(max(accuracy or 0, 0), MAX_ACCURACY_BONUS_M)
    return distance_m(float(site.latitude), float(site.longitude), latitude, longitude) <= site.checkin_radius_m + bonus


def set_temple_location(db: Session, latitude: float, longitude: float, radius_m: int | None) -> Site:
    site = church.primary_site(db)
    assert site is not None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise bad_request("invalid_location", "Coordenadas inválidas.")
    site.latitude = round(latitude, 6)  # type: ignore[assignment]
    site.longitude = round(longitude, 6)  # type: ignore[assignment]
    if radius_m is not None:
        if not 20 <= radius_m <= 500:
            raise bad_request("invalid_radius", "Use um raio entre 20 e 500 metros.")
        site.checkin_radius_m = radius_m
    db.flush()
    return site


# --- attendance -----------------------------------------------------------------------------


@dataclass
class Recorded:
    attendance: Attendance
    created: bool


def current_attendance(db: Session, person_id: int, service: Service) -> Attendance | None:
    return db.scalar(
        select(Attendance).where(
            Attendance.person_id == person_id, Attendance.context_type == "service", Attendance.context_id == service.id, Attendance.voided_at.is_(None)
        )
    )


def record(db: Session, person: Person, service: Service, source: str, actor_account_id: int | None) -> Recorded:
    """Register a presence once. A second registration from any source returns the first one."""
    if not service.takes_attendance:
        raise bad_request("no_attendance", "Este horário não tem registro de presença.")
    if service.status != "agendado":
        raise conflict("service_cancelled", "Este culto foi cancelado.")
    existing = current_attendance(db, person.id, service)
    if existing is not None:
        return Recorded(existing, False)
    attendance = Attendance(person_id=person.id, context_type="service", context_id=service.id, source=source, recorded_by_account_id=actor_account_id)
    try:
        with db.begin_nested():
            db.add(attendance)
    except IntegrityError:  # two readers at the same instant
        existing = current_attendance(db, person.id, service)
        assert existing is not None
        return Recorded(existing, False)
    local = service.starts_at.astimezone(local_tz())
    records.add_timeline(
        db, person.id, "presenca", f"Presença: {service.name} de {local:%d/%m/%Y}", ref_type="service", ref_id=service.id, actor_account_id=actor_account_id
    )
    return Recorded(attendance, True)


def void(db: Session, attendance: Attendance, actor_account_id: int | None) -> None:
    if attendance.voided_at is not None:
        raise conflict("already_voided", "Essa presença já foi retirada.")
    attendance.voided_at = utcnow()
    attendance.voided_by_account_id = actor_account_id
    db.flush()


def attendance_list(db: Session, service: Service) -> list[tuple[Attendance, Person]]:
    rows = db.execute(
        select(Attendance, Person)
        .join(Person, Person.id == Attendance.person_id)
        .where(Attendance.context_type == "service", Attendance.context_id == service.id, Attendance.voided_at.is_(None))
        .order_by(Attendance.recorded_at)
    ).all()
    return [(a, p) for a, p in rows]


def attendance_count(db: Session, service: Service) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Attendance)
            .where(Attendance.context_type == "service", Attendance.context_id == service.id, Attendance.voided_at.is_(None))
        )
        or 0
    )


def search_for_checkin(db: Session, service: Service, q: str, limit: int = 10) -> list[tuple[Person, bool]]:
    """Plan B of the reception: find by name. Shows only the name and whether the presence is in."""
    rows, _ = records.search(db, q, limit=limit)
    present = {
        a.person_id
        for a in db.scalars(
            select(Attendance).where(
                Attendance.context_type == "service",
                Attendance.context_id == service.id,
                Attendance.voided_at.is_(None),
                Attendance.person_id.in_([p.id for p, _ in rows]),
            )
        )
    }
    return [(p, p.id in present) for p, _ in rows]


# --- headcount ------------------------------------------------------------------------------


def get_headcount(db: Session, service: Service) -> Headcount | None:
    return db.scalar(select(Headcount).where(Headcount.service_id == service.id))


def save_headcount(db: Session, service: Service, adults: int, children: int, actor_account_id: int | None) -> Headcount:
    if adults < 0 or children < 0 or adults > 20_000 or children > 20_000:
        raise bad_request("invalid_count", "Confira os números da contagem.")
    headcount = get_headcount(db, service)
    if headcount is None:
        headcount = Headcount(service_id=service.id)
        db.add(headcount)
    headcount.adults = adults
    headcount.children = children
    headcount.recorded_by_account_id = actor_account_id
    db.flush()
    return headcount


# --- membership card ------------------------------------------------------------------------


def _active_card(db: Session, person_id: int) -> MemberCard | None:
    return db.scalar(select(MemberCard).where(MemberCard.person_id == person_id, MemberCard.revoked_at.is_(None)))


def card_token(db: Session, person: Person, actor_account_id: int | None) -> str:
    """The QR content of the person's card, issued on first use."""
    card = _active_card(db, person.id)
    if card is not None:
        return crypto.decrypt(card.token_enc, context="member_card")
    token = CARD_PREFIX + new_opaque_token(24)
    db.add(
        MemberCard(
            person_id=person.id, token_hash=hash_token(token), token_enc=crypto.encrypt(token, context="member_card"), issued_by_account_id=actor_account_id
        )
    )
    db.flush()
    return token


def reissue_card(db: Session, person: Person, actor_account_id: int | None) -> str:
    """Revoke the current card (lost phone, screenshot shared) and issue a new one."""
    card = _active_card(db, person.id)
    if card is not None:
        card.revoked_at = utcnow()
        card.revoked_by_account_id = actor_account_id
        db.flush()
    return card_token(db, person, actor_account_id)


def card_issued_at(db: Session, person_id: int) -> datetime | None:
    card = _active_card(db, person_id)
    return card.created_at if card else None


def person_by_card(db: Session, token: str) -> Person | None:
    """The person of a valid card. Revoked, unknown or malformed codes return None."""
    token = (token or "").strip()
    if not token.startswith(CARD_PREFIX) or len(token) > 200:
        return None
    card = db.scalar(select(MemberCard).where(MemberCard.token_hash == hash_token(token), MemberCard.revoked_at.is_(None)))
    if card is None:
        return None
    person = people.get_person(db, card.person_id)
    if person is None or person.anonymized_at is not None:
        return None
    return person


def weekday_label(weekday: int) -> str:
    return WEEKDAYS[weekday]


# --- presence in other contexts (MER HOME meetings) ------------------------------------------


def present_in(db: Session, context_type: str, context_id: int) -> set[int]:
    """People with a valid presence in a context, such as a MER HOME meeting."""
    return set(
        db.scalars(
            select(Attendance.person_id).where(Attendance.context_type == context_type, Attendance.context_id == context_id, Attendance.voided_at.is_(None))
        )
    )


def set_presence(db: Session, context_type: str, context_id: int, person_ids: set[int], source: str, actor_account_id: int | None) -> tuple[set[int], set[int]]:
    """Make the valid presences of a context equal ``person_ids``. Returns (added, removed)."""
    current = present_in(db, context_type, context_id)
    added, removed = person_ids - current, current - person_ids
    for person_id in added:
        db.add(Attendance(person_id=person_id, context_type=context_type, context_id=context_id, source=source, recorded_by_account_id=actor_account_id))
    if removed:
        for attendance in db.scalars(
            select(Attendance).where(
                Attendance.context_type == context_type, Attendance.context_id == context_id, Attendance.person_id.in_(removed), Attendance.voided_at.is_(None)
            )
        ):
            attendance.voided_at = utcnow()
            attendance.voided_by_account_id = actor_account_id
    db.flush()
    return added, removed


def last_presence(db: Session, person_ids: set[int]) -> dict[int, datetime]:
    """Most recent valid presence of each person, in any context (services and MER HOME)."""
    if not person_ids:
        return {}
    rows = db.execute(
        select(Attendance.person_id, func.max(Attendance.recorded_at))
        .where(Attendance.person_id.in_(person_ids), Attendance.voided_at.is_(None))
        .group_by(Attendance.person_id)
    ).all()
    return dict(rows)


def people_with_presence(db: Session, person_ids: set[int], context_type: str, service_name: str | None = None) -> set[int]:
    """Who among ``person_ids`` has a valid presence in a kind of context (optionally a service by name)."""
    if not person_ids:
        return set()
    stmt = select(Attendance.person_id).where(Attendance.person_id.in_(person_ids), Attendance.context_type == context_type, Attendance.voided_at.is_(None))
    if service_name is not None:
        stmt = stmt.join(Service, Service.id == Attendance.context_id).where(func.lower(Service.name) == service_name.lower())
    return set(db.scalars(stmt.distinct()))


def service_by_id(db: Session, service_id: int) -> Service | None:
    return db.get(Service, service_id)


def overlapping_service_ids(db: Session, starts_at: datetime, ends_at: datetime) -> set[int]:
    """Services that share some time with [starts_at, ends_at) (used for schedule conflicts)."""
    return set(db.scalars(select(Service.id).where(Service.starts_at < ends_at, Service.ends_at > starts_at, Service.status == "agendado")))


def services_by_ids(db: Session, service_ids: set[int]) -> dict[int, Service]:
    if not service_ids:
        return {}
    return {s.id: s for s in db.scalars(select(Service).where(Service.id.in_(service_ids)))}


def service_ids_starting_between(db: Session, start: datetime, end: datetime) -> set[int]:
    """Scheduled services that start in (start, end] (used for reminders)."""
    return set(db.scalars(select(Service.id).where(Service.starts_at > start, Service.starts_at <= end, Service.status == "agendado")))


def service_ids_not_ended(db: Session, now: datetime) -> set[int]:
    return set(db.scalars(select(Service.id).where(Service.ends_at > now)))


# --- numbers for the health dashboard (F1-40) -----------------------------------------------


def attendance_in(db: Session, start: datetime, end: datetime, person_ids: set[int] | None) -> tuple[int, list[tuple[int, int]]]:
    """(services that took attendance, (service, person) presences) in the window, for ``person_ids`` (None = everyone)."""
    service_ids = list(
        db.scalars(
            select(Service.id).where(Service.takes_attendance.is_(True), Service.status != "cancelado", Service.starts_at >= start, Service.starts_at < end)
        )
    )
    if not service_ids:
        return 0, []
    query = select(Attendance.context_id, Attendance.person_id).where(
        Attendance.context_type == "service", Attendance.context_id.in_(service_ids), Attendance.voided_at.is_(None)
    )
    if person_ids is not None:
        query = query.where(Attendance.person_id.in_(person_ids))
    return len(service_ids), [(s, p) for s, p in db.execute(query)]


def service_visits(db: Session, person_ids: set[int] | None) -> list[tuple[int, datetime]]:
    """Every valid service presence as (person, when the service started)."""
    query = (
        select(Attendance.person_id, Service.starts_at)
        .join(Service, Service.id == Attendance.context_id)
        .where(Attendance.context_type == "service", Attendance.voided_at.is_(None))
    )
    if person_ids is not None:
        query = query.where(Attendance.person_id.in_(person_ids))
    return [(p, t) for p, t in db.execute(query)]


# --- data retention (LGPD, 12 months) ---------------------------------------------------------


def attendees_since(db: Session, cutoff: datetime) -> set[int]:
    """People with a valid presence recorded since ``cutoff``."""
    return set(db.scalars(select(Attendance.person_id).where(Attendance.recorded_at >= cutoff, Attendance.voided_at.is_(None))))
