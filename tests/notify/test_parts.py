"""Attachments over `EMAIL_MAX_MB` go out in several e-mails of one thread (§14.5)."""

from __future__ import annotations

import email.policy
import random

import pytest

from common.storage import ObjectStore
from tenderscout.notify import Sent, send_tender_email
from tests.notify.conftest import Configure
from tests.notify.tenders import (
    FILE_REF,
    REF,
    TITLE,
    Finished,
    attached,
    header,
    html,
    sent,
    unzipped,
)

pytestmark = [pytest.mark.fr("FR-032"), pytest.mark.django_db]
LIMIT = 1_000_000


def noise(size: int, seed: int = 1) -> bytes:
    return b"%PDF" + random.Random(seed).randbytes(size)  # noqa: S311 - not a secret


def sizes() -> list[int]:
    return [len(m.message(policy=email.policy.SMTP).as_bytes()) for m in sent()]


@pytest.fixture
def small(mail_on: Configure) -> None:
    mail_on(max_mb=1)


@pytest.mark.usefixtures("small")
def test_attachments_over_the_limit_are_split_into_parts_of_one_thread(
    store: ObjectStore,
) -> None:
    tender = Finished(store)
    files = {f"Volume {n}.pdf": noise(400_000, n) for n in range(1, 5)}
    for name, data in files.items():
        tender.file(name, data)
    assert send_tender_email(tender.id, store) is Sent.SENT

    first, *others = sent()
    total = len(others) + 1
    assert total == 4
    assert first.subject.startswith("[TenderScout] ")
    assert f"part 1 of {total}" in html(first)
    assert [m.subject for m in others] == [
        f"[TenderScout] Part {n} of {total} — portal documents | {REF} | {TITLE}"
        for n in range(2, total + 1)
    ]
    root = header(first, "Message-ID")
    assert root
    assert header(first, "In-Reply-To") is None
    for message in others:
        assert header(message, "In-Reply-To") == root
        assert header(message, "References") == root
    assert len({header(m, "Message-ID") for m in sent()}) == total
    assert max(sizes()) <= LIMIT

    # The first one has the list and the notice, and every file arrives once, unchanged.
    assert f"requirements_{FILE_REF}.xlsx" in attached(first)
    got: dict[str, bytes] = {}
    for number, message in enumerate(sent(), start=1):
        archive = f"{FILE_REF}_Portal_Documents_{number}of{total}.zip"
        inside = unzipped(attached(message)[archive])
        assert not set(inside) & set(got)
        got |= inside
        for name in inside:
            assert name in html(message)
    assert {name.split("_", 1)[1]: data for name, data in got.items()} == files | {
        "tender-document.pdf": b"%PDF tender-document"
    }


@pytest.mark.usefixtures("small")
def test_one_file_above_the_limit_is_split_into_numbered_zip_parts(
    store: ObjectStore,
) -> None:
    tender = Finished(store)
    big = noise(2_000_000)
    tender.file("Big.pdf", big)
    assert send_tender_email(tender.id, store) is Sent.SENT
    pieces = {
        name: data
        for message in sent()
        for name, data in attached(message).items()
        if ".zip.0" in name
    }
    names = [f"02_Big.pdf.zip.00{n}" for n in range(1, len(pieces) + 1)]
    assert len(names) >= 3
    assert sorted(pieces) == names
    joined = b"".join(pieces[name] for name in names)
    assert unzipped(joined) == {"02_Big.pdf": big}
    assert max(sizes()) <= LIMIT
    assert "7-Zip" in html(sent()[1])


def test_what_fits_goes_in_one_email(store: ObjectStore, mail_on: Configure) -> None:
    tender = Finished(store)
    tender.file("Volume 1.pdf", noise(1_500_000))
    assert send_tender_email(tender.id, store) is Sent.SENT
    [message] = sent()
    assert "part 1 of" not in html(message)
    assert f"{FILE_REF}_Portal_Documents.zip" in attached(message)


@pytest.mark.usefixtures("small")
def test_an_email_stays_under_the_limit_for_many_sizes(store: ObjectStore) -> None:
    tender = Finished(store)
    for number in range(12):
        tender.file(
            f"Ж{number}" * 20 + ".pdf", noise(60_000 * (number % 5 + 1), number)
        )
    assert send_tender_email(tender.id, store) is Sent.SENT
    assert len(sent()) > 1
    assert max(sizes()) <= LIMIT
