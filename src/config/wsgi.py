"""WSGI entry point for Gunicorn (gunicorn.conf.py).

Defaults to the production settings, so a process started without DJANGO_SETTINGS_MODULE fails
closed on missing values instead of running with developer settings.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")

application = get_wsgi_application()
