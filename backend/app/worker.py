"""Tâches en arrière-plan (Celery + Redis).

- `dispatch_due_checks` s'exécute toutes les `SCHEDULER_TICK_SECONDS` (Celery Beat) et
  crée une tâche par lot (pharmacie × grossiste × compte) dont la vérification est due.
- `check_batch` interroge le grossiste ; en cas d'indisponibilité passagère,
  elle est relancée jusqu'à 3 fois avec un délai croissant.
- `refresh_bdpm` met à jour le catalogue chaque mois.

Lancement :
    celery -A app.worker worker --loglevel=info
    celery -A app.worker beat --loglevel=info
"""

from pathlib import Path

from celery import Celery
from celery.schedules import crontab

from app.config import get_settings
from app.connectors.base import ConnectorTemporaryError
from app.db import session_factory
from app.security import configure_logging
from app.services import monitoring

settings = get_settings()
configure_logging()

celery_app = Celery("pharmalerte", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    timezone="Europe/Paris",
    beat_schedule={
        "dispatch-due-checks": {
            "task": "app.worker.dispatch_due_checks",
            "schedule": float(settings.scheduler_tick_seconds),
        },
        "refresh-bdpm-monthly": {
            "task": "app.worker.refresh_bdpm",
            "schedule": crontab(day_of_month="2", hour="4", minute="0"),
        },
    },
)

MAX_RETRIES = 3


@celery_app.task(name="app.worker.dispatch_due_checks")
def dispatch_due_checks() -> int:
    with session_factory()() as db:
        groups = monitoring.due_watch_ids(db)
    for watch_ids in groups.values():
        check_batch.delay(watch_ids)
    return len(groups)


@celery_app.task(name="app.worker.check_batch", bind=True, max_retries=MAX_RETRIES)
def check_batch(self, watch_ids: list[int]) -> int:
    final_attempt = self.request.retries >= MAX_RETRIES
    with session_factory()() as db:
        try:
            return monitoring.run_checks(db, watch_ids, final_attempt=final_attempt, only_due=True)
        except ConnectorTemporaryError as exc:
            raise self.retry(exc=exc, countdown=60 * 2 ** self.request.retries) from exc


@celery_app.task(name="app.worker.refresh_bdpm")
def refresh_bdpm() -> int:
    from app.services import bdpm

    directory = Path("data/bdpm")
    bdpm.download(directory)
    with session_factory()() as db:
        return bdpm.import_directory(db, directory)
