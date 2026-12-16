"""What Claude is asked about a candidate (§9.2), and the form of its answer."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from tenderscout.classify.subject import load_tenders
from tenderscout.llm.kinds import TaskKind, register

KIND = "CLASSIFY"
REGISTRATION_CALL = "REGISTRATION_CALL"

# §9.3. REGISTRATION_CALL is not Claude's to give: the category gate finds those calls.
SubType = Literal[
    "CUSTOM_DEVELOPMENT", "WEB_PORTAL", "MOBILE_APP", "ERP", "REVENUE_COLLECTION",
    "HMIS_HEALTH", "EDUCATION_LMS", "DOCUMENT_MANAGEMENT", "INTEGRATION_API",
    "DATA_ANALYTICS_BI", "AI_ML", "CYBERSECURITY", "HOSTING_CLOUD",
    "LICENSING_SUBSCRIPTION", "SUPPORT_MAINTENANCE", "SYSTEM_AUDIT_CONSULTANCY", "GIS",
    "PAYMENTS_FINTECH", "OTHER_SOFTWARE",
]  # fmt: skip

SYSTEM = """\
You classify Kenyan public tenders: is this tender for software?

Software means work where the supplier designs, develops, customises, implements, integrates, \
hosts, licenses, supports or maintains software, systems, apps, portals, databases or digital \
platforms. Supplying software or licences counts, even when there is nothing to build. So does \
advising on, testing or auditing such systems.

Not software: pure hardware supply, printing, cabling or furniture, unless software \
implementation is a main deliverable. "Supply, installation and commissioning" of a system \
counts only if the system is software-based (ERP, HMIS, revenue collection, CCTV analytics \
software), not if it is a physical system (water, solar, metering, public address).

Judge by the work itself. The procurement category is the portal's and is often misleading.

A supplier registration call invites firms to register or prequalify for later tenders. It is \
software if one of its categories is ICT software, systems, ICT consultancy, web or mobile \
development, or ICT support. If the categories are not shown, answer with confidence 0.5."""

QUESTION = (
    "Classify this tender. `confidence` is how likely it is that the tender is for "
    "software: near 1 when you are sure that it is, near 0 when you are sure that it is "
    "not, about 0.5 when the text does not settle it. `subtypes` are the kinds of software "
    "work, most important first, and empty when it is not software. `reason` is one short "
    "sentence."
)


class Classification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_software: bool
    confidence: float = Field(ge=0, le=1)
    subtypes: list[SubType]
    reason: str


register(
    TaskKind(
        name=KIND,
        model="classify",
        system=SYSTEM,
        instruction=lambda _params: QUESTION,
        schema=Classification,
        load=load_tenders,
    )
)
