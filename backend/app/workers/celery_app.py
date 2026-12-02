from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery("mer", broker=settings.redis_url, include=["app.workers.tasks"])
celery_app.conf.update(
    timezone=settings.timezone,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "outbox-sweep": {"task": "outbox.sweep", "schedule": 60.0},
        # Keeps the next 8 weeks of services on the agenda.
        "services-generate": {"task": "services.generate", "schedule": 6 * 3600.0},
        # Enrolls visitors, completes automatic steps, escalates late contacts and opens absence alerts.
        "care-sweep": {"task": "care.sweep", "schedule": 600.0},
        # Reminds whoever is scheduled about 24 h before the service.
        "schedules-remind": {"task": "schedules.remind", "schedule": 900.0},
        # Expired waiting-list holds go to the next in line.
        "events-sweep": {"task": "events.sweep", "schedule": 300.0},
        # Pix QR codes never paid leave the treasury's waiting list after 30 days.
        "giving-expire": {"task": "giving.expire", "schedule": 6 * 3600.0},
        # Scheduled announcements whose time came.
        "announcements-send": {"task": "announcements.send", "schedule": 120.0},
        # Bounced addresses, from the mailbox folder (ADR 0010).
        "email-bounces": {"task": "email.bounces", "schedule": 3600.0},
        # Visitors and event registrations past 12 months without contact are erased.
        "privacy-purge": {"task": "privacy.purge", "schedule": 24 * 3600.0},
    },
)
