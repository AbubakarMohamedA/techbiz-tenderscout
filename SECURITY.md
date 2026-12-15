# Security policy

TenderScout is TechBiz Africa's internal tender bot. It is not offered to the public.

## Reporting a vulnerability

Report suspected vulnerabilities to the security contact at **security@example.invalid**
(placeholder: replace it with the team's real address before go-live). Include what you found,
where (URL, version), how to reproduce it, and the `X-Request-ID` of any request that shows it.
Do not include personal data or secrets you may have seen; describe them instead.

Do not open a public issue for a vulnerability.

## What happens next

- The report is acknowledged within 2 working days.
- It is assessed, fixed by severity and the reporter is told when the fix is released.
- Personal-data breaches are handled under the Kenya Data Protection Act, 2019.

## Authorised testing only

Test only with the owner's written authorisation, never against production data, and never
against e-GP, PPIP or any other third-party portal.

## Supported versions

Only the latest release receives security fixes. Dependencies are pinned with hashes, kept current
by Renovate and checked in CI by `pip-audit` and osv-scanner.
