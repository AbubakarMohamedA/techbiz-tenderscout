"""Read every `CREATE TABLE` in docs/blueprint.md, so the tests compare the database with the
blueprint itself rather than with a hand-copied list.

Each column gives its name, its type as PostgreSQL's format_type() prints it, whether it is
NOT NULL (or part of the primary key) and whether it has a DEFAULT.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

BLUEPRINT = Path(__file__).resolve().parents[2] / "docs" / "blueprint.md"
_TABLE_CONSTRAINT_WORDS = {"PRIMARY", "UNIQUE", "CHECK", "FOREIGN", "CONSTRAINT"}
_TYPE = re.compile(r"^(\w+(?:\(\d+(?:,\d+)?\))?(?:\[\])?)", re.IGNORECASE)
_PG_TYPES = {
    "text": "text",
    "bigint": "bigint",
    "bigserial": "bigint",
    "int": "integer",
    "smallint": "smallint",
    "timestamptz": "timestamp with time zone",
    "date": "date",
    "boolean": "boolean",
    "jsonb": "jsonb",
}


@dataclass(frozen=True)
class Column:
    name: str
    pg_type: str
    not_null: bool
    has_default: bool


@dataclass
class Table:
    name: str
    columns: dict[str, Column] = field(default_factory=dict)
    primary_key: tuple[str, ...] = ()


def pg_type(sql_type: str) -> str:
    """The blueprint's spelling of a type, as format_type() prints it."""
    t = sql_type.lower()
    if t.endswith("[]"):
        return pg_type(t[:-2]) + "[]"
    if t.startswith("char("):
        return "character" + t[4:]
    if t.startswith(("numeric(", "vector(")):
        return t
    return _PG_TYPES[t]


def _split_top_level(body: str) -> list[str]:
    items: list[str] = []
    current: list[str] = []
    depth = 0
    for ch in body:
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            items.append("".join(current))
            current = []
        else:
            current.append(ch)
    items.append("".join(current))
    return [" ".join(i.split()) for i in items if i.strip()]


def _parse_table(name: str, body: str) -> Table:
    table = Table(name)
    for item in _split_top_level(body):
        first = item.split()[0]
        if first.upper() in _TABLE_CONSTRAINT_WORDS:
            pk = re.match(r"PRIMARY KEY \((.*)\)", item)
            if pk:
                table.primary_key = tuple(c.strip() for c in pk.group(1).split(","))
            continue
        rest = item[len(first) :].strip()
        type_match = _TYPE.match(rest)
        assert type_match, f"{name}.{first}: no type in {item!r}"
        upper = rest.upper()
        if "PRIMARY KEY" in upper:
            table.primary_key = (first,)
        table.columns[first] = Column(
            name=first,
            pg_type=pg_type(type_match.group(1).replace(" ", "")),
            not_null="NOT NULL" in upper or "PRIMARY KEY" in upper,
            has_default="DEFAULT" in upper or type_match.group(1) == "bigserial",
        )
    for col in table.primary_key:
        table.columns[col] = Column(
            col, table.columns[col].pg_type, True, table.columns[col].has_default
        )
    return table


@cache
def blueprint_tables() -> dict[str, Table]:
    """Every table created in the blueprint's SQL blocks, by name."""
    text = BLUEPRINT.read_text(encoding="utf-8")
    tables: dict[str, Table] = {}
    for block in re.findall(r"```sql\n(.*?)```", text, re.DOTALL):
        sql = "\n".join(line.split("--", 1)[0] for line in block.splitlines())
        for name, body in re.findall(
            r"CREATE TABLE (\w+) \((.*?)\n\);", sql, re.DOTALL
        ):
            assert name not in tables, f"{name} is created twice in the blueprint"
            tables[name] = _parse_table(name, body)
    return tables


# §16 wants these encrypted by the application (FR-048, ADR 0052): `text` in PostgreSQL, whatever
# type §7 gives them, and without a DEFAULT, which the database could only write in plain text.
ENCRYPTED: dict[str, set[str]] = {
    "compliance_item": {
        "held", "number_value", "text_value", "issued_on", "valid_until",
    },
    "staff_profile": {
        "role", "highest_degree", "years_experience", "certifications", "available",
    },
    "staff_commitment": {"project", "full_time", "start_date", "end_date"},
    "pe_registration": {
        "category", "status", "applied_at", "valid_from", "valid_to", "notes",
    },
    "eligibility_assessment": {"summary"},
    "requirement_match": {"status", "explanation"},
    "tender_score": {"breakdown"},
}  # fmt: skip


# §7.1 "Columns added to existing tables" (a Markdown table, not SQL). Types: text unless the
# blueprint names one; document.template_id points at known_template(id) (ADR 0007).
ADDED_COLUMNS: dict[str, dict[str, str]] = {
    "tender": {
        "doc_family": "text",
        "work_type": "text",
        "nothing_to_build": "boolean",
        "named_supplier": "text",
        "reserved_group": "text",
        "reserved_basis": "text",
    },
    "document": {
        "origin": "text",
        "pack_path": "text",
        "form_id": "text",
        "form_title": "text",
        "template_id": "bigint",
    },
    "tender_score": {
        "score_role": "text",
        "at_risk_criteria": "integer",
        "pass_basis": "text",
    },
}
