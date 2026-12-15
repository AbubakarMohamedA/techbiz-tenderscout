"""Procuring entities, tenders, where they were seen, documents and chunks (§7), lots (§7.1),
linked tenders (§8.6) and the read-once ledger (§8.4)."""

from __future__ import annotations

from django.db import models

from tenderscout.db.choices import LINK_TYPES, METHOD_CODES, PORTALS, check_in, unique
from tenderscout.db.models._columns import (
    Row,
    bigint,
    boolean,
    embedding,
    fk,
    integer,
    jsonb,
    numeric,
    pk_fk,
    sha256,
    text,
    text_array,
    timestamptz,
)


class ProcuringEntity(Row):
    name = text(required=True)
    name_normalised = text(required=True)
    type = text()  # ministry, county, state corporation, university, NG-CDF...
    county = text()
    egp_pe_code = text()
    ppip_pe_id = bigint()

    class Meta:
        db_table = "procuring_entity"
        constraints = [unique("procuring_entity", "name_normalised")]


class Tender(Row):
    """One logical tender, de-duplicated across portals."""

    title = text(required=True)
    tender_ref = text()
    tender_ref_normalised = text()
    pe = fk("tenderscout.ProcuringEntity")
    category = text()
    method = text()
    is_agpo = boolean()
    agpo_group = text()
    published_at = timestamptz()
    clarification_deadline = timestamptz()
    closing_at = timestamptz()
    opening_at = timestamptz()
    bid_validity_days = integer()
    tender_security_text = text()
    tender_security_amount = numeric(18, 2)
    performance_security_text = text()
    envelope_type = text()
    tech_eval_method = text()
    passmark = numeric(5, 2)
    status = text(
        required=True, default="OPEN"
    )  # OPEN, CLOSED, CANCELLED, OPENED, AWARDED
    submission_method = text()  # EGP, PHYSICAL, EMAIL (§13.7)
    method_code = text()  # §9.7; config/methods.yaml
    is_invitation_only = boolean(default=False)
    is_registration_call = boolean(default=False)
    submission_venue = text()
    pre_bid_meeting_at = timestamptz()
    pre_bid_mandatory = boolean()
    site_visit_at = timestamptz()
    site_visit_mandatory = boolean()
    is_software = boolean()
    software_confidence = numeric(4, 3)
    software_subtype = text_array()
    first_seen_at = timestamptz(required=True, now=True)
    last_changed_at = timestamptz()
    content_hash = text()
    # §7.1 additions
    doc_family = text()  # PPRA_IS, PPRA_NONCONSULT, PPRA_RFQ, WB_SPD, ENTITY (FR-071)
    work_type = text()  # FR-074
    nothing_to_build = boolean()
    named_supplier = text()
    reserved_group = text()
    reserved_basis = text()  # FIELD, DE_FACTO, CONFLICT

    class Meta:
        db_table = "tender"
        constraints = [check_in("tender", "method_code", METHOD_CODES)]
        indexes = [
            models.Index(
                fields=["closing_at"],
                condition=models.Q(status="OPEN"),
                name="tender_closing_at_idx",
            ),
            models.Index(
                fields=["tender_ref_normalised"], name="tender_ref_normalised_idx"
            ),
        ]


class TenderSource(Row):
    """Where the tender was seen: one row per portal."""

    tender = fk("tenderscout.Tender", cascade=True)
    portal = text(required=True)
    portal_key = text(required=True)  # e-GP numeric Tender ID, or PPIP ocid
    portal_url = text()
    raw_json = jsonb()  # last captured payload
    first_seen_at = timestamptz(now=True)
    last_seen_at = timestamptz()

    class Meta:
        db_table = "tender_source"
        constraints = [
            check_in("tender_source", "portal", PORTALS),
            unique("tender_source", "portal", "portal_key"),
        ]


class Document(Row):
    tender = fk("tenderscout.Tender", cascade=True)
    portal = text()
    portal_doc_id = text()
    doc_type = (
        text()
    )  # TENDER_DOCUMENT, NOTICE, ADDENDUM, TOR, BOQ, PRICE_SCHEDULE, OTHER
    title = text()
    source_url = text()
    storage_key = text(required=True)
    mime_type = text()
    sha256 = sha256(required=True)
    pages = integer()
    ocr_used = boolean(default=False)
    downloaded_at = timestamptz(now=True)
    superseded_by = fk("tenderscout.Document", db_column="superseded_by")
    # §7.1 additions (FR-071)
    origin = text()  # PE, PPRA_TEMPLATE, EGP_GENERATED
    pack_path = text()
    form_id = text()
    form_title = text()
    template = fk("tenderscout.KnownTemplate")

    class Meta:
        db_table = "document"
        constraints = [
            unique("document", "portal", "portal_doc_id"),
            unique("document", "tender", "sha256"),
        ]


class DocChunk(Row):
    document = fk("tenderscout.Document", cascade=True)
    section = text()
    page_from = integer()
    page_to = integer()
    text = text()
    embedding = embedding()

    class Meta:
        db_table = "doc_chunk"


class TenderLot(Row):
    pk = models.CompositePrimaryKey("tender_id", "lot_no")
    tender = fk("tenderscout.Tender", cascade=True, required=True)
    lot_no = text(required=True)
    title = text(required=True)
    security_kes = numeric(18, 2)
    security_kind = text()  # GUARANTEE, DECLARATION, NONE, UNCLEAR
    security_issuers = text_array()  # BANK, INSURER, ...
    security_channel = (
        text()
    )  # PAPER_ORIGINAL, UPLOAD, DIGITAL_VIA_EGP, UPLOAD_AND_PAPER
    max_lots_awarded = integer()

    class Meta:
        db_table = "tender_lot"


class TenderLink(Row):
    """EOI → RFP, re-advertisements, the same tender on the other portal (§8.6)."""

    pk = models.CompositePrimaryKey("from_tender_id", "to_tender_id")
    from_tender = fk("tenderscout.Tender", required=True, related_name="links_from")
    to_tender = fk("tenderscout.Tender", required=True, related_name="links_to")
    link_type = text()
    confidence = numeric(4, 3)
    confirmed_by = text()  # owner can confirm/reject in Telegram

    class Meta:
        db_table = "tender_link"
        constraints = [check_in("tender_link", "link_type", LINK_TYPES)]


class ProcessingLedger(Row):
    """Read-once rule (§8.4): the fingerprint of what was last evaluated."""

    tender = pk_fk("tenderscout.Tender")
    fingerprint = sha256(required=True)
    first_evaluated_at = timestamptz(required=True)
    last_evaluated_at = timestamptz(required=True)
    evaluations = integer(required=True, default=1)
    last_notified_pack_version = integer()

    class Meta:
        db_table = "processing_ledger"
