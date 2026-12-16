"""`manage.py approve_template`: record a person's review of a template file (FR-071, README §3)."""

from __future__ import annotations

import json
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management import BaseCommand, CommandError

from tenderscout.db.models import Document
from tenderscout.documents.errors import DocumentError
from tenderscout.documents.templates import approve_template


class Command(BaseCommand):
    help = (
        "Approve a stored file as a known template, so that its copies need no reading."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("document_id", type=int)
        parser.add_argument("--name", required=True)
        parser.add_argument("--reviewed-by", required=True, help="the reviewer's role")
        parser.add_argument("--family", help="for example PPRA_IS")
        parser.add_argument("--result", help="JSON file: requirements and form fields")

    def handle(self, *args: Any, **options: Any) -> None:
        document = Document.objects.filter(pk=options["document_id"]).first()
        if document is None:
            raise CommandError(f"no document {options['document_id']}")
        try:
            template = approve_template(
                document,
                name=options["name"],
                reviewed_by=options["reviewed_by"],
                doc_family=options["family"],
                result=_result(options["result"]),
            )
        except (DocumentError, ValueError, OSError) as error:
            raise CommandError(str(error)) from error
        copies = Document.objects.filter(template=template).count()
        self.stdout.write(f"{template.name}: approved, {copies} stored file(s) linked")


def _result(file: str | None) -> dict[str, Any]:
    if file is None:
        return {}
    result = json.loads(Path(file).read_text(encoding="utf-8"))
    if not isinstance(result, dict):
        raise ValueError("the result must be a JSON object")
    return result
