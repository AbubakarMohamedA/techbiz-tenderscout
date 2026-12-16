"""Tenders between 0.4 and 0.6: listed for the owner, who can promote one (§9.1)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from io import StringIO
from typing import Any

import pytest
from celery import current_app
from django.core.management import CommandError, call_command
from django.utils import timezone
from kombu.exceptions import OperationalError
from redis import Redis

from tenderscout.classify import possible_section, possible_tenders, promote
from tenderscout.classify.decisions import Step, apply_answers, ask
from tenderscout.db.models import AuditLog, Tender
from tenderscout.portals.egp.adapter import EGP_URL
from tenderscout.portals.ppip.adapter import PPIP_URL
from tenderscout.portals.records import store_tender
from tests.classify.claude import answer, answers_by_title
from tests.classify.tenders import egp_stub, recorded, with_brief
from tests.db.factories import make_document
from tests.documents.queued import queued
from tests.llm.fake_client import FakeClaude

pytestmark = [pytest.mark.fr("FR-017"), pytest.mark.django_db]
Run = Callable[[], int]


@pytest.fixture
def possible(ask_claude: Run, fake_llm: FakeClaude) -> Tender:
    """A tender that Claude is not sure about, next to one that is and one that is not."""
    answers_by_title(
        fake_llm,
        {
            "Smart metering system": answer(True, 0.5, reason="may be hardware only"),
            "Payroll system": answer(True, 0.9),
        },
    )
    titles = ("Smart metering system", "Payroll system", "PA system")
    tenders = [recorded(title, n) for n, title in enumerate(titles, 1)]
    for tender in tenders:
        ask(tender.pk)
    ask_claude()
    apply_answers()
    return Tender.objects.get(pk=tenders[0].pk)


# --- the listed test: the list, then /promote -----------------------------------------------------
def test_a_tender_between_04_and_06_is_listed_and_not_processed(
    possible: Tender, redis_client: Redis
) -> None:
    [row] = possible_tenders()
    assert (row.tender_id, row.title) == (possible.pk, "Smart metering system")
    assert (row.confidence, row.reason) == (0.5, "may be hardware only")
    assert row.links == (f"{PPIP_URL}/tenders",)
    text = possible_section()
    assert text.startswith("Possible software tenders, please check")
    for shown in ("Smart metering system", "X/1/2026", "50%", PPIP_URL):
        assert shown in text
    assert f"/promote {possible.pk}" in text
    assert "Payroll" not in text
    assert "PA system" not in text
    assert ask(possible.pk) is Step.NOT_WANTED
    assert queued(redis_client, "process") == queued(redis_client, "crawl") == []


def test_promote_starts_the_full_pipeline(
    possible: Tender, redis_client: Redis
) -> None:
    reply = promote(f"/promote {possible.pk}")

    assert "Smart metering system" in reply
    possible.refresh_from_db()
    assert possible.is_software is True
    assert possible_tenders() == []
    assert ask(possible.pk) is Step.WANTED
    # Its documents are fetched now, not at midnight (tests/portals/test_choice_runs.py).
    assert queued(redis_client, "crawl") == [("crawl.fetch_tender", [possible.pk])]
    row = AuditLog.objects.filter(entity="tender_classification").latest("id")
    assert (row.actor, row.details["by"]) == ("OWNER", "PERSON")
    assert row.details["outcome"] == "SOFTWARE"

    assert "already" in promote(f"/promote {possible.pk}")
    assert len(queued(redis_client, "crawl")) == 1


# --- more ---------------------------------------------------------------------------------------
def test_documents_we_already_have_are_processed_at_once(
    possible: Tender, redis_client: Redis
) -> None:
    document = make_document(possible)
    promote(str(possible.pk))
    assert queued(redis_client, "process") == [("process.document", [document.pk])]


@pytest.mark.parametrize("text", ["", "/promote", "/promote abc", "/promote 1 2"])
def test_a_command_that_is_not_clear_changes_nothing(text: str) -> None:
    assert "/promote <id>" in promote(text)


def test_an_unknown_or_closed_tender_is_not_promoted(
    possible: Tender, redis_client: Redis
) -> None:
    assert "no tender 999999" in promote("/promote 999999")
    assert "no tender" in promote(f"/promote {'9' * 30}")
    yesterday = timezone.now() - timedelta(days=1)
    Tender.objects.filter(pk=possible.pk).update(closing_at=yesterday)
    assert "closed" in promote(f"/promote {possible.pk}")
    possible.refresh_from_db()
    assert possible.is_software is None
    assert possible_tenders() == []
    assert queued(redis_client, "crawl") == []


def test_without_the_job_queue_the_next_main_run_fetches_it(
    possible: Tender, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: Any, **_options: Any) -> None:
        raise OperationalError("no broker")

    monkeypatch.setattr(current_app, "send_task", broken)
    assert "next nightly run" in promote(f"/promote {possible.pk}")
    possible.refresh_from_db()
    assert possible.is_software is True


def test_the_soonest_closing_is_listed_first_and_waiting_ones_are_counted(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    fake_llm.default = answer(True, 0.5)
    for number, days in ((1, 9), (2, 3)):
        closing = timezone.now() + timedelta(days=days)
        ask(recorded(f"System {number}", number, close_at=closing).pk)
    ask_claude()
    apply_answers()
    ask(recorded("System 3", 3).pk)
    text = possible_section()
    assert text.index("System 2") < text.index("System 1")
    assert "System 3" not in text
    assert "1 more" in text  # not classified yet, so nobody takes silence for "none"


def test_an_egp_tender_links_to_its_notice(
    ask_claude: Run, fake_llm: FakeClaude
) -> None:
    fake_llm.default = answer(True, 0.5)
    notice = f"{EGP_URL}/tender/before-view-tender-notice/3/5/ABC"
    for stub in (egp_stub("AN ERP", 3, url=notice), egp_stub("A CRM", 4)):
        tender_id, _ = store_tender(with_brief(stub, stub.title))
        ask(tender_id)
    ask_claude()
    apply_answers()
    links = {row.title: row.links for row in possible_tenders()}
    assert links == {"AN ERP": (notice,), "A CRM": (f"{EGP_URL}/tender",)}


def test_no_possible_tender_is_said_in_words() -> None:
    assert "None" in possible_section()


def test_the_command_lists_and_promotes(possible: Tender, redis_client: Redis) -> None:
    out = StringIO()
    call_command("possible_tenders", "show", stdout=out)
    assert "Smart metering system" in out.getvalue()
    call_command("possible_tenders", "promote", str(possible.pk), stdout=out)
    assert "Smart metering system" in out.getvalue().splitlines()[-1]
    assert queued(redis_client, "crawl")
    with pytest.raises(CommandError):
        call_command("possible_tenders")
