"""Our evidence: the Compliance Register (status only, §12.3), portfolio and capabilities
(§7, §12.2), staff as pseudonymous role profiles (§11.6), the approved content library (§13.9)
and the requirement pattern library (§5.4.2). No certificates, CVs or names are stored."""

from __future__ import annotations

from django.db import models

from tenderscout.db.choices import LIBRARY_STATUSES, PATTERN_SOURCES, check_in, unique
from tenderscout.db.models._columns import (
    Row,
    boolean,
    date,
    embedding,
    encrypted,
    fk,
    integer,
    jsonb,
    numeric,
    sha256,
    text,
    text_array,
    timestamptz,
)


class ComplianceItem(Row):
    """Status only, no documents (§12.3). Encrypted: everything but the key (ADR 0052)."""

    key = text(
        required=True, primary_key=True
    )  # TAX_COMPLIANCE, ICTA_ACCREDITATION, TURNOVER_AVG_3Y ...
    held = encrypted(boolean())  # null = unknown
    # turnover, years, audited-account years
    number_value = encrypted(numeric(18, 2))
    text_value = encrypted(text())  # e.g. ICTA category and grade, AGPO group
    issued_on = encrypted(date())  # where age matters (CR12)
    valid_until = encrypted(date())
    updated_by = text()
    updated_at = timestamptz(now=True)

    class Meta:
        db_table = "compliance_item"


class PortfolioProject(Row):
    repo_full_name = text()
    name = text()
    client_name = text()
    client_sector = text()  # government, county, NGO, private...
    contract_value_kes = numeric(18, 2)
    start_date = date()
    end_date = date()
    status = text()  # completed, ongoing, maintenance
    description = text()
    modules = text_array()
    tech_stack = text_array()
    has_reference = boolean()  # true/false only; contact details are not stored (§12.1)
    has_completion_cert = boolean()
    live_url = text()
    last_indexed_at = timestamptz()
    embedding = embedding()

    class Meta:
        db_table = "portfolio_project"
        constraints = [unique("portfolio_project", "repo_full_name")]


class PortfolioAsset(Row):
    project = fk("tenderscout.PortfolioProject", cascade=True)
    kind = (
        text()
    )  # SCREENSHOT, COMPLETION_CERT, REFERENCE_LETTER, ARCHITECTURE, USER_MANUAL
    path_in_repo = text()
    storage_key = text()
    caption = text()
    module = text()  # e.g. "Revenue collection", "Dashboard", "Login"
    sha256 = sha256()
    embedding = embedding()

    class Meta:
        db_table = "portfolio_asset"


class Capability(Row):
    """Capability inventory (§12.2)."""

    project = fk("tenderscout.PortfolioProject", cascade=True)
    kind = text()  # FEATURE, INTEGRATION, SECURITY, HOSTING, TECH
    name = text()
    source = text()  # YAML, CODE, README
    evidence_path = text()
    confidence = numeric(4, 3)
    embedding = embedding()

    class Meta:
        db_table = "capability"


class StaffProfile(Row):
    """A pseudonymous role profile, e.g. PM-1; no names, no documents (§11.6, §12.3)."""

    code = text(required=True)
    role = encrypted(text())
    highest_degree = encrypted(text())
    years_experience = encrypted(integer())
    certifications = encrypted(jsonb())  # {"PMP": true, "PRINCE2": false}
    available = encrypted(boolean(), default=True)
    max_concurrent_bids = integer(default=3)
    active = boolean(default=True)
    updated_at = timestamptz(now=True)

    class Meta:
        db_table = "staff_profile"
        constraints = [unique("staff_profile", "code")]


class StaffCommitment(Row):
    staff = fk("tenderscout.StaffProfile")
    project = encrypted(text())
    full_time = encrypted(boolean())
    start_date = encrypted(date())
    end_date = encrypted(date())

    class Meta:
        db_table = "staff_commitment"


class TenderStaff(Row):
    """Who is proposed on a PURSUE tender."""

    pk = models.CompositePrimaryKey("tender_id", "staff_id")
    tender = fk("tenderscout.Tender", required=True)
    staff = fk("tenderscout.StaffProfile", required=True)
    proposed_role = text()
    confirmed_by = text()

    class Meta:
        db_table = "tender_staff"


class LibrarySection(Row):
    """Approved, reusable bid text (§13.9)."""

    topic = text()
    title = text()
    body = text()
    methods = text_array()  # which procurement methods it suits
    version = integer()
    status = text()
    approved_by = text()
    approved_at = timestamptz()
    source_tender = fk("tenderscout.Tender")

    class Meta:
        db_table = "library_section"
        constraints = [check_in("library_section", "status", LIBRARY_STATUSES)]


class RequirementPattern(Row):
    """Known wording of a requirement, matched without Claude in light mode (§5.4.2)."""

    item_key = fk("tenderscout.ComplianceItem", db_column="item_key")
    stage = text()
    method = text()  # optional: method-specific wording
    pattern = text()  # normalised phrase or regular expression
    threshold_extractor = text()  # e.g. how to read "within 6 months"
    source = text()
    times_matched = integer(default=0)
    created_at = timestamptz(now=True)

    class Meta:
        db_table = "requirement_pattern"
        constraints = [check_in("requirement_pattern", "source", PATTERN_SOURCES)]
