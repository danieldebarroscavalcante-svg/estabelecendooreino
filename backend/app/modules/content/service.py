"""Messages and notes, devotionals, live and reading plans (M6: F1-35 to F1-38).

Following the Bible research (docs/fase-0/09-pesquisas.md): the system does not carry the text of NAA
or NVI. Plans and devotionals show the reference and a button that opens it on YouVersion.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import quote_plus

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict, not_found
from app.core.time import local_tz, utcnow
from app.modules.church import service as church
from app.modules.content.models import Devotional, Message, MessageNote, ReadingEnrollment, ReadingPlan, ReadingPlanDay, ReadingProgress, Series
from app.modules.people import records
from app.modules.services import service as services

NVI_VERSION_ID = 129  # YouVersion's id for the NVI (Nova Versão Internacional, português), from the research
MAX_REFERENCES = 8


def today() -> date:
    return utcnow().astimezone(local_tz()).date()


def _uid(public_id: str):
    uid = records._uuid(public_id)
    if uid is None:
        raise not_found("Não encontrado.")
    return uid


def bible_links(reference: str) -> dict[str, str]:
    """Where to read a passage: the NVI on YouVersion, or the version the person already uses there."""
    query = quote_plus(reference)
    return {
        "nvi": f"https://www.bible.com/search/bible?q={query}&version_id={NVI_VERSION_ID}",
        "any": f"https://www.bible.com/search/bible?q={query}",
    }


def clean_references(values: list[str] | None) -> list[str]:
    refs = [" ".join(v.split())[:80] for v in (values or []) if v and v.strip()]
    if len(refs) > MAX_REFERENCES:
        raise bad_request("too_many_references", f"Use até {MAX_REFERENCES} referências.")
    return refs


def _url(value: str | None, field: str) -> str | None:
    value = (value or "").strip()
    if not value:
        return None
    if not value.startswith("https://"):
        raise bad_request("invalid_url", f"O link de {field} precisa começar com https://")
    return value[:500]


# --- live (F1-37) ---------------------------------------------------------------------------


def live(db: Session) -> dict:
    """The live card: open while a service is happening (check-in window), always with the channel link."""
    info = church.get_church(db)
    channel = (info.youtube_url if info else None) or ""
    open_now = services.open_services(db)
    current = next((s for s in open_now if s.status == "agendado"), None)
    return {
        "channel_url": channel or None,
        "live_url": f"{channel.rstrip('/')}/live" if channel else None,
        "live_now": current is not None,
        "service": current.name if current else None,
    }


# --- messages (F1-35) -----------------------------------------------------------------------


def by_public_id(db: Session, public_id: str, *, include_draft: bool = False) -> Message:
    message = db.scalar(select(Message).where(Message.public_id == _uid(public_id)))
    if message is None or (not message.is_published and not include_draft):
        raise not_found("Mensagem não encontrada.")
    return message


def messages(db: Session, *, include_draft: bool = False, limit: int = 60) -> list[Message]:
    stmt = select(Message).order_by(Message.preached_on.desc(), Message.id.desc()).limit(limit)
    if not include_draft:
        stmt = stmt.where(Message.is_published.is_(True))
    return list(db.scalars(stmt))


def series_list(db: Session) -> list[Series]:
    return list(db.scalars(select(Series).order_by(Series.title)))


def series_by_public_id(db: Session, public_id: str) -> Series:
    series = db.scalar(select(Series).where(Series.public_id == _uid(public_id)))
    if series is None:
        raise not_found("Série não encontrada.")
    return series


def save_series(db: Session, title: str, description: str | None) -> Series:
    title = " ".join(title.split())
    if len(title) < 2:
        raise bad_request("invalid_title", "Informe o nome da série.")
    series = Series(title=title[:120], description=(description or "").strip()[:300] or None)
    db.add(series)
    db.flush()
    return series


def save_message(db: Session, data: dict, message: Message | None = None) -> Message:
    title = " ".join((data.get("title") or (message.title if message else "")).split())
    if len(title) < 3:
        raise bad_request("invalid_title", "Informe o título da mensagem.")
    # Validate everything first: nothing is added to the session for a message that will be refused.
    youtube = _url(data["youtube_url"], "vídeo") if "youtube_url" in data else None
    audio = _url(data["audio_url"], "áudio") if "audio_url" in data else None
    references = clean_references(data["references"]) if "references" in data else None
    if message is None:
        message = Message(title=title, preached_on=data.get("preached_on") or today())
        db.add(message)
    message.title = title[:150]
    if data.get("preached_on"):
        message.preached_on = data["preached_on"]
    if "preacher" in data:
        message.preacher = (data["preacher"] or "").strip()[:120] or None
    if "youtube_url" in data:
        message.youtube_url = youtube
    if "audio_url" in data:
        message.audio_url = audio
    if "outline" in data:
        message.outline = (data["outline"] or "").strip()[:20000] or None
    if references is not None:
        message.references = references
    if "series_id" in data:
        message.series_id = data["series_id"]
    if data.get("is_published") is not None:
        message.is_published = data["is_published"]
    db.flush()
    return message


def delete_message(db: Session, message: Message) -> None:
    db.delete(message)
    db.flush()


def note_of(db: Session, person_id: int, message: Message) -> MessageNote | None:
    return db.scalar(select(MessageNote).where(MessageNote.person_id == person_id, MessageNote.message_id == message.id))


def save_note(db: Session, person_id: int, message: Message, body: str) -> MessageNote | None:
    """The person's own note. An empty text removes it."""
    body = body.strip()
    note = note_of(db, person_id, message)
    if not body:
        if note is not None:
            db.delete(note)
            db.flush()
        return None
    if note is None:
        note = MessageNote(person_id=person_id, message_id=message.id, body=body[:20000])
        db.add(note)
    note.body = body[:20000]
    db.flush()
    return note


def notes_of(db: Session, person_id: int) -> list[tuple[MessageNote, Message]]:
    rows = db.execute(
        select(MessageNote, Message)
        .join(Message, Message.id == MessageNote.message_id)
        .where(MessageNote.person_id == person_id)
        .order_by(MessageNote.updated_at.desc())
    ).all()
    return [(n, m) for n, m in rows]


# --- devotionals (F1-36) --------------------------------------------------------------------


def devotional_for(db: Session, day: date | None = None) -> Devotional | None:
    return db.scalar(select(Devotional).where(Devotional.publish_on == (day or today())))


def devotionals(db: Session, *, upcoming: bool) -> list[Devotional]:
    """Panel: the scheduled ones (today on); app: the days already published, newest first."""
    stmt = select(Devotional)
    if upcoming:
        stmt = stmt.where(Devotional.publish_on >= today()).order_by(Devotional.publish_on)
    else:
        stmt = stmt.where(Devotional.publish_on <= today()).order_by(Devotional.publish_on.desc()).limit(30)
    return list(db.scalars(stmt))


def devotional_by_public_id(db: Session, public_id: str) -> Devotional:
    item = db.scalar(select(Devotional).where(Devotional.public_id == _uid(public_id)))
    if item is None:
        raise not_found("Devocional não encontrado.")
    return item


def save_devotional(db: Session, data: dict, item: Devotional | None = None) -> Devotional:
    title = " ".join((data.get("title") or (item.title if item else "")).split())
    body = (data.get("body") or (item.body if item else "")).strip()
    if len(title) < 3 or len(body) < 10:
        raise bad_request("invalid_text", "Escreva o título e o texto do devocional.")
    publish_on = data.get("publish_on") or (item.publish_on if item else None)
    if publish_on is None:
        raise bad_request("invalid_date", "Escolha o dia em que ele aparece.")
    clash = db.scalar(select(Devotional.id).where(Devotional.publish_on == publish_on))
    if clash is not None and (item is None or clash != item.id):
        raise conflict("day_taken", "Já existe um devocional para esse dia.")
    if item is None:
        item = Devotional(publish_on=publish_on, title=title, body=body)
        db.add(item)
    item.publish_on, item.title, item.body = publish_on, title[:150], body[:20000]
    if "reference" in data:
        item.reference = (data["reference"] or "").strip()[:80] or None
    if "author" in data:
        item.author = (data["author"] or "").strip()[:120] or None
    db.flush()
    return item


# --- reading plans (F1-38) ------------------------------------------------------------------


def plans(db: Session, *, include_inactive: bool = False) -> list[ReadingPlan]:
    stmt = select(ReadingPlan).order_by(ReadingPlan.title)
    if not include_inactive:
        stmt = stmt.where(ReadingPlan.is_active.is_(True))
    return list(db.scalars(stmt))


def plan_by_public_id(db: Session, public_id: str) -> ReadingPlan:
    plan = db.scalar(select(ReadingPlan).where(ReadingPlan.public_id == _uid(public_id)))
    if plan is None:
        raise not_found("Plano não encontrado.")
    return plan


def plan_days(db: Session, plan: ReadingPlan) -> list[ReadingPlanDay]:
    return list(db.scalars(select(ReadingPlanDay).where(ReadingPlanDay.plan_id == plan.id).order_by(ReadingPlanDay.day_number)))


def save_plan(db: Session, data: dict, plan: ReadingPlan | None = None) -> ReadingPlan:
    title = " ".join((data.get("title") or (plan.title if plan else "")).split())
    if len(title) < 3:
        raise bad_request("invalid_title", "Informe o nome do plano.")
    if plan is None:
        plan = ReadingPlan(title=title)
        db.add(plan)
    plan.title = title[:120]
    if "description" in data:
        plan.description = (data["description"] or "").strip()[:300] or None
    if data.get("is_active") is not None:
        plan.is_active = data["is_active"]
    db.flush()
    return plan


def set_days(db: Session, plan: ReadingPlan, days: list[list[str]]) -> int:
    """The whole plan at once: one list of references per day. Days that already have progress keep their number."""
    if not days or len(days) > 730:
        raise bad_request("invalid_days", "Informe de 1 a 730 dias.")
    existing = {d.day_number: d for d in plan_days(db, plan)}
    for number, refs in enumerate(days, start=1):
        clean = clean_references(refs)
        if not clean:
            raise bad_request("empty_day", f"O dia {number} está sem leitura.")
        row = existing.pop(number, None)
        if row is None:
            db.add(ReadingPlanDay(plan_id=plan.id, day_number=number, references=clean))
        else:
            row.references = clean
    for row in existing.values():
        db.delete(row)
    db.flush()
    return len(days)


@dataclass
class PlanView:
    plan: ReadingPlan
    total_days: int
    enrollment: ReadingEnrollment | None
    done: set[int]

    @property
    def next_day(self) -> int | None:
        """The day to read now: the first one not marked yet."""
        for number in range(1, self.total_days + 1):
            if number not in self.done:
                return number
        return None


def enrollment_of(db: Session, person_id: int, plan: ReadingPlan) -> ReadingEnrollment | None:
    return db.scalar(select(ReadingEnrollment).where(ReadingEnrollment.person_id == person_id, ReadingEnrollment.plan_id == plan.id))


def done_days(db: Session, enrollment: ReadingEnrollment | None) -> set[int]:
    if enrollment is None:
        return set()
    return set(db.scalars(select(ReadingProgress.day_number).where(ReadingProgress.enrollment_id == enrollment.id)))


def plan_view(db: Session, person_id: int, plan: ReadingPlan) -> PlanView:
    total = int(db.scalar(select(func.count()).select_from(ReadingPlanDay).where(ReadingPlanDay.plan_id == plan.id)) or 0)
    enrollment = enrollment_of(db, person_id, plan)
    return PlanView(plan, total, enrollment, done_days(db, enrollment))


def start_plan(db: Session, person_id: int, plan: ReadingPlan) -> ReadingEnrollment:
    if not plan.is_active:
        raise bad_request("inactive_plan", "Esse plano não está disponível.")
    if not plan_days(db, plan):
        raise bad_request("empty_plan", "Esse plano ainda não tem dias.")
    enrollment = enrollment_of(db, person_id, plan)
    if enrollment is None:
        enrollment = ReadingEnrollment(person_id=person_id, plan_id=plan.id, started_on=today())
        db.add(enrollment)
        db.flush()
    return enrollment


def leave_plan(db: Session, person_id: int, plan: ReadingPlan) -> None:
    enrollment = enrollment_of(db, person_id, plan)
    if enrollment is not None:
        db.delete(enrollment)
        db.flush()


def mark_day(db: Session, person_id: int, plan: ReadingPlan, day_number: int, read: bool) -> PlanView:
    enrollment = enrollment_of(db, person_id, plan)
    if enrollment is None:
        raise bad_request("not_enrolled", "Comece o plano antes de marcar a leitura.")
    total = len(plan_days(db, plan))
    if not 1 <= day_number <= total:
        raise not_found("Dia não encontrado.")
    row = db.scalar(select(ReadingProgress).where(ReadingProgress.enrollment_id == enrollment.id, ReadingProgress.day_number == day_number))
    if read and row is None:
        db.add(ReadingProgress(enrollment_id=enrollment.id, day_number=day_number, read_on=today()))
    elif not read and row is not None:
        db.delete(row)
    db.flush()
    done = done_days(db, enrollment)
    enrollment.finished_at = utcnow() if len(done) >= total else None
    db.flush()
    return PlanView(plan, total, enrollment, done)


def streak(db: Session, person_id: int) -> int:
    """Days in a row with some reading marked, counting back from today (yesterday still holds the streak)."""
    days = set(
        db.scalars(
            select(ReadingProgress.read_on)
            .join(ReadingEnrollment, ReadingEnrollment.id == ReadingProgress.enrollment_id)
            .where(ReadingEnrollment.person_id == person_id, ReadingProgress.read_on >= today() - timedelta(days=400))
        )
    )
    cursor = today() if today() in days else today() - timedelta(days=1)
    count = 0
    while cursor in days:
        count += 1
        cursor -= timedelta(days=1)
    return count


def my_plans(db: Session, person_id: int) -> list[PlanView]:
    views = [plan_view(db, person_id, p) for p in plans(db)]
    return [v for v in views if v.total_days > 0]


def published_with_series(db: Session, limit: int) -> list[tuple[Message, str | None]]:
    """Published messages (newest first) with their series title, for the public site."""
    out = []
    for m in messages(db, limit=limit):
        series = db.get(Series, m.series_id) if m.series_id else None
        out.append((m, series.title if series else None))
    return out
