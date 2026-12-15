"""Outcomes for history and learning (§7, §15.8), training records (§8.3) and the corrections
loop (§15.7)."""

from __future__ import annotations

from django.db import models

from tenderscout.db.choices import STAGES_REACHED, TRAINING_STATUSES, check_in
from tenderscout.db.models._columns import (
    Row,
    boolean,
    date,
    fk,
    integer,
    jsonb,
    numeric,
    pk_fk,
    text,
    timestamptz,
)


class OpeningRecord(Row):
    tender = fk("tenderscout.Tender", cascade=True)
    opened_at = timestamptz()
    bids_received = integer()
    raw_json = jsonb()

    class Meta:
        db_table = "opening_record"


class OpeningBid(Row):
    opening = fk("tenderscout.OpeningRecord", cascade=True)
    supplier_name = text()
    bid_price = numeric(18, 2)
    currency = text(default="KES")

    class Meta:
        db_table = "opening_bid"


class Award(Row):
    tender = fk("tenderscout.Tender")
    portal = text()
    contract_no = text()
    supplier_name = text()
    amount = numeric(18, 2)
    award_date = date()
    start_date = date()
    end_date = date()
    raw_json = jsonb()

    class Meta:
        db_table = "award"


class OurBidOutcome(Row):
    tender = fk("tenderscout.Tender")
    submitted = boolean()
    our_price = numeric(18, 2)
    stage_reached = text()
    failed_reason = text()
    regret_letter_storage_key = text()
    recorded_by = text()
    recorded_at = timestamptz(now=True)

    class Meta:
        db_table = "our_bid_outcome"
        constraints = [check_in("our_bid_outcome", "stage_reached", STAGES_REACHED)]


class TrainingRecord(Row):
    """One per tender learned (§8.3)."""

    tender = pk_fk("tenderscout.Tender")
    queue_position = integer()
    status = text()
    failure_reason = text()
    tags = jsonb()  # method, submission, size, duration, ... outcome
    submission = jsonb()  # channel and instructions with citations (§8.3.4)
    in_verification_sample = boolean(default=False)
    verified_by = text()
    verified_at = timestamptz()
    learned_at = timestamptz()

    class Meta:
        db_table = "training_record"
        constraints = [check_in("training_record", "status", TRAINING_STATUSES)]


class Correction(Row):
    tender = fk("tenderscout.Tender")
    target = text()  # REQUIREMENT, CITATION, VERDICT, GAP_TYPE, ANSWER, CLASSIFICATION
    target_id = models.BigIntegerField(null=True, blank=True)
    correction_type = text()
    old_value = jsonb()
    new_value = jsonb()
    made_by = text()
    made_at = timestamptz(now=True)
    applied_in_prompt_version = text()

    class Meta:
        db_table = "correction"
