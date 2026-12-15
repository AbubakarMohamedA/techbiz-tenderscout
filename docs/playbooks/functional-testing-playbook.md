# Playbook: functional testing (unit, smoke, browser)

Written for YBIC Challenge (November 2026) so other projects can do the same. It follows the format of the sibling repos'
playbooks (`mmg-musabaqah/docs/playbooks/`). The example stack is Next.js 16 (App Router), React 19, zod 4, Vitest 5,
Playwright 1.65 using the system Chrome, and axe-core. Files in this repo that show it in practice: `vitest.config.mts`,
`src/**/*.test.ts`, `playwright.config.ts`, `e2e/journeys.spec.ts`, `e2e/layout-matrix.spec.ts`, `e2e/smoke.spec.ts`.

## 1. What each layer is for

| Layer | Question it answers | Runs against | Speed | Command |
|---|---|---|---|---|
| **Unit** | Does each rule, parser and security helper do what it should, edge cases included? | Functions in Node; no server or browser | seconds | `npm test` |
| **Smoke** | Is this build or deployment up, and are its security gates switched on? | A running server, over HTTP; no browser | ~15 s | `npm run smoke` |
| **Browser (E2E)** | Can a real user finish each journey, accessibly, on every screen width? | A production build, in real Chrome | minutes | `npm run e2e` |

You need all three because each one catches mistakes the others miss:
- Unit tests prove the logic is right, but not that it is wired into a route.
- Smoke tests prove the gates are switched on in the running build (headers, CSP, origin checks, bot checks). They are
  cheap enough to run after every deployment.
- Browser tests prove the journeys work from start to finish. They are slow, so keep them few and make them count.

Ground rules:
- **Never weaken a test to make it pass.** First decide whether the code or the test is wrong, then say which in the commit.
- **Every run starts from known data.** A test suite that passes once and then fails is broken, even if the code is fine
  (see §5, pitfall 1).
- **Test what a real attacker or user would send**, not what is convenient to call. Smoke tests use raw HTTP with forged
  headers; browser tests click through the real UI.
- **No real personal data or secrets in tests.** Use synthetic seeds and the provider's public test keys (e.g. Turnstile's
  `1x000…AA` keys, which always pass).

## 2. Unit tests (Vitest)

**What to cover, in order of value**
1. Pure domain rules: validation, status transitions and who may make them, scoring, normalisation (IDs, phone numbers,
   references).
2. Security helpers: cookie sealing (tamper → rejected), origin check, rate limiter, CSV formula-injection escaping, PDF
   byte inspection, honeypot and fill-time checks.
3. Mapping between the backend's data and the app's types (here the mock adapter, `mock.test.ts`), so that swapping the
   real backend in is safe.
4. Public-facing projections, e.g. `toPublicStatus`: assert that personal data is **not** returned.

**Setup**
- Use `environment: 'node'` for server code. Point the path alias (`@/`) at `src`, and stub `server-only` with an empty
  module so server files can be imported in tests (`tests/server-only-stub.ts`).
- Keep each test next to its code (`foo.ts` → `foo.test.ts`), and include the tests folder in `test.include`.
- Make tests deterministic: seed random generators (`mulberry32(seed)`) and pass in `now`, never read the real clock.
- Unit tests belong in the main CI gate (`npm run ci`).

## 3. Smoke tests (Playwright `request` fixture: HTTP only)

Put them in the same Playwright project as the browser tests and tag them, so that they **also run inside `npm run e2e`**
(and so in CI) and can be run on their own:

```jsonc
// package.json
"smoke": "playwright test --grep @smoke"
```

```ts
test.describe('smoke', { tag: '@smoke' }, () => { /* … */ })
```

**Checklist (copy it and adapt the paths)**

| Check | How | Expect |
|---|---|---|
| Every public page loads | `request.get(path, { maxRedirects: 0 })` | 200, `text/html`, contains `</html>`, no "Application error" |
| Static security headers | read `res.headers()` | HSTS, `nosniff`, `X-Frame-Options: DENY`, Referrer-Policy, COOP, CORP, Permissions-Policy; **no** `x-powered-by` |
| CSP | parse the header | nonce plus `'strict-dynamic'`, `frame-ancestors 'none'`, `object-src 'none'`, `base-uri 'none'`, **no** `unsafe-eval` in production |
| Fresh nonce per request | fetch twice | the two nonces differ |
| Protected pages | GET with no cookie | 3xx to the login page; login page has `no-store` and `noindex` |
| Protected APIs | GET with no session | 401 |
| Unknown page | GET a path that doesn't exist | 404 |
| Public API caching | GET | `Cache-Control: no-store` |
| CSRF / origin | POST with no `Origin`, a foreign `Origin`, and `Sec-Fetch-Site: cross-site` | 403 each time |
| Bot gate | POST with the honeypot field filled | 400 |
| Strict schema | POST with an extra key | 400 |
| Content type | POST form-encoded data to a JSON endpoint | 415 |
| Size cap | POST a body over the endpoint's limit | 413 |
| Session-bound writes | POST/PUT without the sealed cookie | 401 |

**Rules**
- **Never write data.** Every request must be rejected or be read-only, so the test is safe to point at production.
- **Respect rate limits.** Requests turned away by the origin check use up no quota. Keep the rest to a handful per bucket.
- **Allow a deployed target.** If `SMOKE_BASE_URL` is set, use it as `baseURL` and turn off `webServer`:
  `SMOKE_BASE_URL=https://staging.example npm run smoke` after every deployment.

## 4. Browser tests (Playwright + axe)

**Configuration that held up** (`playwright.config.ts`)
- Run against a **production build** (`npm run build && next start`) with the mock backend and test keys, not `next dev`.
  The dev server's CSP and timings differ from production.
- Use `channel: 'chrome'` (system Chrome; CI runners have it) to skip the browser download. Use `workers: 1` and
  `fullyParallel: false` when the journeys share one data store.
- Keep `trace: 'retain-on-failure'` and `screenshot: 'only-on-failure'`, and upload `playwright-report/` and `test-results/`
  as CI artifacts with `if: always()`.
- Give the server everything it needs through `webServer.env`: a session secret for tests only, the test keys, the
  `APP_ORIGIN`, a lower bot fill-time, and any flag that allows the mock in production.
- **Reset the data before every run** (see §5, pitfall 1).

**What to write**
1. One test per **user journey**, from start to finish: an applicant goes from start to submission to a reference number
   to a status check; staff sign in, review and record a decision; an approver signs off (four-eyes); an admin works the
   audit log and the reconsideration queue.
2. **An accessibility check on every screen a journey passes through**: `AxeBuilder` with tags
   `wcag2a, wcag2aa, wcag21aa`. Exclude third-party iframes, and toasts while they fade in.
3. **A layout matrix**: every page at 320, 390, 768, 1024, 1180, 1440 and 1920 px. Assert that the page doesn't scroll
   sideways, nothing is cut off, and the page is not an error page or a loading skeleton (otherwise the test passes
   without really checking anything).
4. Find elements by **role and label** (`getByRole`, `getByLabel`), never by CSS classes. That also checks the
   accessible names.
5. Before clicking a button guarded by a CAPTCHA, wait for it to be enabled (`turnstileReady`), never use a fixed sleep.

## 4b. Live run against the real backend (when the backend team shares a URL)

The mock proves the portal; a live run proves the **connection**. Two suites, both opt-in (they never run in CI):

| Suite | What it calls | Command | Test IDs |
|---|---|---|---|
| API contract | every port method through the real HTTP adapter (zod-parsed), plus direct permission probes | `LIVE_BACKEND_URL=… npm run test:live` | FT-API-nn |
| Browser journeys | the portal in Chrome with `BACKEND_MODE=http` | `LIVE_BACKEND_URL=… npm run e2e:live` | FT-UI-nn |

Files: `tests/live/` (support + contract), `e2e-live/`, `vitest.live.config.mts`, `playwright.live.config.ts`; the report
builder `scripts/functional-report/` turns one run's evidence folder into a PDF (`docs/testing/`).

Rules that held up (YBIC, 2026-11-25):
- **Three results, not two.** PASS, FAIL, and **BLOCKED** when something the backend should do (a queued job, a scheduler)
  never happens within the wait. Wait on the condition with a deadline, then `ctx.skip('BLOCKED: …')` / `test.skip(…)`;
  never let a missing prerequisite cascade into twenty unrelated failures.
- **E-mail delivery needs a real inbox:** `LIVE_MAIL_INBOX=you@example.com` makes the add-staff cases use plus-addresses
  (`you+ybic-<run>@…`); a person confirms the set-password mails arrived. Keep the address out of the repo.
- **Synthetic data on a reserved domain** (`*.test`), random IDs, staff created once with a password and reused. Never call
  irreversible actions (announce, complete); undo what you confirm (revoke the award) in the same run.
- **Evidence without secrets:** wrap `fetch` and log method, path, status and ms only; screenshots at every step;
  Playwright `trace`/`video: 'on'` kept locally; small JSON results copied next to the report with local paths removed.
- **The first run finds contract drift.** A strict adapter fails closed on any shape it doesn't know. Record the drift as a
  finding, accept both shapes in the adapter with a unit test, and ask the backend to align the guide or the API.
- Production refuses Turnstile test keys with a real backend, so the live browser run uses `next dev`. Say so in the report,
  and repeat on staging with real keys before acceptance.

Added after the full-cycle run (YBIC F2, 2026-11-25):
- **Each suite drives its own record.** A queue's "next item" may be someone else's data (the backend team's seed
  application): wait for *your* reference in the queue and open it directly.
- **Read a blind value as someone allowed to see it.** The reviewer's own response correctly carries no score; assert
  that it is absent, and read the score as a manager.
- **Wait on the outcome, not a clock.** A backend that sends mail inside the request takes 5–6 s; a 3 s sleep then reads
  a pending form as a failure. Wait for the success text or a non-empty alert (Next.js's route announcer is an *empty*
  `role="alert"` on every page).
- **Respect the backend's throttles.** A second password link within ~60 s is refused; retry on a deadline.
- **Keep the real inbox out of screenshots:** mask it at capture (`mask` in `page.screenshot`; typed input values need
  tagging first), and redact older captures when the report is built.
- **A tunnel can drop mid-run.** A run with a 503 and an `ERR_NGROK_3200` page is an environment interruption: record
  it, don't count it, and rerun under a new run ID.
- **When every call fails in ~300 ms but curl works, check Node's connect limit** (F3). Node's happy-eyeballs gives each
  address 250 ms; a slow tunnel edge (TCP ~0.36 s) and an unreachable IPv6 make every `fetch` fail with
  `AggregateError`. Set `NODE_OPTIONS=--network-family-autoselection-attempt-timeout=2000` in the live scripts (both the
  test runner and the dev server inherit it).
- **Measure an unstable link before blaming anything.** Probe fresh connections and parallel bursts and log the cause code
  (`UND_ERR_SOCKET "other side closed"`, `ECONNRESET`). Then retry only what is safe: GETs in the product, never POSTs;
  in the tests, only a dropped connection or the page's own "try again", each retry recorded as evidence.
- **Log the BFF's backend calls in browser runs too** (`tests/live/bff-fetch-log.mjs`, preloaded into `next dev`):
  "temporarily unavailable" hides a dropped connection, a 5xx and a response the adapter refused alike.
- **Never `.catch([])` a list from the backend.** One new entry shape (an automatic event with `user: {id: null,
  name: null}`) emptied the whole history without a trace (F-11). Parse per entry and count what is dropped.
- **Read every page.** A list that worked with 15 items broke at 16 (F-12): the backend pages by default. Long-lived QA
  accounts reach these sizes before production does; follow the page metadata, bounded, and fail openly.
- **The site changes with the round.** Public pages are gated by phase; assert what the current phase should show.
- **Handle secrets from notes carefully.** Stripping punctuation from a copied inbox address removed its dots; validate
  the format (without printing it) before a run.
- **After a backend reseed, re-check the round's settings, not only the code.** F4: the interval was back to 60 and the
  AI threshold empty, which silently held every application (F-15). A pre-check of the settings found both.
- **When the backend changes what a permission means, re-read our mapping.** Item 14 turned `view applications` into
  "the whole catalogue"; the portal still added it to every reviewing role it saved (F-16). Read the role list at the
  pre-check and compare it with `BACKEND_PERMISSION` / `permissionsToBackend`.
- **A held run is not a flaky run.** Each of the two held F4 runs had a different cause (a missing Playwright binary,
  an idle AI worker); look at the application's own history times before rerunning.
- **Assert by content, not by status.** A "reviewer sees only their assignments" rule can't be told from "sees
  everything" when there is one reviewer and every application is theirs: create an unassigned QA target first.

## 5. Pitfalls met, and the fix

| # | Pitfall | Symptom | Fix |
|---|---|---|---|
| 1 | **Data left over from the last run.** The journeys use up the seed data (dismiss the only pending reconsideration, approve the award), and the mock saves it to disk. | 7/7 on the first run; next run "reconsideration queue" times out on `main ul a` because the list is empty | In `playwright.config.ts`, wipe the test store once, before the server starts. Run it only in the main process: workers load the config again and set `TEST_WORKER_INDEX`. `if (!remote && !process.env.TEST_WORKER_INDEX) rmSync(DIR, { recursive: true, force: true })`. Proven by running the full suite **twice in a row**. |
| 2 | **Reusing a running server keeps old data.** The mock holds its data in memory, so wiping the folder doesn't reset a server that's already running. | Pitfall 1 comes back while a dev server is open | `reuseExistingServer: process.env.E2E_REUSE_SERVER === '1'` (opt-in). By default a busy port is a clear error instead of a misleading failure. |
| 3 | **Layout tests that check nothing.** An error page or loading skeleton never scrolls sideways either. | The matrix was green on broken pages | Also assert the page's main heading or content is there, and that it is not an error page. |
| 4 | **axe flags toasts as low contrast** because it samples them mid fade-in | Intermittent `color-contrast` failures | Exclude `[data-sonner-toaster]` (or your toast container). |
| 5 | **`next start` with `output: 'standalone'`** prints a warning | Noise in the log; it still works | Harmless for tests. For production, run `node .next/standalone/server.js`. |
| 6 | **Rate limits in the shared test server.** Without a reverse proxy every request comes from the same IP. | 429s part-way through a run | Set an explicit test-only flag (`RATE_LIMIT_ALLOW_SHARED=1`) for one shared bucket, and keep request counts per bucket low. |

## 6. Gates

| Where | Runs |
|---|---|
| Every push / PR, `verify` job | tiers, lint, typecheck, **unit**, build, `npm audit --omit=dev` |
| Every push / PR, `e2e` job (needs `verify`) | **browser + smoke** (`npm run e2e`), artifacts kept |
| After every deployment | `SMOKE_BASE_URL=<url> npm run smoke` |
| Before calling a test fix done | the full e2e suite **twice in a row**, both green |

## 7. Adopting it in another project (checklist)

1. `npm i -D vitest @playwright/test @axe-core/playwright`, pinned to exact versions.
2. Copy `vitest.config.mts` (alias plus `server-only` stub), and write the unit tests from §2 in priority order.
3. Copy `playwright.config.ts`. Change the `webServer.env` values, `MOCK_DATA_DIR` (or your seed/reset command, such as
   `prisma migrate reset --force` or a test database), and the port.
4. Copy `e2e/smoke.spec.ts`. Change `PUBLIC_PAGES`, the protected paths, and the write endpoint and its body. Check the
   expected status codes against your guard (403 origin / 400 bot / 415 / 413 / 401).
5. Write one journey test per user role, with axe on each screen, plus the layout matrix.
6. Add the scripts: `"test": "vitest run"`, `"e2e": "playwright test"`, `"smoke": "playwright test --grep @smoke"`.
   Add the e2e job to CI, and the post-deploy smoke step to your deploy pipeline.
7. Run `npm test`, then `npm run e2e` **twice**, then `npm run smoke`. Record the counts in the project's progress notes.
