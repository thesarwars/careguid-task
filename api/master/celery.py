import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "master.settings.dev")

app = Celery("master")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.conf.task_routes = {
    "documentsio.tasks.*": {"queue": "processing"},
    "extractionio.tasks.*": {"queue": "ai"},
}
app.conf.task_default_queue = "default"
app.autodiscover_tasks()
