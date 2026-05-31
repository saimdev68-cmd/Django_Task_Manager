import logging

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from .models import Task


logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
    name="task.tasks.mark_failed_tasks"
)
def mark_failed_tasks(self):
    try:
        now = timezone.now()

        with transaction.atomic():
            updated = Task.objects.filter(
                due_date__lt=now.date(),
                status=Task.Choice.pending,
            ).update(
                status=Task.Choice.failed,
                complete_or_failed_at=now,
            )

        logger.info(
            "Overdue task check completed. %s task(s) marked failed.",
            updated
        )

        return {
            "success": True,
            "updated_tasks": updated,
            "timestamp": str(now),
        }

    except Exception as exc:
        logger.exception("Failed to process overdue tasks")
        raise self.retry(exc=exc)