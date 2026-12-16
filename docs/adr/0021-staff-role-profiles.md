# ADR 0021: Staff role profiles

- Status: Accepted
- Date: 2026-12-16 (FR-028)

## Context

Blueprint §12.3 keeps key staff as pseudonymous profiles, set with `/staff`, and §11.1 matches them
against a tender's key-staff requirements. The table `staff_profile` exists (FR-002). The blueprint
does not say what happens to a part that is not typed, how a person's name is kept out, when two
role titles are the same job, or what shape a requirement has. The extractor (FR-020), the verdict
(FR-029) and the Telegram bot (FR-043) are not built.

## Decision

1. **One function**, `tenderscout.compliance.staff(text, actor=...)`, like `comply()` (ADR 0020).
2. **Only what is typed changes**, unlike `/comply`. Availability changes often, and typing the whole
   profile again each time invites mistakes. `PMP=unknown` takes a certification out. A new profile
   needs role, degree and years. The reply shows the line before and after.
3. **Nothing is deleted.** `active=false` retires a profile, which is then no longer matched.
4. **Degrees** are stored as `none`, `diploma`, `bachelors`, `masters` or `phd`.
5. **No names.** A code is letters, a dash and a number. A role must contain a job word (manager, lead,
   developer ...), so a bare name is refused. E-mail addresses, telephone numbers and runs of 6 digits
   are refused, as in the register.
6. **Same role.** `staff_roles.py` lists 12 jobs with the ways tenders write them. A slash or "or" in
   the tender's title gives alternatives; "DevOps & Security Engineer" needs both jobs. Any other
   title fits only the same words, so an unusual expert is not shown as held by mistake.
7. **The requirement** is a typed `KeyStaffNeed`: role, degree, years, groups of alternative
   certificates, and how many people. `requirement.normalised` has no fixed shape yet, so FR-020 and
   FR-029 fill it in.
8. **The answer** lists the profiles in the role, the best first, with what each lacks. What is not
   recorded in the profile is a gap with `has=None`, so FR-029 can tell "unknown" from "no".
   Somebody who is not available does not count, but is shown.

## Consequences

- **Not encrypted yet.** §16 wants the profiles encrypted. FR-048 has to cover `staff_profile` and its
  old and new values in `audit_log.details`. Enter no real profiles on a server before that.
- A name next to a job word, or one typed as a certification or as the letters of a code, is not
  recognised.
- The subject of a degree, and years in a special field (10 years in IT, of which 6 as project
  manager), are not in the profile, so they are not checked. FR-029 should tell the bid team.
- Each need is looked at by itself, so one profile can be suitable for two positions of a tender.
  FR-029 has to decide whether that is enough.
- The catalogue's own `role` patterns (`catalogue/rules.yaml`) are broader: they only say whether we
  have anybody of that kind.
- `max_concurrent_bids` and commitments cannot be set until FR-064.
