"""`/pack <id>`: the latest draft bid pack and the requirement list (§14.3)."""

from __future__ import annotations

from common.storage import object_store_from_settings
from tenderscout.db.models import Tender, TenderBundle
from tenderscout.notify.subject import about
from tenderscout.packs.names import ref_part
from tenderscout.telegram.messages import File, Message, say


def pack(one: Tender, _: str) -> list[Message]:
    """What the last bundle holds. Drafts come with FR-054; until then it says there is none."""
    bundles = TenderBundle.objects.filter(tender=one)
    bundle = bundles.order_by("-version").first()
    if bundle is None:
        return say(
            f"{about(one)}\nThere is no pack yet: the tender is still processed."
        )
    store, ref = object_store_from_settings(), ref_part(one.tender_ref, one.pk)
    files = []
    if bundle.draft_key:
        name = f"TechBiz_Bid_Draft_{ref}_v{bundle.version}.docx"
        files.append(File(name, store.get(bundle.draft_key)))
        said = "The draft is for review: check it before anything is submitted."
    else:
        said = "No draft bid pack has been written for it."
    if bundle.requirements_xlsx_key:
        data = store.get(bundle.requirements_xlsx_key)
        files.append(File(f"requirements_{ref}.xlsx", data))
    return [Message(f"{about(one)}\nVersion {bundle.version}. {said}", files=files)]
