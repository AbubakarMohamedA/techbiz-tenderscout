# Security policy

## Reporting a vulnerability

Report suspected vulnerabilities in this service to **security@example.go.ke** (placeholder: the MCDA
replaces it with its security team's address, README §1). Encrypt the report if the MCDA publishes a
key. Include what you found, where (endpoint, version), how to reproduce it, and the `X-Request-ID` of
any request that shows it. Do not include personal data you may have seen; describe it instead.

Do not open a public issue for a vulnerability.

## What happens next

- We acknowledge the report within **2 working days** and tell you who is handling it.
- We assess it, agree a fix date by severity and fix it within the patch times of `S3-SEC-04`
  (Playbook 3S), then tell you when the fix is released.
- Personal-data breaches are handled under the Data Protection Act, 2019 and reported to the ODPC as
  that Act requires (master playbook §4.10).

## Authorised testing only

Only test this service with the MCDA's **written authorisation**, within the scope and times it sets.
Unauthorised access to, or interference with, a computer system is an offence under the Computer Misuse
and Cybercrimes Act, 2018 [CMCA s.18(3)(a), p.20]. Never test against production data; use the test or
UAT environment with synthetic data (`S3-PRV-05`). Do not run denial-of-service or load tests without a
separately agreed window.

## Supported versions

Only the latest release receives security fixes. Dependencies are kept current by Renovate (monthly,
security updates at once) and checked in CI by `pip-audit` and osv-scanner on the hashed lockfiles
(3D §4.7, §6). Django security releases are applied within `S3-SEC-04` times (3D §5.3.11).
