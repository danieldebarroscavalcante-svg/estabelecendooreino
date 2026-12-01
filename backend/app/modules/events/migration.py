"""EVENTMER (MySQL) to the system (PostgreSQL), M5: F1-29. See docs/fase-0/08-analise-eventmer.md, section 5.

Reads the old tables with plain SQL (no EVENTMER code needed) and writes the new models:
- public ids are kept, so QR codes and "my tickets" links already sent stay valid
  (with MER_EVENTS_QR_SECRET set to EVENTMER's QR_SECRET);
- dates were UTC without time zone and become timestamptz in UTC;
- the EVENTMER team (organization and event members) becomes the event team, with the same level;
- buyers become people afterwards, by the F1-28 linking (same e-mail links, doubtful goes to review);
- images (logo and banner) are only counted: they go to R2 when the file bucket exists.

Checks at the end: rows per table, reserved seats and entries per session must match the source,
otherwise everything is rolled back.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import bindparam, create_engine, func, select, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.modules.access.service import AccessContext
from app.modules.church import service as church
from app.modules.events import people_link
from app.modules.events import service as events
from app.modules.events.models import (
    Event,
    EventBroadcast,
    EventCheckin,
    EventMessageTemplate,
    EventOrder,
    EventSession,
    EventTeamMember,
    Ticket,
    TicketType,
    WaitlistEntry,
)
from app.modules.identity.models import UserAccount
from app.modules.people import service as people

LEVEL = {"owner": "admin", "admin": "admin", "manager": "producao", "checkin": "recepcao"}
RANK = {"recepcao": 1, "producao": 2, "admin": 3}


class MigrationError(Exception):
    pass


@dataclass
class Report:
    events: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    counts: dict[str, tuple[int, int]] = field(default_factory=dict)  # table: (source, target)
    sessions: list[tuple[str, int, int, int, int]] = field(default_factory=list)  # name, reserved src/dst, entries src/dst
    team: int = 0
    linked_orders: int = 0
    images_not_migrated: int = 0
    problems: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        out = [f"Eventos migrados: {', '.join(self.events) or 'nenhum'}"]
        if self.skipped:
            out.append(f"Já existiam (pulados): {', '.join(self.skipped)}")
        out.append("Registros por tabela (EVENTMER → sistema):")
        out += [f"  {table}: {src} → {dst}{'' if src == dst else '  ✗'}" for table, (src, dst) in self.counts.items()]
        out.append("Por sessão (inscrições reservadas e entradas):")
        out += [f"  {name}: reservas {rs} → {rd}, entradas {es} → {ed}" for name, rs, rd, es, ed in self.sessions]
        out.append(f"Equipe do evento: {self.team} pessoa(s)")
        out.append(f"Inscrições ligadas ao cadastro: {self.linked_orders}")
        if self.images_not_migrated:
            out.append(f"Imagens não migradas (logo e banner, esperam o R2): {self.images_not_migrated}")
        out += [f"PROBLEMA: {p}" for p in self.problems]
        return out


def _utc(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):  # drivers without date types (SQLite in the tests)
        value = datetime.fromisoformat(value)
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _uid(public_id: str) -> uuid.UUID:
    return uuid.UUID(str(public_id))


def _stmt(sql: str, params: dict):
    stmt = text(sql)
    lists = [k for k, v in params.items() if isinstance(v, list)]
    return stmt.bindparams(*(bindparam(k, expanding=True) for k in lists)) if lists else stmt


def _rows(conn: Connection, sql: str, **params) -> list[dict]:
    return [dict(r._mapping) for r in conn.execute(_stmt(sql, params), params)]


def _count(conn: Connection, sql: str, **params) -> int:
    return int(conn.execute(_stmt(sql, params), params).scalar_one())


def _team_person(db: Session, user: dict) -> tuple[int, int]:
    """(person_id, account_id) for an EVENTMER team member: the same e-mail, or a new account to sign in without password."""
    email = user["email"].strip().lower()
    account = db.scalar(select(UserAccount).where(func.lower(UserAccount.email) == email))
    if account is not None:
        return account.person_id, account.id
    person = people.single_unclaimed_by_email(db, email) or people.create_person(db, full_name=user["name"], email=email, status_key="visitante")
    account = UserAccount(person_id=person.id, email=email)
    db.add(account)
    db.flush()
    return person.id, account.id


def migrate(db: Session, source_url: str, actor: AccessContext) -> Report:
    """Copy every EVENTMER event that does not exist yet. The caller commits or rolls back."""
    report = Report()
    engine = create_engine(source_url)
    with engine.connect() as conn:
        source_events = _rows(conn, "SELECT * FROM events ORDER BY id")
        users = {u["id"]: u for u in _rows(conn, "SELECT id, email, name FROM users")}
        org_members = _rows(conn, "SELECT user_id, role FROM organization_members")
        site = church.primary_site(db)
        for ev in source_events:
            if db.scalar(select(Event.id).where(Event.slug == ev["slug"])) is not None:
                report.skipped.append(ev["slug"])
                continue
            _copy_event(db, conn, ev, users, org_members, site.id if site else None, actor, report)
            report.events.append(ev["slug"])
        report.images_not_migrated = _count(conn, "SELECT COUNT(*) FROM assets")
        migrated = [e for e in source_events if e["slug"] in report.events]
        _check(db, conn, migrated, report)
    engine.dispose()
    if report.problems:
        raise MigrationError("\n".join(report.lines()))
    report.linked_orders = people_link.link_pending(db)
    return report


def _copy_event(
    db: Session, conn: Connection, ev: dict, users: dict, org_members: list[dict], site_id: int | None, actor: AccessContext, report: Report
) -> None:
    event = Event(
        public_id=_uid(ev["public_id"]),
        slug=ev["slug"],
        title=ev["title"],
        subtitle=ev.get("subtitle"),
        description=ev.get("description"),
        venue_name=ev.get("venue_name"),
        venue_address=ev.get("venue_address"),
        status=ev["status"],
        max_tickets_per_order=ev["max_tickets_per_order"],
        checkin_code=ev.get("checkin_code"),
        site_id=site_id,
        created_at=_utc(ev["created_at"]),
    )
    db.add(event)
    db.flush()

    session_map: dict[int, int] = {}
    for s in _rows(conn, "SELECT * FROM event_sessions WHERE event_id = :e", e=ev["id"]):
        row = EventSession(
            public_id=_uid(s["public_id"]),
            event_id=event.id,
            name=s["name"],
            starts_at=_utc(s["starts_at"]),
            doors_open_at=_utc(s.get("doors_open_at")),
            capacity=s["capacity"],
            overbooking_percent=s.get("overbooking_percent") or 0,
            reserved_count=s["reserved_count"],
        )
        db.add(row)
        db.flush()
        session_map[s["id"]] = row.id

    type_map: dict[int, int] = {}
    for t in _rows(conn, "SELECT * FROM ticket_types WHERE session_id IN :ids", ids=list(session_map)):
        row = TicketType(
            public_id=_uid(t["public_id"]),
            session_id=session_map[t["session_id"]],
            kind=t.get("kind") or "general",
            name=t["name"],
            description=t.get("description"),
            price=t["price"],
            quantity=t["quantity"],
            reserved_count=t["reserved_count"],
            max_per_order=t.get("max_per_order"),
            is_priority=bool(t["is_priority"]),
            is_hidden=bool(t["is_hidden"]),
            sort_order=t["sort_order"],
        )
        db.add(row)
        db.flush()
        type_map[t["id"]] = row.id

    order_map: dict[int, int] = {}
    for o in _rows(conn, "SELECT * FROM orders WHERE event_id = :e ORDER BY id", e=ev["id"]):
        row = EventOrder(
            public_id=_uid(o["public_id"]),
            code=o["code"],
            event_id=event.id,
            buyer_name=o["buyer_name"],
            buyer_email=o["buyer_email"].strip().lower(),
            buyer_phone=o.get("buyer_phone"),
            status=o["status"],
            total=o["total"],
            source=o.get("source"),
            consent_at=_utc(o.get("consent_at")),
            cancelled_at=_utc(o.get("cancelled_at")),
            email_sent_at=_utc(o.get("email_sent_at")),
            is_test=bool(o.get("is_test")),
            created_at=_utc(o["created_at"]),
        )
        db.add(row)
        db.flush()
        order_map[o["id"]] = row.id

    ticket_map: dict[int, int] = {}
    for t in _rows(conn, "SELECT * FROM tickets WHERE order_id IN :ids ORDER BY id", ids=list(order_map)):
        row = Ticket(
            public_id=_uid(t["public_id"]),
            order_id=order_map[t["order_id"]],
            ticket_type_id=type_map[t["ticket_type_id"]],
            session_id=session_map[t["session_id"]],
            attendee_name=t["attendee_name"],
            age_group=t["age_group"],
            accessibility_need=t.get("accessibility_need"),
            status=t["status"],
            checked_in_at=_utc(t.get("checked_in_at")),
            cancelled_at=_utc(t.get("cancelled_at")),
            created_at=_utc(t["created_at"]),
        )
        db.add(row)
        db.flush()
        ticket_map[t["id"]] = row.id

    for c in _rows(conn, "SELECT * FROM checkins WHERE ticket_id IN :ids ORDER BY id", ids=list(ticket_map)):
        operator = users.get(c.get("operator_user_id")) if c.get("operator_user_id") else None
        undoer = users.get(c.get("undone_by_user_id")) if c.get("undone_by_user_id") else None
        db.add(
            EventCheckin(
                ticket_id=ticket_map[c["ticket_id"]],
                session_id=session_map[c["session_id"]],
                operator_name=c.get("operator_name") or (operator["name"] if operator else None),
                method=c["method"],
                gate=c.get("gate"),
                device_id=c.get("device_id"),
                client_uuid=c.get("client_uuid"),
                checked_in_at=_utc(c["checked_in_at"]),
                undone_at=_utc(c.get("undone_at")),
                undone_by_name=c.get("undone_by_name") or (undoer["name"] if undoer else None),
            )
        )

    for w in _rows(conn, "SELECT * FROM waitlist_entries WHERE event_id = :e ORDER BY id", e=ev["id"]):
        db.add(
            WaitlistEntry(
                public_id=_uid(w["public_id"]),
                event_id=event.id,
                name=w["name"],
                email=w["email"].strip().lower(),
                phone=w.get("phone"),
                quantity=w["quantity"],
                status=w["status"],
                notified_at=_utc(w.get("notified_at")),
                hold_until=_utc(w.get("hold_until")),
                consent_at=_utc(w.get("consent_at")),
                created_at=_utc(w["created_at"]),
            )
        )
    for m in _rows(conn, "SELECT * FROM message_templates WHERE event_id = :e", e=ev["id"]):
        db.add(
            EventMessageTemplate(event_id=event.id, kind=m["kind"], subject=m["subject"], heading=m["heading"], body=m["body"], button_label=m["button_label"])
        )
    for b in _rows(conn, "SELECT * FROM broadcasts WHERE event_id = :e", e=ev["id"]):
        db.add(
            EventBroadcast(
                event_id=event.id,
                kind=b["kind"],
                status=b["status"],
                requested_by=b["requested_by"],
                total=b["total"],
                sent=b["sent"],
                failed=b["failed"],
                finished_at=_utc(b.get("finished_at")),
                created_at=_utc(b["created_at"]),
            )
        )
    db.flush()

    # The team: the church role of EVENTMER is valid for every event; the highest level wins.
    levels: dict[int, str] = {}
    for member in [*org_members, *_rows(conn, "SELECT user_id, role FROM event_members WHERE event_id = :e", e=ev["id"])]:
        level = LEVEL.get(member["role"])
        if level and RANK[level] > RANK.get(levels.get(member["user_id"], ""), 0):
            levels[member["user_id"]] = level
    for user_id, level in levels.items():
        user = users.get(user_id)
        if user is None:
            continue
        person_id, account_id = _team_person(db, user)
        if db.scalar(select(EventTeamMember.id).where(EventTeamMember.event_id == event.id, EventTeamMember.person_id == person_id)) is None:
            events.add_team_member(db, actor, event, person_id=person_id, account_id=account_id, level=level, ip=None)
            report.team += 1


def _check(db: Session, conn: Connection, migrated: list[dict], report: Report) -> None:
    if not migrated:
        return
    event_ids = [e["id"] for e in migrated]
    slugs = [e["slug"] for e in migrated]
    target_events = list(db.scalars(select(Event.id).where(Event.slug.in_(slugs))))
    sessions_src = _rows(conn, "SELECT id, public_id, name, reserved_count FROM event_sessions WHERE event_id IN :ids", ids=event_ids)
    session_ids = [s["id"] for s in sessions_src]
    order_ids = [o["id"] for o in _rows(conn, "SELECT id FROM orders WHERE event_id IN :ids", ids=event_ids)]
    source_counts = {
        "eventos": len(migrated),
        "sessões": len(sessions_src),
        "tipos de ingresso": _count(conn, "SELECT COUNT(*) FROM ticket_types WHERE session_id IN :ids", ids=session_ids),
        "inscrições": len(order_ids),
        "ingressos": _count(conn, "SELECT COUNT(*) FROM tickets WHERE order_id IN :ids", ids=order_ids),
        "entradas": _count(conn, "SELECT COUNT(*) FROM checkins WHERE session_id IN :ids", ids=session_ids),
        "lista de espera": _count(conn, "SELECT COUNT(*) FROM waitlist_entries WHERE event_id IN :ids", ids=event_ids),
        "mensagens": _count(conn, "SELECT COUNT(*) FROM message_templates WHERE event_id IN :ids", ids=event_ids),
        "lembretes": _count(conn, "SELECT COUNT(*) FROM broadcasts WHERE event_id IN :ids", ids=event_ids),
    }
    target_sessions = select(EventSession.id).where(EventSession.event_id.in_(target_events))
    target_orders = select(EventOrder.id).where(EventOrder.event_id.in_(target_events))
    target_counts = {
        "eventos": len(target_events),
        "sessões": db.scalar(select(func.count()).select_from(EventSession).where(EventSession.event_id.in_(target_events))),
        "tipos de ingresso": db.scalar(select(func.count()).select_from(TicketType).where(TicketType.session_id.in_(target_sessions))),
        "inscrições": db.scalar(select(func.count()).select_from(EventOrder).where(EventOrder.event_id.in_(target_events))),
        "ingressos": db.scalar(select(func.count()).select_from(Ticket).where(Ticket.order_id.in_(target_orders))),
        "entradas": db.scalar(select(func.count()).select_from(EventCheckin).where(EventCheckin.session_id.in_(target_sessions))),
        "lista de espera": db.scalar(select(func.count()).select_from(WaitlistEntry).where(WaitlistEntry.event_id.in_(target_events))),
        "mensagens": db.scalar(select(func.count()).select_from(EventMessageTemplate).where(EventMessageTemplate.event_id.in_(target_events))),
        "lembretes": db.scalar(select(func.count()).select_from(EventBroadcast).where(EventBroadcast.event_id.in_(target_events))),
    }
    for table, source in source_counts.items():
        report.counts[table] = (int(source), int(target_counts[table] or 0))
        if int(source) != int(target_counts[table] or 0):
            report.problems.append(f"{table}: {source} no EVENTMER, {target_counts[table]} no sistema")
    for s in sessions_src:
        target = db.scalar(select(EventSession).where(EventSession.public_id == _uid(s["public_id"])))
        entries_src = conn.execute(text("SELECT COUNT(*) FROM checkins WHERE session_id = :s AND undone_at IS NULL"), {"s": s["id"]}).scalar_one()
        entries_dst = (
            db.scalar(select(func.count()).select_from(EventCheckin).where(EventCheckin.session_id == target.id, EventCheckin.undone_at.is_(None)))
            if target
            else 0
        )
        reserved_dst = target.reserved_count if target else 0
        report.sessions.append((s["name"], s["reserved_count"], reserved_dst, int(entries_src), int(entries_dst or 0)))
        if s["reserved_count"] != reserved_dst or int(entries_src) != int(entries_dst or 0):
            report.problems.append(f"sessão {s['name']}: reservas ou entradas diferentes")
