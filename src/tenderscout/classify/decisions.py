"""Is this recorded tender for software? Decided by the rules, by Claude or by a person, and kept in
`tender` with an audit row (entity `tender_classification`) that says by whom and why.

| Outcome        | is_software | software_confidence |
|----------------|-------------|---------------------|
| SOFTWARE       | true        | Claude's, if asked  |
| POSSIBLE       | null        | 0.4 to 0.6          |
| NOT_SOFTWARE   | false       | Claude's, if asked  |
| not decided yet| null        | null                |

SOFTWARE is final: the tender's changes must be followed. Anything else is decided again when the
tender's text changes, or our keywords when the rules decided.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from enum import StrEnum
from typing import Any

from django.conf import settings
from django.db import transaction

from tenderscout import audit
from tenderscout.classify.prompt import KIND, REGISTRATION_CALL, Classification
from tenderscout.classify.subject import Subject, subject_of
from tenderscout.db.models import AuditLog, LlmTask, Tender
from tenderscout.llm.queue import Priority, Status, enqueue, unfinished
from tenderscout.portals.gate import Rules, Verdict

ENTITY = "tender_classification"
OPEN = "OPEN"
MAX_REASON = 300


class Outcome(StrEnum):
    SOFTWARE = "SOFTWARE"
    POSSIBLE = "POSSIBLE"
    NOT_SOFTWARE = "NOT_SOFTWARE"


class By(StrEnum):
    RULES = "RULES"
    CLAUDE = "CLAUDE"
    PERSON = "PERSON"


class Step(StrEnum):
    """What happens with the tender now."""

    WANTED = "WANTED"  # software: its documents are fetched
    NOT_WANTED = "NOT_WANTED"
    WAITING = "WAITING"  # Claude was asked
    NEEDS_NOTICE = "NEEDS_NOTICE"  # e-GP: read the notice, record it and ask again


def ask(tender_id: int, *, notice_failed: bool = False) -> Step:
    """Decide, or ask Claude to. `notice_failed`: e-GP's notice was tried and did not open."""
    with transaction.atomic():
        tender = Tender.objects.select_for_update().get(pk=tender_id)
        if tender.is_software:
            return Step.WANTED
        if tender.status != OPEN:
            return Step.NOT_WANTED
        subject = subject_of(tender)
        rules = Rules(settings.TENDERSCOUT_CONFIG.keywords)
        if _stands(tender, subject, rules):
            return Step.NOT_WANTED
        return _judge(tender, subject, rules, notice_failed)


def apply_answers() -> None:
    """Store what Claude has answered for tenders that are not decided yet."""
    answered = LlmTask.objects.filter(
        kind=KIND,
        status=Status.DONE,
        tender__status=OPEN,
        tender__is_software=None,
        tender__software_confidence=None,
    ).order_by("id")
    for task in answered:
        with transaction.atomic():
            tender = Tender.objects.select_for_update().get(pk=task.tender_id or 0)
            subject = subject_of(tender)
            asked = (task.input_ref or {}).get("params", {}).get("text_id")
            if _is_open_question(tender) and asked == subject.text_id:
                _apply(tender, subject, task)


def choose(tender: Tender, *, actor: str, reason: str) -> bool:
    """A person says that this is for us: no classifier overrules it. False if it was so
    already. Call inside a transaction, with the tender locked or new."""
    if tender.is_software:
        return False
    _decide(tender, Outcome.SOFTWARE, By.PERSON, reason, {}, actor=actor)
    return True


def unsettled(tender_ids: Iterable[int]) -> set[int]:
    """Those of the tenders for which Claude's answer is still to come."""
    waiting = unfinished().filter(kind=KIND, tender_id__in=list(tender_ids))
    return {t for t in waiting.values_list("tender_id", flat=True) if t is not None}


def _is_open_question(tender: Tender) -> bool:
    return tender.is_software is None and tender.software_confidence is None


def _stands(tender: Tender, subject: Subject, rules: Rules) -> bool:
    """Whether the last decision was about the same text, and by the same rules."""
    if _is_open_question(tender):
        return False
    rows = AuditLog.objects.filter(entity=ENTITY, entity_id=str(tender.pk))
    last: Any = rows.order_by("-id").values_list("details", flat=True).first()
    if last is None or last.get("text_id") != subject.text_id:
        return False
    return bool(last["by"] != By.RULES or last["rules"] == rules.version)


def _judge(tender: Tender, subject: Subject, rules: Rules, notice_failed: bool) -> Step:
    judged = rules.by_words(subject.text)
    likely = judged.verdict is Verdict.KEEP or bool(tender.is_registration_call)
    open_question = likely or judged.verdict is Verdict.UNCLEAR
    incomplete = open_question and subject.lacks_notice
    if incomplete and not notice_failed:
        return Step.NEEDS_NOTICE
    if likely:
        return _ask_claude(tender, subject)
    if not incomplete:  # otherwise it stays undecided, so tomorrow it is tried again
        details = {"text_id": subject.text_id, "rules": rules.version}
        _decide(tender, Outcome.NOT_SOFTWARE, By.RULES, judged.reason, details)
    return Step.NOT_WANTED


def _ask_claude(tender: Tender, subject: Subject) -> Step:
    params = {"text_id": subject.text_id}
    task, *_ = enqueue(
        KIND,
        priority=Priority.NIGHTLY,
        tender_id=tender.pk,
        chunks=[tender.pk],
        params=params,
    )
    if task.status == Status.DONE:
        return _apply(tender, subject, task)
    tender.is_software = tender.software_confidence = None
    tender.save(update_fields=["is_software", "software_confidence"])
    return Step.WAITING


def _apply(tender: Tender, subject: Subject, task: LlmTask) -> Step:
    answer = Classification.model_validate(task.output)
    outcome = _outcome(answer)
    tender.software_confidence = Decimal(str(round(answer.confidence, 3)))
    details = {
        "text_id": subject.text_id,
        "task_id": task.pk,
        "confidence": answer.confidence,
    }
    reason = " ".join(answer.reason.split())[:MAX_REASON]
    _decide(tender, outcome, By.CLAUDE, reason, details, subtypes=answer.subtypes)
    return Step.WANTED if outcome is Outcome.SOFTWARE else Step.NOT_WANTED


def _outcome(answer: Classification) -> Outcome:
    """§9.1 step 2. An uncertain "no" is as possible as an uncertain "yes"."""
    limits = settings.TENDERSCOUT_CONFIG.settings.classifier
    if answer.confidence >= limits.accept_confidence:
        return Outcome.SOFTWARE if answer.is_software else Outcome.NOT_SOFTWARE
    if answer.confidence >= limits.possible_min_confidence:
        return Outcome.POSSIBLE
    return Outcome.NOT_SOFTWARE


def _decide(  # noqa: PLR0913  (the parts of one decision)
    tender: Tender,
    outcome: Outcome,
    by: By,
    reason: str,
    details: dict[str, Any],
    *,
    subtypes: Iterable[str] = (),
    actor: str = audit.SYSTEM,
) -> None:
    tender.is_software = {
        Outcome.SOFTWARE: True,
        Outcome.POSSIBLE: None,
        Outcome.NOT_SOFTWARE: False,
    }[outcome]
    if by is By.RULES:
        tender.software_confidence = None
    if by is By.CLAUDE:
        call = [REGISTRATION_CALL] if tender.is_registration_call else []
        tender.software_subtype = [*call, *dict.fromkeys(subtypes)] or None
    tender.save(
        update_fields=["is_software", "software_confidence", "software_subtype"]
    )
    audit.record(
        audit.Action.DECISION,
        actor=actor,
        entity=ENTITY,
        entity_id=tender.pk,
        tender_id=tender.pk,
        details={"outcome": outcome.value, "by": by.value, "reason": reason, **details},
    )
