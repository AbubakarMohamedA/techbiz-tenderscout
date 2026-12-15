"""
Module name   : applications.apps
Purpose       : Django app configuration of the "My applications" bounded context.
Description   : One app per bounded context (3D §5.3.2). The app has no Django models: data
                lives in PostgreSQL behind stored procedures (ADR 0002), so there are no
                Django migrations either; schema changes are SQL files in db/migrations/
                (3D §5.3.3).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 ARC-01      Requirements : REQ-TBD
Unit tests    : tests/api/test_applications.py
Hard-coding approval : none
Sample execute: INSTALLED_APPS = [..., "applications"]

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""

from django.apps import AppConfig


class ApplicationsConfig(AppConfig):
    name = "applications"
    verbose_name = "My applications"
