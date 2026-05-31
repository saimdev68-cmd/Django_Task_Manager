from celery import Celery
import os
from celery.schedules import crontab


os.environ.setdefault('DJANGO_SETTINGS_MODULE',"core.settings")
app = Celery("Todolist")
app.config_from_object('django.conf:settings',namespace="CELERY")
app.autodiscover_tasks()


app.conf.beat_schedule = {
    "fail-overdue-tasks-every-minute": {
        "task": "task.tasks.mark_failed_tasks",
        "schedule": crontab(),  
    },
}