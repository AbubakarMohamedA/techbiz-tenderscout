"""The same e-mails over real SMTP, read back from the local catch-all (tools/dev-mail.sh start). Run it
on purpose: .venv/bin/pytest tests/notify/test_mailpit_live.py -m live"""

from __future__ import annotations

import dataclasses
import json
from typing import Any
from urllib.request import urlopen

import pytest

from common.env import load_env_settings
from common.mail import mailers
from common.storage import ObjectStore
from tenderscout.notify import Sent, send_tender_email
from tests.eligibility.asking import PERMIT, TAX
from tests.eligibility.scored import METHODOLOGY
from tests.notify.tenders import FILE_REF, Finished, unzipped
from tests.notify.test_parts import noise
from tests.notify.test_updates import updated
from tests.settings.envfiles import deployed_values

pytestmark = [pytest.mark.fr("FR-032"), pytest.mark.django_db, pytest.mark.live]
API = "http://127.0.0.1:8025/api/v1"


def _get(path: str) -> bytes:
    with urlopen(f"{API}/{path}", timeout=10) as answer:  # noqa: S310 - this machine
        data: bytes = answer.read()
    return data


def _about(tender: Finished) -> list[dict[str, Any]]:
    """The e-mails about this tender, oldest first."""
    found = json.loads(_get("messages?limit=200"))["messages"]
    ids = [m["ID"] for m in found if f"tender-{tender.id}.v" in m["MessageID"]]
    stamp = f".{int(tender.row.first_seen_at.timestamp())}@"
    messages = [json.loads(_get(f"message/{one}")) for one in reversed(ids)]
    return [m for m in messages if stamp in m["MessageID"]]


@pytest.mark.usefixtures("notice_html")
def test_a_split_email_and_its_update_arrive_in_one_thread(
    store: ObjectStore, settings: Any, tmp_path: Any
) -> None:
    """With the mail settings that staging has, and a limit of 5 MB."""
    staging = load_env_settings(deployed_values("staging", tmp_path)).notify
    email = dataclasses.replace(staging.email, max_mb=5)
    notify = dataclasses.replace(staging, email=email)
    settings.TENDERSCOUT_ENV = dataclasses.replace(
        settings.TENDERSCOUT_ENV, notify=notify
    )
    settings.MAILERS = mailers(email)

    tender = Finished(store, TAX, PERMIT)
    tender.scores(tender.criterion(METHODOLOGY, 100), pass_mark=60)
    files = {f"Volume {n}.pdf": noise(2_000_000, n) for n in range(3)}
    for name, data in files.items():
        tender.file(name, data)
    assert send_tender_email(tender.id, store) is Sent.SENT
    updated(tender)
    assert send_tender_email(tender.id, store) is Sent.SENT

    *parts, update = _about(tender)
    assert len(parts) >= 2
    root = parts[0]["MessageID"]
    got: dict[str, bytes] = {}
    for number, message in enumerate([*parts, update], start=1):
        assert message["Size"] <= 5_000_000
        assert [to["Address"] for to in message["To"]] == list(email.alert_emails)
        headers = json.loads(_get(f"message/{message['ID']}/headers"))
        replies = headers.get("In-Reply-To")
        assert replies == (None if number == 1 else [f"<{root}>"])
        for one in message["Attachments"]:
            if one["FileName"].endswith(".zip") and message is not update:
                data = _get(f"message/{message['ID']}/part/{one['PartID']}")
                got |= unzipped(data)
    arrived = {name.split("_", 1)[1]: data for name, data in got.items()}
    assert files.items() <= arrived.items()
    assert update["Subject"].startswith("UPDATED: [TenderScout] ")
    assert [a["FileName"] for a in update["Attachments"]] == [
        f"{FILE_REF}_New_Documents_v2.zip"
    ]
