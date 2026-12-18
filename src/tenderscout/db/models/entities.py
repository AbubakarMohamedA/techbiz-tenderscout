"""Supplier registration with procuring entities (§7, §9.5, §11.7) and the entity website
check (§9.6)."""

from __future__ import annotations

from tenderscout.db.choices import REGISTRATION_STATUSES
from tenderscout.db.models._columns import (
    Row,
    boolean,
    date,
    encrypted,
    fk,
    jsonb,
    numeric,
    pk_fk,
    text,
    timestamptz,
)
from tenderscout.db.private import sealed_check


class PeRegistration(Row):
    pe = fk("tenderscout.ProcuringEntity")
    category = encrypted(text())  # e.g. "ICT software development", "ICT consultancy"
    status = encrypted(text(), allowed=REGISTRATION_STATUSES)
    call_tender = fk("tenderscout.Tender")  # the registration call we responded to
    applied_at = encrypted(date())
    valid_from = encrypted(date())  # usually a financial-year period
    valid_to = encrypted(date())
    notes = encrypted(text())
    updated_by = text()
    updated_at = timestamptz(now=True)

    class Meta:
        db_table = "pe_registration"
        constraints = [sealed_check("pe_registration", "status")]


class PeWebsite(Row):
    """The entity's official website, and how we know it is official (§9.6 step 1)."""

    pe = pk_fk("tenderscout.ProcuringEntity")
    domain = text()
    source = text()  # DOCUMENTS, EMAIL_DOMAIN, SEARCH, OWNER
    confirmed_by = text()
    confirmed_at = timestamptz()
    last_checked_at = timestamptz()

    class Meta:
        db_table = "pe_website"


class PeRegistrationInfo(Row):
    """What the entity's website says about registering, with sources (§9.6 step 3)."""

    pe = fk("tenderscout.ProcuringEntity")
    checked_at = timestamptz()
    found = boolean()
    open_now = boolean()
    deadline = date()
    ict_category = text()
    requirements = jsonb()
    fee_stated = boolean()
    fee_amount_kes = numeric(18, 2)
    fee_details = text()  # refundable, payment method, exemptions
    how_to_apply = text()
    validity = text()
    contact = text()
    sources = jsonb()  # [{url, file, page, snippet, read_at}]

    class Meta:
        db_table = "pe_registration_info"
