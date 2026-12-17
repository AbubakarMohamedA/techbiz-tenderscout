"""HTML pages from the templates next to this file. Django escapes every value: they hold the
portals' and the tenders' own words."""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import Any

from django.template import Context, Template

_FOLDER = Path(__file__).with_name("templates")


@cache
def template(name: str) -> Template:
    return Template((_FOLDER / name).read_text(encoding="utf-8"), name=name)


def render(name: str, **values: Any) -> str:
    return str(template(name).render(Context(values)))
