"""Reading e-GP's answers: the tender list (§4.2.1) and the tender notice (§4.2.3).

The API is internal and can change without notice (§4). An answer that cannot be read at all is a
stop condition (§6.2.1). A list row or a notice date that cannot be read is named in `drift`, so
the run goes on and the owner is told; a tender is never dropped for a missing date.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, NamedTuple

from pydantic import BeforeValidator, ConfigDict, Field, TypeAdapter, ValidationError

from tenderscout.portals.base import PortalStop, StopReason
from tenderscout.portals.shapes import Model, local_time, nairobi, place
from tenderscout.portals.types import TenderStub

PORTAL = "EGP"
TEN_TAB = "/api/xcommon/get-ten-tab-tender-details"
TYPES = "/api/xcommon/get-master-procurementtype"
DETAILS = "/api/tender/get-tender-details"
LIST_TIME = "%d/%m/%Y %H:%M:%S"
NOTICE_TIME = "%Y-%m-%dT%H:%M:%S"
SHOWN_TIME = "%d/%m/%Y %H:%M"  # on the notice page itself
EMPTY = ("", "-")  # how e-GP writes "nothing"

# Fields of a notice that can name a person (§3.2): never kept.
PEOPLE = frozenset({"contactPerson", "contactPersonUserId", "HOPList"})


def without_people(record: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in record.items() if k not in PEOPLE}


def _or_none(value: object) -> object:
    return None if isinstance(value, str) and value.strip() in EMPTY else value


class _Model(Model):
    model_config = ConfigDict(str_strip_whitespace=True)


ListTime = Annotated[datetime | None, local_time(LIST_TIME), BeforeValidator(_or_none)]


# --- the list -----------------------------------------------------------------------------------
class _Row(_Model):
    tenderdetailid: int
    tendertitle: str
    tenderrefno: str | None
    procuringEntity: str
    procurementCategory: str | None
    procurementMethod: str | None
    bidsubmissionstartdate: ListTime
    bidsubmissionenddate: ListTime


class _List(_Model):
    totalCount: int  # of the tab that was asked for
    tenderDetails: list[dict[str, Any]]


class _ListAnswer(_Model):
    respData: _List


@dataclass(frozen=True)
class ListPage:
    total: int
    stubs: tuple[TenderStub, ...]
    drift: tuple[str, ...]  # e.g. "tenderDetails[3].bidsubmissionenddate: value_error"


class _Type(_Model):
    procurementTypeId: int
    procurementType: str


_TYPES = TypeAdapter(Annotated[list[_Type], Field(min_length=1)])


def parse_categories(body: object) -> dict[str, int]:
    """The portal's lookup of procurement categories: name → ID. The list gives names only."""
    try:
        types = _TYPES.validate_python(body)
    except ValidationError as exc:
        raise changed(TYPES, place(exc)) from None
    return {_name(t.procurementType): t.procurementTypeId for t in types}


def _name(category: str) -> str:
    return " ".join(category.split()).casefold()


def parse_list(body: object, category_ids: Mapping[str, int] | None = None) -> ListPage:
    """One page of a tab. Raises PortalStop when the answer's shape changed. `category_ids` is
    what `parse_categories` gave; a row whose category is not in it is kept, and named."""
    try:
        found = _ListAnswer.model_validate(body).respData
    except ValidationError as exc:
        raise changed(TEN_TAB, place(exc)) from None
    stubs: list[TenderStub] = []
    drift: list[str] = []
    for index, record in enumerate(found.tenderDetails):
        try:
            row = _Row.model_validate(record)
        except ValidationError as exc:
            drift.append(place(exc, f"tenderDetails[{index}]"))
            continue
        category_id = None
        if category_ids is not None and row.procurementCategory:
            category_id = category_ids.get(_name(row.procurementCategory))
            if category_id is None:
                where = f"tenderDetails[{index}].procurementCategory"
                drift.append(f"{where}: not in the portal's lookup")
        stubs.append(_stub(row, record, category_id))
    if drift and not stubs:
        raise changed(TEN_TAB, drift[0])
    return ListPage(found.totalCount, tuple(stubs), tuple(drift))


def _stub(row: _Row, record: dict[str, Any], category_id: int | None) -> TenderStub:
    return TenderStub(
        portal=PORTAL,
        portal_key=str(row.tenderdetailid),
        title=row.tendertitle,
        tender_ref=row.tenderrefno,
        pe_name=row.procuringEntity,
        pe_portal_id=None,
        category_id=category_id,
        category=row.procurementCategory,
        method=row.procurementMethod,
        published_at=None,  # on the notice only
        close_at=row.bidsubmissionenddate,
        terminated=False,
        documents=(),  # links to click, not addresses
        raw={"list": record},
        opens_at=row.bidsubmissionstartdate,
    )


# --- the notice ---------------------------------------------------------------------------------
class Notice(_Model):
    """The fields of §4.2.3. None: the notice says nothing."""

    title: str = Field(alias="tenderTitle")
    pe_name: str = Field(alias="procuringEntity")
    tender_ref: str | None = Field(None, alias="tenderRefNo")
    description: str | None = Field(None, alias="reqBrief")
    pe_address: str | None = Field(None, alias="procuringEntityAdder")
    category: str | None = Field(None, alias="procurementType")
    category_id: int | None = Field(None, alias="procurementTypeId")
    method: str | None = Field(None, alias="procuringMethod")
    source_of_fund: str | None = Field(None, alias="sourceOfFund")
    opening_level: str | None = Field(None, alias="openingLevelStage")
    reservation: bool | None = Field(None, alias="resGroupApplicable")
    reservation_group: str | None = Field(None, alias="resGroup")
    reservation_categories: list[str] | None = Field(None, alias="resCategory")
    pre_bid_meeting: bool | None = Field(None, alias="preBidMeeting")
    site_visit: bool | None = Field(None, alias="siteVisit")
    bid_validity_days: int | None = Field(None, alias="bidValPeriod")
    bidding_type: str | None = Field(None, alias="biddingTypeName")
    technical_evaluation: str | None = Field(None, alias="tenderTechEvalProcess")
    preference: bool | None = Field(None, alias="isPrefApplicable")
    joint_venture: bool | None = Field(None, alias="isJointVentureApplicable")
    sub_contracting: bool | None = Field(None, alias="isSubContractApplicable")
    bid_evaluation: str | None = Field(None, alias="bidEvaluationType")
    tender_security: bool | None = Field(None, alias="allowedBidSecurity")
    tender_security_amount: str | None = Field(None, alias="bidSecurityAmount")
    performance_security: bool | None = Field(None, alias="isPerformanceSecApplicable")
    performance_security_percent: float | None = Field(
        None, alias="performanceSecPercentage"
    )
    # Key dates
    advertised_at: datetime | None = Field(None, alias="advertisementDate")
    clarification_until: datetime | None = Field(None, alias="preBidClariEndDate")
    submission_from: datetime | None = Field(None, alias="bidSubmissionStartDateTime")
    closing_at: datetime | None = Field(None, alias="bidSubmissionEndDateTime")
    opening_at: datetime | None = Field(None, alias="bidOpeningDateTime")
    pre_bid_at: datetime | None = Field(None, alias="preBidStartDateTime")


KEY_DATES = (
    "advertisementDate",
    "preBidClariEndDate",
    "bidSubmissionStartDateTime",
    "bidSubmissionEndDateTime",
    "bidOpeningDateTime",
)

CLOSING_LABEL = "Tender Submission End Date & Time"
OPENING_LABEL = "Tender Opening Date & Time"
CLARIFICATION_LABEL = "Pre-Bid Clarification End Date & Time"
CATEGORY_LABEL = "Procurement Category"
METHOD_LABEL = "Procurement Method"

# What the page calls the fields of its JSON.
LABELS = {
    "Tender Title": "tenderTitle",
    "Procuring Entity": "procuringEntity",
    "Procuring Entity Physical Address": "procuringEntityAdder",
    CATEGORY_LABEL: "procurementType",
    METHOD_LABEL: "procuringMethod",
    "Source of Fund": "sourceOfFund",
    "Opening Level": "openingLevelStage",
    "Is Reservation Applicable?": "resGroupApplicable",
    "Reservation Group": "resGroup",
    "Pre-Bid Meeting": "preBidMeeting",
    "Site Visit": "siteVisit",
    "Bid Validity Period (In Days)": "bidValPeriod",
    "Bidding Type": "biddingTypeName",
    "Technical Evaluation Process": "tenderTechEvalProcess",
    "Preference": "isPrefApplicable",
    "Is Joint Venture Applicable ?": "isJointVentureApplicable",
    "Sub-Contracting": "isSubContractApplicable",
    "Bid Evaluation": "bidEvaluationType",
    "Performance Security": "isPerformanceSecApplicable",
    "% of Performance Security": "performanceSecPercentage",
    "Tender Advertisement Date and Time": "advertisementDate",
    CLARIFICATION_LABEL: "preBidClariEndDate",
    "Tender Submission Start Date & Time": "bidSubmissionStartDateTime",
    CLOSING_LABEL: "bidSubmissionEndDateTime",
    OPENING_LABEL: "bidOpeningDateTime",
}
_YES_NO = {"Applicable": True, "Yes": True, "Not Applicable": False, "No": False}


class NoticeRead(NamedTuple):
    notice: Notice
    drift: tuple[str, ...]  # e.g. "notice.bidOpeningDateTime: not a date"
    record: dict[str, Any]  # to keep, without people


def parse_notice(body: object) -> NoticeRead:
    """The notice in the page's JSON."""
    record = body.get("respData") if isinstance(body, dict) else None
    if not isinstance(record, dict):
        raise changed(DETAILS, "respData: missing")
    notice, drift = _notice(record, NOTICE_TIME)
    gone = [f"notice.{name}: missing" for name in KEY_DATES if name not in record]
    return NoticeRead(notice, (*drift, *gone), without_people(record))


def parse_shown(shown: Mapping[str, str]) -> NoticeRead:
    """The backup (§6.2.3 step 3): the labels and values the page shows. It leaves empty fields
    out, so a date that is not there is no sign of a change."""
    record = {
        LABELS[label]: _YES_NO.get(value, value)
        for label, value in shown.items()
        if label in LABELS
    }
    return NoticeRead(*_notice(record, SHOWN_TIME), dict(shown))


def _notice(
    record: Mapping[str, Any], date_form: str
) -> tuple[Notice, tuple[str, ...]]:
    values = {k: _or_none(v) for k, v in record.items()}
    drift = []
    for name in (*KEY_DATES, "preBidStartDateTime"):
        value = values.get(name)
        if value is None:
            continue
        try:
            values[name] = nairobi(str(value), date_form)
        except ValueError:
            values[name] = None
            drift.append(f"notice.{name}: not a date")
    try:
        return Notice.model_validate(values), tuple(drift)
    except ValidationError as exc:
        raise changed(DETAILS, place(exc)) from None


def changed(path: str, where: str) -> PortalStop:
    return PortalStop(StopReason.RESPONSE_SHAPE, f"{path}: {where}")
