"""Health dashboard numbers (F1-40): members, attendance, visitor retention, journey conversion and cells.

Nothing is stored here: every figure is computed from what other modules keep (ADR 0001: through their
service functions). Each number comes with the same figure for the previous period of the same length,
so the dashboard can show the trend over 4 and 12 weeks. The people behind a number are listed with
``people_for`` and follow the reach of the caller (a cell leader only sees their own participants).
"""

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.modules.access.service import AccessContext
from app.modules.care import service as care
from app.modules.cells import service as cells
from app.modules.ministries import service as ministries
from app.modules.people.models import Person, PersonStatus
from app.modules.services import service as presence

PERMISSION = "health_dashboard.read"
PERIODS = (4, 12)
RETENTION_DAYS = 90


@dataclass
class Reach:
    """Who the caller may count. ``people`` None means the whole church; ``aggregate_only`` hides names."""

    people: set[int] | None
    cells: set[int] | None
    aggregate_only: bool


def reach(db: Session, ctx: AccessContext) -> Reach:
    # Treasurer and fiscal council (note 5) see church-wide numbers, never the people behind them.
    if ctx.church_wide(PERMISSION):
        return Reach(None, None, aggregate_only=bool(ctx.notes(PERMISSION)))
    cell_scope = cells.cell_ids_in_scope(db, ctx, PERMISSION)
    people: set[int] = set(cells.people_in_scope(db, ctx, PERMISSION) or ())
    people |= set(ministries.people_in_scope(db, ctx, PERMISSION) or ())
    return Reach(people, cell_scope if cell_scope is not None else set(), aggregate_only=False)


def _pct(part: int, whole: int) -> float | None:
    return None if whole == 0 else round(part * 100 / whole, 1)


def _delta(now: float | None, before: float | None) -> float | None:
    return None if now is None or before is None else round(now - before, 1)


def _active_members(db: Session, people: set[int] | None) -> set[int]:
    query = (
        select(Person.id)
        .join(PersonStatus, PersonStatus.id == Person.status_id)
        .where(PersonStatus.counts_as_member.is_(True), Person.anonymized_at.is_(None), Person.deceased_at.is_(None))
    )
    if people is not None:
        query = query.where(Person.id.in_(people))
    return set(db.scalars(query))


def _joined(db: Session, people: set[int] | None, start, end) -> int:
    query = select(func.count()).select_from(Person).where(Person.membership_date >= start.date(), Person.membership_date < end.date())
    if people is not None:
        query = query.where(Person.id.in_(people))
    return db.scalar(query) or 0


def _attendance(db: Session, people: set[int] | None, start, end) -> tuple[int, float | None, set[int]]:
    """(services held, average people per service, distinct people) in the window."""
    services, rows = presence.attendance_in(db, start, end, people)
    return services, (round(len(rows) / services, 1) if services else None), {p for _, p in rows}


def _retention(people: set[int] | None, visits: list, weeks: int, shift: int = 0) -> tuple[set[int], set[int]]:
    """Visitors whose first service fell in the window that ended 90 days ago, and those who came back within 90 days."""
    end = utcnow() - timedelta(days=RETENTION_DAYS) - timedelta(weeks=weeks * shift)
    start = end - timedelta(weeks=weeks)
    first: dict[int, object] = {}
    for person, when in visits:
        if person not in first or when < first[person]:
            first[person] = when
    cohort = {p for p, t in first.items() if start <= t < end}
    returned = {p for p, t in visits if p in cohort and first[p] < t <= first[p] + timedelta(days=RETENTION_DAYS)}
    return cohort, returned


def health(db: Session, ctx: AccessContext) -> dict:
    r = reach(db, ctx)
    now = utcnow()
    visits = presence.service_visits(db, r.people)
    out: dict = {
        "aggregate_only": r.aggregate_only,
        "generated_at": now.isoformat(),
        "members": {"active": len(_active_members(db, r.people))},
        "attendance": {},
        "retention": {},
    }
    for weeks in PERIODS:
        start, prev = now - timedelta(weeks=weeks), now - timedelta(weeks=2 * weeks)
        new, before = _joined(db, r.people, start, now + timedelta(days=1)), _joined(db, r.people, prev, start)
        out["members"][f"new_{weeks}w"] = {"value": new, "previous": before, "delta": new - before}
        services, avg, _ = _attendance(db, r.people, start, now)
        avg_prev = _attendance(db, r.people, prev, start)[1]
        out["attendance"][f"{weeks}w"] = {"services": services, "average": avg, "previous": avg_prev, "delta": _delta(avg, avg_prev)}
        cohort, back = _retention(r.people, visits, weeks)
        cohort_prev, back_prev = _retention(r.people, visits, weeks, shift=1)
        rate, rate_prev = _pct(len(back), len(cohort)), _pct(len(back_prev), len(cohort_prev))
        out["retention"][f"{weeks}w"] = {"visitors": len(cohort), "returned": len(back), "rate": rate, "previous": rate_prev, "delta": _delta(rate, rate_prev)}

    counts = cells.status_counts(db, r.cells)
    out["cells"] = {key: counts.get(key, 0) for key in ("ativa", "multiplicando", "pausada")}
    out["cells"]["total"] = sum(out["cells"].values())

    journey = care.funnel(db, r.people)
    if journey:
        out["journey"] = {"track": journey["track"], "all": journey["steps"]}
        for weeks in PERIODS:
            recent = care.funnel(db, r.people, since=now - timedelta(weeks=weeks))
            out["journey"][f"{weeks}w"] = recent["steps"] if recent else []
        for key in ("all", "4w", "12w"):
            for step in out["journey"][key]:
                step["rate"] = _pct(step["done"], step["enrolled"])
    return out


def people_for(db: Session, ctx: AccessContext, kind: str, weeks: int = 12, step_id: str | None = None) -> list[dict]:
    """The people behind a number, within the caller's reach (the router refuses aggregate-only roles first)."""
    r = reach(db, ctx)
    now = utcnow()
    ids: set[int]
    if kind == "members":
        ids = _active_members(db, r.people)
    elif kind == "attendance":
        ids = _attendance(db, r.people, now - timedelta(weeks=weeks), now)[2]
    elif kind in ("retained", "lost"):
        cohort, back = _retention(r.people, presence.service_visits(db, r.people), weeks)
        ids = back if kind == "retained" else cohort - back
    elif kind in ("step_done", "step_pending") and step_id:
        ids = care.step_people(db, step_id, kind == "step_done", r.people)
    else:
        return []
    if not ids:
        return []
    found = db.execute(
        select(Person, PersonStatus.name)
        .join(PersonStatus, PersonStatus.id == Person.status_id)
        .where(Person.id.in_(ids))
        .order_by(Person.full_name)
        .limit(500)
    )
    return [{"id": str(p.public_id), "name": p.social_name or p.full_name, "status": status} for p, status in found]


def cells_for(db: Session, ctx: AccessContext, status: str) -> list[dict]:
    r = reach(db, ctx)
    return [{"id": str(c.public_id), "name": c.name, "meeting": cells.meeting_label(c)} for c in cells.with_status(db, status, r.cells)]
