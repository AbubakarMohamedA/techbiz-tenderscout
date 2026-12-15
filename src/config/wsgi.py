"""
Module name   : config.wsgi
Purpose       : WSGI entry point for Gunicorn (3D §5.3.2: WSGI by default).
Description   : Defaults to the production settings, so a process started without
                DJANGO_SETTINGS_MODULE fails closed on missing values instead of running with
                developer settings.
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 ARC-01      Requirements : REQ-TBD
Unit tests    : tools/build-release.sh --check (REL-01..REL-09)
Hard-coding approval : none
Sample execute: gunicorn -c gunicorn.conf.py config.wsgi:application

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")

application = get_wsgi_application()
