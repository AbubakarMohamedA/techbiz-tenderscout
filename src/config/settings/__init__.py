"""
Module name   : config.settings
Purpose       : One settings module per environment, chosen with DJANGO_SETTINGS_MODULE.
Description   : base (shared secure defaults), dev (developer machine), test (pytest),
                production (test, UAT and production environments) (3D §5.3.2; Django
                Settings.pdf, p.1).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 CFG-01      Requirements : REQ-TBD
Unit tests    : src/common/tests/test_env.py
Hard-coding approval : none
Sample execute: DJANGO_SETTINGS_MODULE=config.settings.dev

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""
