"""Which staff profiles fit a key-staff requirement: role, degree, years, certification and
availability (§11.1, §12.3). What a gap means for the verdict is decided elsewhere (FR-029)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum

from tenderscout.compliance.staff_command import Degree, name_key
from tenderscout.compliance.staff_roles import same_role
from tenderscout.db.models import StaffProfile

_LEVELS = list(Degree)  # lowest first


class Criterion(StrEnum):
    DEGREE = "DEGREE"
    YEARS = "YEARS"
    CERTIFICATE = "CERTIFICATE"
    AVAILABLE = "AVAILABLE"


@dataclass(frozen=True)
class KeyStaffNeed:
    """What a tender asks of one key position. What it does not ask is left empty."""

    role: str | None = None  # in the tender's words; None: any role
    degree: Degree | None = None
    min_years: int | None = None
    # One certificate of every group: (("PMP", "PRINCE2"), ("TOGAF",)).
    certificates: tuple[tuple[str, ...], ...] = ()
    count: int = 1


@dataclass(frozen=True)
class Gap:
    criterion: Criterion
    asked: str
    has: str | None  # None: not recorded in the profile


@dataclass(frozen=True)
class Fit:
    code: str
    gaps: tuple[Gap, ...]


@dataclass(frozen=True)
class StaffMatch:
    need: KeyStaffNeed
    fits: tuple[Fit, ...]  # the profiles in that role, the best first

    @property
    def suitable(self) -> tuple[str, ...]:
        return tuple(fit.code for fit in self.fits if not fit.gaps)

    @property
    def met(self) -> bool:
        return len(self.suitable) >= self.need.count


def match_key_staff(needs: Iterable[KeyStaffNeed]) -> list[StaffMatch]:
    """One answer per need, in their order. Each need is looked at by itself: the same profile may
    be suitable for two of them."""
    profiles = list(StaffProfile.objects.filter(active=True))
    return [StaffMatch(need, _fits(need, profiles)) for need in needs]


def _fits(need: KeyStaffNeed, profiles: list[StaffProfile]) -> tuple[Fit, ...]:
    in_role = [
        profile
        for profile in profiles
        if need.role is None or same_role(profile.role or "", need.role)
    ]
    fits = [Fit(profile.code, tuple(_gaps(need, profile))) for profile in in_role]
    return tuple(sorted(fits, key=lambda fit: (len(fit.gaps), fit.code)))


def _gaps(need: KeyStaffNeed, profile: StaffProfile) -> Iterator[Gap]:
    degree, years = profile.highest_degree, profile.years_experience
    if need.degree and not (degree and _level(degree) >= _level(need.degree)):
        yield Gap(Criterion.DEGREE, need.degree.value, degree)
    if need.min_years and (years is None or years < need.min_years):
        has = None if years is None else str(years)
        yield Gap(Criterion.YEARS, str(need.min_years), has)
    recorded = {name_key(k): held for k, held in (profile.certifications or {}).items()}
    for group in need.certificates:
        answers = [recorded.get(name_key(name)) for name in group]
        if not any(answers):
            has = None if None in answers else "no"
            yield Gap(Criterion.CERTIFICATE, " or ".join(group), has)
    if not profile.available:
        has = None if profile.available is None else "no"
        yield Gap(Criterion.AVAILABLE, "yes", has)


def _level(degree: str) -> int:
    return _LEVELS.index(Degree(degree))
