# ADR 0030: Browser engine: pacing, stop conditions, network capture

- Status: Accepted
- Date: 2026-12-15 (FR-008)

## Context

FR-008 builds what both portal adapters share (blueprint §3.1 R1–R8, §3.1.1, §6.2.1): one Chromium
context per portal and run, human pacing, `/api/` capture with a DOM fallback, downloads, a HAR file
and screenshots, the stop conditions, back-off and a circuit breaker. The adapters (FR-009 PPIP,
FR-011 e-GP) come later. The blueprint does not say how a stop or a retry is decided in detail,
where the owner's alert goes before the senders exist, how "the same file" is recognised when equal
bytes arrive under two ids, or when a page of a single-page app counts as loaded. §6.2.1 says
"headless in production", but e-GP's exception (§3.1.1, Appendix B) requires a visible window.

## Decision

1. **Shape.** `crawl(run, base_url, work)` runs inside FR-007's `portal_run()` and gives the adapter's
   `work` a `PortalBrowser` (`tenderscout.portals.browser`). The adapter finds things with
   `browser.page`, and goes anywhere only through `goto`, `click`, `visit` (anything else that loads,
   such as PPIP's `fetch` from inside the page) and `download`. Each of these is one paced, retried and
   checked visit; one runs at a time. `goto` accepts addresses of the portal's own site only.
   Playwright 1.66.0 is pinned: it drives the Chromium 160 build (1259) already installed here.
2. **e-GP's conditions are in the engine.** `BrowserRules` refuses a headless or user-agent-suffixed
   browser for e-GP when it is made, and `HEADLESS` and `CRAWL_USER_AGENT_SUFFIX` apply to PPIP only.
   The running browser's own user agent is checked too. A visible browser is started with one flag,
   `--ozone-platform=x11`: without it, Chromium 160 with no display starts anyway with **no window**
   and an ordinary user agent, which would break e-GP's condition without any sign. With it, a missing
   display stops the run with "start the crawl worker under Xvfb". No other flags, plugins or proxies.
   The context is the blueprint's: downloads on, `en-KE`, `Africa/Nairobi`, 1366×768.
3. **Pacing (R1).** A random wait (`SystemRandom`, uniform between `CRAWL_MIN_DELAY_S` and
   `CRAWL_MAX_DELAY_S`) before every page, click, reload and download, retries included. Below 3 s is
   refused, so no setting can make the bot faster than R1.
4. **Stop conditions (R4).** On the portal's host: HTTP 403 or 429 to anything the page loads except
   pictures, fonts and style sheets (a 429 counts for those too); 401 for the page itself; a redirect
   or app route to a login page (`login`, `log-in`, `signin`, `sso` in the path or `#/` route, or a
   `login.`, `sso.` or `accounts.` host); a CAPTCHA a visitor can see (reCAPTCHA, hCaptcha,
   Turnstile, captcha images, frames and fields; invisible reCAPTCHA badges are not). The first stop is
   final: no further request leaves the browser, even if the adapter catches the error. The run ends
   `HALTED` with `notes` = `REASON: detail` (no page text), and two `notification` rows are queued as
   `PENDING`, template `portal_halted`: Telegram to `OWNER`, email to `SYSTEM_ADMIN` (§17.2). The
   senders (FR-032, FR-043) deliver them. The lock is released, so a catch-up (FR-016) can try later.
   A changed response shape is for the adapters, which raise `PortalStop(RESPONSE_SHAPE, ...)`.
5. **Back-off and circuit breaker (R7).** Only what can be gone a moment later is retried: HTTP 5xx,
   time-outs, browser errors, a failed API call the page needs (`expects=`), an empty file. Waits are
   30 s, 2 min, 10 min, so at most 3 retries per page. Other 4xx are not retried. A failed click
   reloads the page it led to: hash-token addresses are never built (§4.2.2). Every error adds to
   `crawl_run.errors`, which also renews the run lock. After 10 errors in a row the run raises
   `CircuitOpen` and ends `FAILED`, not `HALTED`: the portal did not refuse us, and no alert is queued.
   One try may take 10 minutes, so the lock (30 minutes, renewed after each page or error) holds.
6. **Capture.** A context listener keeps the parsed JSON of every 2xx answer from the portal's host
   whose path starts with `/api/`, per page. `browser.read(path)` returns those answers, or the page's
   HTML when there are none (the DOM fallback, logged). A page is read once it has loaded and nothing
   was loading for 0.5 s (30 s at most). Playwright's `networkidle` was not used: it fires once per
   document, so it says nothing after a click inside a single-page app.
7. **Downloads (R8).** A link is clicked and the browser's download event is awaited (e-GP). A known
   address is fetched by the page and handed to the browser as a download (PPIP), so the HTTP status
   can be judged and a refused download stops the run. Before any request the engine looks up the
   file: by `(portal, portal_doc_id)` in `document`, or, when equal bytes already came under another
   id (`UNIQUE (tender_id, sha256)` allows no second row), by the `DOWNLOAD` audit row that names that
   id. New files go to `docs/{portal}/{yyyy}/{tender_id}/{sha256}.{ext}` (ADR 0008), then the
   `document` row and its audit row are written together. The extension comes from the file name
   (`bin` when there is none); the real type is found from the bytes in FR-071 (§6.3).
8. **HAR and screenshots.** Playwright records the HAR, with bodies, into a temporary folder that is
   deleted after the run; it is stored as `runs/{run_id}/har.zip` and named in
   `crawl_run.har_storage_key`, also for a halted or failed run. Screenshots go to
   `runs/{run_id}/{name}.png`, once per name (`browser.screenshot("active-p1")` for the first page of
   each list), plus `last.png` when the run stops or fails. HAR files hold cookies: they never touch
   the repository. If storage fails, the run's result is kept and the failure is logged.
9. **Audit.** One `CRAWL` row per page read (entity `page`, the URL) and one `DOWNLOAD` row per stored
   document, with the tender's id (FR-004).
10. **Tests.** Real Chromium against a small site on 127.0.0.1, with moto for S3 and the real Redis and
    PostgreSQL; only `sleep` is replaced, so no test waits for pacing or back-off. The headed tests
    start their own Xvfb and remove `DISPLAY`, so no window ever opens on a developer's screen.

## Consequences

- The FR-008 tests start Chromium about 60 times: they add about three minutes to `make check`.
  CI installs Chromium with `playwright install --with-deps chromium` before running the tests.
- **For FR-049:** run the crawl worker under Xvfb (`xvfb-run`) so that e-GP gets its visible window,
  and add a bucket lifecycle rule that deletes `runs/` after 14 days (§16 retention). The engine does
  not delete anything itself.
- Halt alerts wait as `PENDING` rows until FR-032 and FR-043 send them.
- The scheduled crawls still record `SKIPPED` until the adapters (FR-009, FR-011) call `crawl()`.
