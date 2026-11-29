import logging
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.email import EmailCapReached
from app.core.time import utcnow
from app.modules.outbox.models import OutboxMessage

log = logging.getLogger(__name__)

Handler = Callable[[Session, dict], None]
_handlers: dict[str, Handler] = {}
# Called after a commit with the ids of the new messages. Production schedules Celery tasks;
# the test suite processes them right away in the same session.
_dispatch_hook: Callable[[Session, list[int]], None] | None = None

MAX_ATTEMPTS = 8


def handler(kind: str) -> Callable[[Handler], Handler]:
    def register(fn: Handler) -> Handler:
        _handlers[kind] = fn
        return fn

    return register


def set_dispatch_hook(hook: Callable[[Session, list[int]], None] | None) -> None:
    global _dispatch_hook
    _dispatch_hook = hook


def enqueue(db: Session, kind: str, payload: dict, priority: int = 5) -> OutboxMessage:
    message = OutboxMessage(kind=kind, payload=payload, priority=priority)
    db.add(message)
    db.flush()
    db.info.setdefault("outbox_ids", []).append(message.id)
    return message


def commit(db: Session) -> None:
    """Commit, then hand the messages written in this transaction to the dispatcher."""
    ids = db.info.pop("outbox_ids", [])
    db.commit()
    if ids and _dispatch_hook is not None:
        _dispatch_hook(db, ids)


def process(db: Session, message: OutboxMessage) -> bool:
    if message.processed_at is not None:
        return True
    fn = _handlers.get(message.kind)
    if fn is None:
        message.last_error = f"sem handler para {message.kind}"
        return False
    try:
        fn(db, message.payload)
    except EmailCapReached:
        # Not a failure: try again after the daily window moves.
        message.available_at = utcnow() + timedelta(hours=1)
        return False
    except Exception as exc:  # noqa: BLE001 - any failure is recorded and retried later
        message.attempts += 1
        message.last_error = repr(exc)[:1000]
        message.available_at = utcnow() + timedelta(minutes=2 ** min(message.attempts, 8))
        log.warning("falha na caixa de saída", extra={"data": {"kind": message.kind, "id": message.id, "attempts": message.attempts}})
        return False
    message.processed_at = utcnow()
    return True


def process_ids(db: Session, ids: list[int]) -> None:
    for message in db.scalars(select(OutboxMessage).where(OutboxMessage.id.in_(ids)).order_by(OutboxMessage.priority, OutboxMessage.id)):
        process(db, message)
    db.commit()


def sweep(db: Session, limit: int = 200) -> int:
    """Process everything that is due. Run every minute by Celery beat."""
    due = db.scalars(
        select(OutboxMessage)
        .where(OutboxMessage.processed_at.is_(None), OutboxMessage.available_at <= utcnow(), OutboxMessage.attempts < MAX_ATTEMPTS)
        .order_by(OutboxMessage.priority, OutboxMessage.id)
        .limit(limit)
        .with_for_update(skip_locked=True)
    ).all()
    done = sum(process(db, m) for m in due)
    db.commit()
    return done
