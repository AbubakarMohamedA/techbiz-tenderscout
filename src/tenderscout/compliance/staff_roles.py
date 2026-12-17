"""Whether a profile's role is the one a tender asks for. Tenders name the same job in many ways:
"Solution/Enterprise Architect", "Development Lead", "Quality Assurance/Test Engineer".

A slash or "or" gives alternatives: one is enough. "DevOps & Security Engineer" is both jobs. A role
that is not one of these jobs fits only the same words, so an unusual expert is not taken as held.
"""

from __future__ import annotations

import re

_JOBS = {
    job: re.compile(pattern, re.IGNORECASE)
    for job, pattern in {
        "PROJECT_MANAGER": r"\b(project|programme|program)\W+(manage|lead)|\bteam lead",
        "ARCHITECT": r"\b(solutions?|enterprise|systems?|software|lead|technical)\W+architect",
        "DEVELOPER": r"\b(developers?|programmers?|software engineers?"
        r"|(software |systems? )?development lead)\b",
        "QA": r"\bQA\b|\bquality assurance\b|\btest(er|ing)?\b",
        "DEVOPS": r"\bdevops\b|\binfrastructure\b|\bplatform engineer",
        "SECURITY": r"\b(cyber ?)?security\b",
        "DESIGNER": r"\b(UX|UI)\b",
        "DATABASE": r"\bdatabase\b|\bDBA\b",
        "ANALYST": r"\b(business|systems?) analyst",
        "DATA_MIGRATION": r"\bdata migration\b",
        "INTEGRATION": r"\bintegration (specialist|engineer|expert|lead)",
        "TRAINING": r"\btrain(er|ing)\b|\bchange management\b",
    }.items()
}
_IN_BRACKETS = re.compile(r"\([^)]*\)")
_OR = re.compile(r"/|\bor\b", re.IGNORECASE)


def same_role(ours: str, asked: str) -> bool:
    if _words(ours) == _words(asked):
        return True
    held = jobs_in(ours)
    alternatives = [jobs_in(part) for part in _OR.split(_IN_BRACKETS.sub(" ", asked))]
    return any(jobs and jobs <= held for jobs in alternatives)


def jobs_in(role: str) -> set[str]:
    return {job for job, pattern in _JOBS.items() if pattern.search(role)}


def only_job_in(text: str) -> str | None:
    """The words of the one job that a sentence names; None when it names none, or several."""
    found = [m.group() for p in _JOBS.values() if (m := p.search(text))]
    return found[0] if len(found) == 1 else None


def _words(role: str) -> list[str]:
    return re.findall(r"\w+", role.casefold())
