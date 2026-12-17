"""Bundles of the 15 real e-GP packs: each pack comes out as it went in, and every file in it is in
the register. The packs are third-party documents and not in Git (tests/documents/test_real_packs)."""

from __future__ import annotations

import pytest

from common.storage import ObjectStore, sha256_hex
from tenderscout.packs import build_bundle
from tests.documents.test_real_packs import PACKS, _pack_folder
from tests.packs.tenders import egp_file, egp_tender, full_zip, portal_zip

pytestmark = [pytest.mark.fr("FR-031"), pytest.mark.django_db]


def test_the_real_packs_come_out_untouched_and_are_listed(store: ObjectStore) -> None:
    folder = _pack_folder()
    tender = egp_tender()
    packs = {}
    for number in PACKS:
        [path] = folder.glob(f"{number}_*.zip")
        packs[path.name] = path.read_bytes()
        egp_file(store, tender, f"attachment-{number}:v1", packs[path.name], path.name)
    bundle = build_bundle(tender.pk, store)

    files = portal_zip(store, bundle)
    assert len(files) == 15
    assert {name.split("_", 1)[1]: data for name, data in files.items()} == packs
    inside = [e for e in bundle.register.entries if e.path is None]
    assert len(inside) == sum(pack["files"] for pack in PACKS.values()) == 649
    html = full_zip(store, bundle)["00_README.html"].decode()
    for data in packs.values():
        assert sha256_hex(data) in html
    assert all(entry.sha256 in html for entry in inside)
