"""The Celery app: workers and Beat (FR-007, ADR 0011). Settings are the CELERY_ names in
config.settings.base. DJANGO_SETTINGS_MODULE must be set: there is no default here, so a worker
never runs with the wrong environment by accident.

    celery --workdir src -A config worker -Q crawl -c 1
    celery --workdir src -A config worker -Q celery -c 1   # messages, checks, alerts (ADR 0041)
    celery --workdir src -A config worker -Q llm -c 4      # Claude tasks (FR-005, ADR 0012)
    celery --workdir src -A config worker -Q process -c 2  # documents (FR-019, ADR 0014)
    celery --workdir src -A config beat
"""

from __future__ import annotations

from celery import Celery
from celery.signals import setup_logging

app = Celery("tenderscout")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks(["tenderscout"])


@setup_logging.connect
def _keep_django_logging(**_: object) -> None:
    """With a receiver here Celery leaves logging alone, so workers write the JSON lines of
    common.logging, which never hold task arguments or exception messages."""
