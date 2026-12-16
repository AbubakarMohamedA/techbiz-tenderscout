"""`/staff`, as FR-043 will call it: the text goes in, the reply comes out (§12.3, §14.3).
All profiles are made up."""

from __future__ import annotations

import inspect

import pytest
from django.contrib import admin
from django.db import models

from tenderscout.compliance import staff
from tenderscout.db.models import AuditLog, StaffCommitment, StaffProfile, TenderStaff

pytestmark = [pytest.mark.fr("FR-028"), pytest.mark.django_db]

OWNER = "OWNER"
PM = '/staff PM-1 "Project Manager" bachelors 12 PMP=true PRINCE2=false available=true'


def send(text: str) -> str:
    return staff(text, actor=OWNER)


def profile(code: str = "PM-1") -> StaffProfile:
    return StaffProfile.objects.get(code=code)


def audits() -> list[AuditLog]:
    return list(AuditLog.objects.filter(entity="staff_profile").order_by("id"))


def test_staff_creates_a_profile_with_an_audit_row() -> None:
    reply = send(PM)

    row = profile()
    assert (row.role, row.highest_degree) == ("Project Manager", "bachelors")
    assert row.years_experience == 12
    assert row.certifications == {"PMP": True, "PRINCE2": False}
    assert (row.available, row.active, row.max_concurrent_bids) == (True, True, 3)
    [audit] = audits()
    assert (audit.action, audit.actor) == ("REGISTER_CHANGE", OWNER)
    assert audit.entity_id == str(row.pk)
    assert audit.details["changes"]["code"] == {"old": None, "new": "PM-1"}
    assert audit.details["changes"]["years_experience"] == {"old": None, "new": 12}
    line = "✅ PM-1: Project Manager, Bachelor's, 12 years, PMP ✓, PRINCE2 ✗"
    assert reply == f"{line}\nBefore: no profile"


def test_staff_updates_only_what_is_typed_with_an_audit_row() -> None:
    send(PM)
    StaffProfile.objects.update(max_concurrent_bids=5)
    reply = send("/staff pm-1 13 available=false prince2=true")

    row = profile()
    assert (row.role, row.highest_degree) == ("Project Manager", "bachelors")
    assert (row.years_experience, row.available) == (13, False)
    assert row.certifications == {"PMP": True, "PRINCE2": True}
    assert row.max_concurrent_bids == 5
    assert audits()[-1].details == {
        "changes": {
            "years_experience": {"old": 12, "new": 13},
            "available": {"old": True, "new": False},
            "certifications": {
                "old": {"PMP": True, "PRINCE2": False},
                "new": {"PMP": True, "PRINCE2": True},
            },
        }
    }
    after, before = reply.splitlines()
    assert after.startswith("❌ PM-1:")
    assert after.endswith("not available")
    assert before.startswith("Before: ✅ PM-1:")


def test_the_same_profile_again_writes_no_audit_row() -> None:
    send(PM)
    send(PM)
    assert len(audits()) == 1


def test_a_certification_can_be_taken_back() -> None:
    send(PM)
    send("/staff PM-1 PRINCE2=unknown TOGAF=unknown")
    assert profile().certifications == {"PMP": True}


def test_names_of_two_words_and_curly_quotes_are_accepted() -> None:
    send("/staff ARCH-1 “Solution Architect” Master’s 10 “Cloud architect”=true")
    row = profile("ARCH-1")
    assert (row.role, row.highest_degree) == ("Solution Architect", "masters")
    assert row.certifications == {"Cloud architect": True}


@pytest.mark.parametrize(
    ("typed", "kept"),
    [
        ("bachelor's", "bachelors"),
        ("BACHELOR", "bachelors"),
        ("master", "masters"),
        ("doctorate", "phd"),
        ("diploma", "diploma"),
        ("none", "none"),
    ],
)
def test_degrees_as_people_write_them(typed: str, kept: str) -> None:
    send(f'/staff DEV-1 "Lead Developer" {typed} 7')
    assert profile("DEV-1").highest_degree == kept


def test_staff_alone_lists_the_profiles_and_retired_ones_last() -> None:
    assert "No staff profiles yet" in send("/staff")
    send('/staff DEV-1 "Lead Developer" none 1')
    send('/staff DEV-10 "Software Developer" diploma 4')
    send('/staff DEV-2 "Software Developer" bachelors 5 ISTQB=true')
    send("/staff DEV-1 active=false")
    assert send("/staff@TenderScoutBot").splitlines() == [
        "✅ DEV-2: Software Developer, Bachelor's, 5 years, ISTQB ✓",
        "✅ DEV-10: Software Developer, Diploma, 4 years",
        "❌ DEV-1: Lead Developer, no degree, 1 year, retired",
    ]


def test_one_code_shows_one_profile_and_changes_nothing() -> None:
    send(PM)
    assert send("/staff PM-1") == send("/staff").splitlines()[0]
    assert "PM-9 is not a profile" in send("/staff PM-9")
    assert len(audits()) == 1


def test_a_profile_with_empty_columns_is_listed() -> None:
    StaffProfile.objects.create(code="QA-1", available=None)
    assert send("/staff") == (
        "❓ QA-1: role not recorded, degree not recorded, years not recorded, "
        "availability not recorded"
    )


@pytest.mark.parametrize(
    ("arguments", "problem"),
    [
        ('PM-1 "Project Manager" bachelors', "A new profile needs"),
        ("PM-1 available=false", "A new profile needs"),
        ('PM "Project Manager" bachelors 12', "like PM-1"),
        ('"Project Manager" bachelors 12', "like PM-1"),
        ('PM-1 "Project Manager" "QA Lead" bachelors 12', "one role"),
        ('PM-1 "Project Manager" bachelors masters 12', "one degree"),
        ('PM-1 "Project Manager" bachelors 12 13', "one number of years"),
        ('PM-1 "Project Manager" bachelors 1985', "60 years"),
        ('PM-1 "Project Manager" bachelors 12 PMP=yes', "true, false or unknown"),
        ('PM-1 "Project Manager" bachelors 12 available=unknown', "true or false"),
        ('PM-1 "Project Manager" bachelors 12 PMP=true pmp=false', "twice"),
        ("PM-1 available=true available=false", "twice"),
        ('PM-1 "Project Manager" bachelors 12 PMP', "I do not understand PMP"),
        ('PM-1 "Project Manager bachelors 12', "quotes"),
        ('PM-1 "" bachelors 12', "job"),
        # No names, contacts, numbers or files.
        ('PM-1 "Jane Example" bachelors 12', "never a name"),
        ('PM-1 "Project Manager" bachelors 12 name=Jane', "true, false or unknown"),
        ('PM-1 "Manager a@example.invalid" bachelors 12', "no contact details"),
        ('PM-1 "Project Manager 0700 000 000" bachelors 12', "no contact details"),
        ('PM-1 "Project Manager" bachelors 12 "PMP 1234567"=true', "no contact"),
        ('PM-1 "Project Manager" bachelors 12 cv.pdf', "I do not understand cv.pdf"),
        ('PM-1 "Manager ' + "x" * 60 + '" bachelors 12', "60 characters"),
        ('PM-1 "Project Manager" bachelors 12 ' + "x" * 41 + "=true", "40 characters"),
    ],
)
def test_a_command_that_is_not_clear_changes_nothing(
    arguments: str, problem: str
) -> None:
    reply = send(f"/staff {arguments}")
    assert problem in reply
    assert PM in reply  # how to write it
    assert not StaffProfile.objects.exists()
    assert not audits()


def test_a_text_that_is_not_the_command_is_refused() -> None:
    with pytest.raises(ValueError, match="/staff"):
        send("/staffPM-1 available=false")


def test_no_field_for_names_ids_or_files_exists() -> None:
    columns = {
        model: {f.name for f in model._meta.concrete_fields}
        for model in (StaffProfile, StaffCommitment, TenderStaff)
    }
    assert columns == {
        StaffProfile: {
            "id", "code", "role", "highest_degree", "years_experience", "certifications",
            "available", "max_concurrent_bids", "active", "updated_at",
        },
        StaffCommitment: {
            "id", "staff", "project", "full_time", "start_date", "end_date",
        },
        TenderStaff: {"tender", "staff", "proposed_role", "confirmed_by"},
    }  # fmt: skip
    files = (models.FileField, models.BinaryField)
    for model in columns:
        assert not [f for f in model._meta.get_fields() if isinstance(f, files)]
        assert not admin.site.is_registered(model)
    assert list(inspect.signature(staff).parameters) == ["text", "actor"]
