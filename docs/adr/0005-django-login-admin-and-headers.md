# ADR 0005: Django login and admin, a custom user model, cookie and header settings

- Status: Accepted
- Date: 2026-12-15 (FR-001)

## Context

TenderScout's staff use the Django admin first and a dashboard later (blueprint §2.3, §16; SSO is a
later FR). The kit authenticated citizens with identity-provider tokens and had no sessions. Django
cannot switch to a custom user model once the auth tables exist.

## Decision

1. `django.contrib` auth, sessions, contenttypes, messages, staticfiles and admin are installed. The
   admin is at `/admin/` and needs a staff login; DRF views are staff-only by default (`IsAdminUser`,
   session authentication). Only the health probes are public (`PublicEndpoint` with a reason).
2. Custom user model `tenderscout.User` (`AbstractUser`, table `app_user`) from the first migration;
   roles and SSO come with their FRs.
3. Session and CSRF cookies are `Secure`, `HttpOnly` and `SameSite=Lax`; a session lasts at most 8 hours
   and ends when the browser closes. Only the dev settings switch `Secure` off (plain HTTP on
   127.0.0.1). Production adds HSTS (1 year, subdomains, preload) and the HTTPS redirect.
4. The pre-authentication IP rate limit covers `/admin/` and `/api/` (password guessing included) and
   refuses requests (503) when its cache cannot be reached.
5. Headers: `Content-Security-Policy` `default-src 'self'` with no objects, framing or foreign form
   targets; `X-Frame-Options: DENY`; `nosniff`; COOP `same-origin`. **Referrer-Policy is `same-origin`,
   not the kit's `no-referrer`:** under `no-referrer` browsers send `Origin: null` on form posts and
   Django's CSRF check refuses the admin login. `same-origin` still sends nothing to other sites.

## Consequences

- Staff log in with Django accounts until SSO arrives; the admin works under the CSP without inline
  exceptions.
- Adding a public route needs a `PublicEndpoint` with a reason; the route test fails otherwise.
