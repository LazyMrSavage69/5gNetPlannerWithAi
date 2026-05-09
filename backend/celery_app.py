from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "netplanner",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    imports=("app.tasks.rf_tasks",),
)

# Ensure task modules are imported in both worker runtime and direct app loads.
import app.tasks.rf_tasks  # noqa: E402,F401
