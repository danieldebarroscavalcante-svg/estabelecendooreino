import logging

from sqlalchemy.orm import Session

from app.core.db import new_session
from app.modules.care import service as care
from app.modules.cells import service as _cells  # noqa: F401 - registers the outbox handlers
from app.modules.events import emails as _event_emails  # noqa: F401 - registers the outbox handlers
from app.modules.events import service as events
from app.modules.giving import service as giving
from app.modules.identity import service as _identity  # noqa: F401 - registers the outbox handlers
from app.modules.notifications import service as notifications
from app.modules.outbox import service as outbox
from app.modules.privacy import service as privacy
from app.modules.schedules import service as schedules
from app.modules.services import service as services
from app.workers.celery_app import celery_app

notifications.install_suppression()

log = logging.getLogger(__name__)


@celery_app.task(name="outbox.process")
def process_outbox(ids: list[int]) -> None:
    with new_session() as db:
        outbox.process_ids(db, ids)


@celery_app.task(name="outbox.sweep")
def sweep_outbox() -> int:
    with new_session() as db:
        return outbox.sweep(db)


def dispatch_after_commit(_db: Session, ids: list[int]) -> None:
    """Hand new outbox messages to the worker. If the broker is down, the sweep picks them up."""
    try:
        process_outbox.delay(ids)
    except Exception:
        log.warning("fila indisponível; a varredura da caixa de saída envia depois", exc_info=True)


@celery_app.task(name="services.generate")
def generate_services() -> int:
    with new_session() as db:
        created = services.generate(db)
        db.commit()
        return created


@celery_app.task(name="care.sweep")
def care_sweep() -> dict:
    with new_session() as db:
        result = care.sweep(db)
        outbox.commit(db)
        return result.__dict__


@celery_app.task(name="schedules.remind")
def schedules_remind() -> int:
    with new_session() as db:
        sent = schedules.send_reminders(db)
        outbox.commit(db)
        return sent


@celery_app.task(name="events.sweep")
def events_sweep() -> int:
    with new_session() as db:
        called = events.sweep(db)
        outbox.commit(db)
        return called


@celery_app.task(name="giving.expire")
def giving_expire() -> int:
    with new_session() as db:
        expired = giving.expire_stale(db)
        db.commit()
        return expired


@celery_app.task(name="announcements.send")
def announcements_send() -> int:
    with new_session() as db:
        sent = notifications.send_due(db)
        outbox.commit(db)
        return sent


@celery_app.task(name="email.bounces")
def email_bounces() -> int:
    with new_session() as db:
        found = notifications.read_bounces(db)
        db.commit()
        return found


@celery_app.task(name="privacy.purge")
def purge_expired_data() -> dict:
    """Erases data past the 12-month retention period (LGPD)."""
    with new_session() as db:
        result = privacy.purge_expired(db)
        db.commit()
        return result
