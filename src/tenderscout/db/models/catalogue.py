"""The Compliance Catalogue, one row per version and item (§15.5, ADR 0018). The blueprint names no
tables for it. Our own answers are not here: they stay in `compliance_item` and `staff_profile`."""

from __future__ import annotations

from django.db import models

from tenderscout.db.choices import (
    ANSWER_PLACES,
    CATALOGUE_LEVELS,
    CATALOGUE_PRIORITIES,
    REQUIREMENT_STAGES,
    check_in,
)
from tenderscout.db.models._columns import (
    Row,
    boolean,
    fk,
    integer,
    jsonb,
    text,
    timestamptz,
)


class CatalogueVersion(Row):
    """What a version was counted from. Version 1 is the sample of 21 analysed tenders."""

    version = models.IntegerField(primary_key=True)
    created_at = timestamptz(required=True, now=True)
    sample_count = integer(required=True)  # tenders of the sample still counted
    sample_checked = integer(required=True)  # of these, checked by a person (§8.3.3)
    learned_count = integer(required=True)
    learned_checked = integer(required=True)
    unmatched_count = integer(
        required=True
    )  # learned requirements no item was found for

    class Meta:
        db_table = "catalogue_version"


class CatalogueItem(Row):
    pk = models.CompositePrimaryKey("version_id", "key")
    version = fk("tenderscout.CatalogueVersion", cascade=True, required=True)
    key = text(required=True)  # TAX_COMPLIANCE, KEY_STAFF_PROJECT_MANAGER ...
    item = text(required=True)
    kind = text()  # Certificate, Declaration, Security ...
    stage = text(required=True)
    level = text(required=True)  # FIRM or INDIVIDUAL (key staff)
    answered_by = text(required=True)  # where our status is found
    compliance_key = fk("tenderscout.ComplianceItem", db_column="compliance_key")
    frequency_count = integer(required=True)
    sample_size = integer(required=True)  # the tenders that were searched for the item
    by_method = jsonb()  # {"OPEN": [10, 12]}: asked for in 10 of 12
    entity_types = jsonb()  # {"REGULATOR": 4}: kinds of entity that ask for it
    typical_threshold = text()  # as the analyses of the sample put it
    thresholds = jsonb()  # learned tenders: {"within_months": {"6": 5, "3": 1}}
    issuing_body = text()
    validity = text()
    lead_time = text()
    lead_time_by = text()  # the role that filled it in; empty when it is the sample's
    official_sources = jsonb()  # web addresses
    knockout = boolean(required=True)
    priority = text(required=True)
    citations = jsonb()  # 2 to 3 of {"tender", "document", "page", "requirement_id"}

    class Meta:
        db_table = "catalogue_item"
        constraints = [
            check_in("catalogue_item", "stage", REQUIREMENT_STAGES),
            check_in("catalogue_item", "level", CATALOGUE_LEVELS),
            check_in("catalogue_item", "answered_by", ANSWER_PLACES),
            check_in("catalogue_item", "priority", CATALOGUE_PRIORITIES),
        ]
