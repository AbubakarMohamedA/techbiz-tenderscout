"""
Module name   : common
Purpose       : Cross-cutting code every bounded context uses (errors, auth, logging, limits, SQL).
Description   : A Django app (so its locale/ catalogue is found) with no models. Contexts such
                as `applications` depend on it; it depends on none of them (3D §5.3.2; ADR 0003).
Original author : <name or account>
Original implementation date : yyyy-mm-dd
Design ref    : D-05 ARC-01      Requirements : REQ-TBD
Unit tests    : src/common/tests/
Hard-coding approval : none
Sample execute: from common.errors import ProblemError

CHANGE CONTROL LIST
Date       | Author | Change ID | Reason   | Description
yyyy-mm-dd | <name> | CR-0001   | Template | Created from the Project-Kits Django kit
"""
