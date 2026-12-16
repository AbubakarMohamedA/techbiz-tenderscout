"""Every model of the bot: the tables of blueprint §7, §7.1 and those defined next to their
features (§5.4, §8.4, §8.6, §9.6, §11.9, §12.2, §13.9, §15.10), with the blueprint's table,
column and constraint names (ADR 0007), plus the user model.

The user model is defined here, in tenderscout.db.models itself (FR-001). A custom user model is
set from the start because Django cannot switch to one later without rebuilding the
authentication tables. It adds nothing yet: roles (§2.3) and organisation login (§16, SSO) are
later FRs.
"""

from django.contrib.auth.models import AbstractUser

from tenderscout.db.models.assessment import (
    EligibilityAssessment,
    MethodChecklistItem,
    MethodChecklistVersion,
    RequirementMatch,
    TenderChecklistDiff,
    TenderDecision,
    TenderScore,
)
from tenderscout.db.models.catalogue import CatalogueItem, CatalogueVersion
from tenderscout.db.models.entities import PeRegistration, PeRegistrationInfo, PeWebsite
from tenderscout.db.models.evidence import (
    Capability,
    ComplianceItem,
    LibrarySection,
    PortfolioAsset,
    PortfolioProject,
    RequirementPattern,
    StaffCommitment,
    StaffProfile,
    TenderStaff,
)
from tenderscout.db.models.extraction import (
    Citation,
    EvaluationCriterion,
    EvaluationTable,
    KnownTemplate,
    OpenQuestion,
    Requirement,
    SourceCitation,
    TenderEvent,
    TenderFact,
)
from tenderscout.db.models.history import (
    Award,
    Correction,
    OpeningBid,
    OpeningRecord,
    OurBidOutcome,
    TrainingRecord,
)
from tenderscout.db.models.operations import (
    AuditLog,
    CrawlRun,
    LlmTask,
    Notification,
    TenderBundle,
    TenderChannelRef,
)
from tenderscout.db.models.tenders import (
    DocChunk,
    Document,
    ProcessingLedger,
    ProcuringEntity,
    Tender,
    TenderLink,
    TenderLot,
    TenderSource,
)


class User(AbstractUser):
    """A person who signs in to the admin or, from R2, the dashboard."""

    class Meta(AbstractUser.Meta):
        db_table = "app_user"
        swappable = "AUTH_USER_MODEL"


__all__ = [
    "AuditLog", "Award", "Capability", "CatalogueItem", "CatalogueVersion", "Citation",
    "ComplianceItem", "Correction", "CrawlRun", "DocChunk", "Document", "EligibilityAssessment", "EvaluationCriterion",
    "EvaluationTable", "KnownTemplate", "LibrarySection", "LlmTask", "MethodChecklistItem",
    "MethodChecklistVersion",
    "Notification", "OpenQuestion", "OpeningBid", "OpeningRecord", "OurBidOutcome",
    "PeRegistration", "PeRegistrationInfo", "PeWebsite", "PortfolioAsset",
    "PortfolioProject", "ProcessingLedger", "ProcuringEntity", "Requirement",
    "RequirementMatch", "RequirementPattern", "SourceCitation", "StaffCommitment",
    "StaffProfile", "Tender", "TenderBundle", "TenderChannelRef", "TenderChecklistDiff",
    "TenderDecision", "TenderEvent", "TenderFact", "TenderLink", "TenderLot",
    "TenderScore", "TenderSource", "TenderStaff", "TrainingRecord", "User",
]  # fmt: skip
