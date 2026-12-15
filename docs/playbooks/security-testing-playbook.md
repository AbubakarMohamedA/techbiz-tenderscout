# Playbook: security testing and pentesting (SCA, SAST, secrets, DAST, manual)

Written for YBIC Challenge (November 2026) so other projects can do the same. It is the companion to
`functional-testing-playbook.md`.

**Why both are needed.** Functional tests prove the app works for a normal user. They do not prove it resists an
attacker, who skips the UI, forges headers, swaps IDs, sends oversized or hostile payloads and abuses business rules.
This playbook adds that layer.

**Example stack:** Next.js 16 BFF, zod, Vitest, Playwright, ECC (Everything Claude Code) and Claude Code.
**First run and its findings:** `docs/security/pentest-2026-11.md`.

**Files in this repo:**
- `scripts/security/install-tools.sh`
- `scripts/security/serve-target.sh`
- `scripts/security/scan.sh`
- `e2e/security.spec.ts`
- `e2e/security-authenticated.spec.ts`
- the `security` job in `.github/workflows/ci.yml`

## 1. Layers, and what each catches

| Layer | Question | Tools (this repo) | Fallback with no binaries | Command |
|---|---|---|---|---|
| **SCA** | Do we ship a dependency with a known CVE, or a tampered one? | `npm audit` (all deps), `npm audit signatures`, `lockfile-lint`, OSV-Scanner, Trivy, retire.js (the shipped bundle) | OSV API through `curl` | `npm run security:sca` |
| **SBOM** | What exactly do we ship? | CycloneDX (`@cyclonedx/cyclonedx-npm`), Syft (SPDX) | CycloneDX via npx | in `security:scan` |
| **Secrets** | Is a key in the tree or *anywhere in git history*? | Gitleaks (git and dir), TruffleHog (verified only) | `secretlint` over `git log -p` | in `security:scan` |
| **SAST** | Insecure patterns in our code? | ESLint (`eslint-plugin-security` plus our XSS-sink bans), Semgrep (community JS/TS/React/Next/secrets rules), dependency-cruiser tiers | rules from the `semgrep/semgrep-rules` GitHub repo when semgrep.dev is unreachable | `npm run lint`, `security:scan` |
| **AI-assisted review** | Logic flaws scanners miss (authorisation, IDOR, workflow, crypto use)? | Claude Code `/security-review`; ECC `security-reviewer` agent; ECC `security-bounty-hunter` skill | – | see §4 |
| **Agent harness** | Can the coding agent itself be abused (prompt injection, secret reads, risky MCP)? | ECC AgentShield (`npx ecc-agentshield@1.6.0 scan`) | – | in `security:scan` |
| **DAST (automated)** | Does the *running* app refuse attacks? | Playwright `@security` suites (raw HTTP plus authenticated), `@smoke` gates, Nuclei, OWASP ZAP | Playwright suites | `TARGET=… npm run security:scan` |
| **Browser** | CSP really blocks injection? Tokens out of reach of JS? Third-party scripts? | Chrome DevTools MCP (`evaluate_script`, console) | Playwright `page.evaluate` | §5 |
| **Manual pentest** | Business-logic abuse: role escalation, four-eyes bypass, replayed server actions, upload evasions | Claude Code plus `curl`, Playwright request interception | – | §5 |

Ground rules:
- **Only attack a disposable target you own.** Use `npm run security:target`: a production build, mock backend, synthetic seed,
  and Turnstile *test* keys. Never point active scans at a deployed site without written authorisation. Never use real data.
- **Every confirmed finding gets a regression test** (unit or `@security` e2e) *before* it counts as fixed.
- **Triage every scanner hit.** Record false positives with the reason, and turn the useful rules into gates. Raw counts
  mean nothing: 454 AgentShield "criticals" here were npm integrity hashes, and 135 eslint hits were `obj[key]` noise.
- **AI findings are leads, not facts.** Reproduce each one, as was done for F-01 with a proof of concept. Line numbers from agents can be wrong.
- **Fixing a security control can break real users.** Diff the old and new behaviour on real-world inputs (§7, pitfall 4).

## 2. One-off setup (per machine)

```bash
bash scripts/security/install-tools.sh   # gitleaks, trivy, syft, trufflehog, nuclei, osv-scanner, OWASP ZAP, semgrep
```

- Binaries come from each vendor's GitHub releases, with SHA-256 checked against the vendor's checksum file, and go into `~/.local/bin`.
- ZAP needs Java 17 or later.
- Re-run the script to upgrade.
- Without these tools, `scan.sh` still runs every layer using npm/npx fallbacks.

## 3. The routine

```bash
npm run ci                                  # includes lint with eslint-plugin-security
npm run security:target                     # terminal 1: http://localhost:3300 (fresh synthetic data each start)
TARGET=http://localhost:3300 npm run security:scan   # terminal 2: every layer; summary + raw output in .security-reports/<ts>/
npm run e2e                                 # journeys + @smoke + @security against its own build
```

- `scan.sh` exits non-zero if any gate fails.
- CI runs the static layers on every PR (`security` job), and the `@security` suites inside `npm run e2e`.

**When to run it:**
- Before go-live.
- After any change to auth, sessions, uploads, the backend adapter, the CSP or headers.
- When adding a route handler or server action.
- At least quarterly. Dependencies age even when the code does not.

## 4. AI-assisted review with Claude Code and ECC

Enabling ECC in `.claude/settings.json` (`"enabledPlugins": {"ecc@ecc": true}`) is not the same as using it. Run each of these:

1. **`/security-review`** (built into Claude Code) on the branch diff, before every PR.
2. **ECC `security-reviewer`**: a full OWASP pass over the source.
   - Give it CLAUDE.md, `docs/security.md` and the ECC rules (`rules/common|typescript|web/security.md`).
   - Ask it to *verify each claimed control in code* and report file:line with the exploit scenario.
   - Keep it read-only.
3. **ECC `security-bounty-hunter` skill**: only remotely reachable, attacker-controlled paths. It is good at business logic:
   role escalation, four-eyes bypass, IDOR, upload-to-staff, server-action abuse.
   - Ask for the exact replayable request for each candidate.
4. **ECC AgentShield** whenever you add an MCP server, hook, skill or permission rule.
   - Fix real findings: a deny list for `.env*` and `~/.ssh`, no interpreter-wide allow rules, prompt-defence text in CLAUDE.md.
   - Document the false positives.

The two agents run in parallel, read-only, while you probe the running target yourself. Each prompt names the
agent/skill file to follow (`~/.claude/plugins/cache/ecc/ecc/<ver>/agents/security-reviewer.md`, `skills/security-bounty-hunter/SKILL.md`).

## 5. Manual pentest checklist (what the suites encode)

Raw HTTP (`e2e/security.spec.ts`; extend it per project):
- **CSRF.** None of these may pass:
  - no Origin
  - a foreign Origin
  - `Origin: null`
  - a look-alike origin
  - same Origin with `Sec-Fetch-Site: cross-site` or `same-site`
  - `text/plain` "simple" requests
  - CORS preflight from evil.example (no `Access-Control-Allow-*` in the response)
- **Input.** Each must be refused:
  - unknown keys (mass assignment)
  - `__proto__` / `constructor`
  - a declared length over the cap
  - deeply nested JSON
  - malformed JSON (and no parser internals in the error)
- **Sessions.** Each must fail:
  - forged or tampered sealed cookies
  - cross-purpose cookie replay (admin value used as draft)
  - CVE-2025-29927 `x-middleware-subrequest` variants

  Also check cookie attributes: HttpOnly, SameSite, no Domain, Secure with `__Host-`.
- **Access control.** Each must be refused:
  - path traversal and SQL-ish references
  - every admin endpoint without a session
- **Exposure.** None of these may succeed:
  - serving `.env`, `.git`, `package.json`, `.next` manifests, data dirs or source maps
  - the image optimiser as an SSRF/open proxy (including `169.254.169.254`)
  - `Host` / `X-Forwarded-Host` reaching a redirect
  - stack traces in error bodies (`TRACE`)
  - reflected input in HTML

  Also check that no `X-Powered-By` header is sent.
- **Rate limits** (only with a trusted IP header):
  - lockout with `Retry-After`
  - other clients unaffected
  - **rotating IPv6 addresses inside one /64 does not reset the limit**

Authenticated (`e2e/security-authenticated.spec.ts`):
- **Uploads.** Each must be rejected:
  - active-content evasions (fake `obj`, oversized dictionary, PNG predictor, missing or indirect `/Filter`)
  - polyglots (HTML, GIF+PDF)
  - a hostile original filename (header and markup injection)
- **Bot gates:** server-clock fill time and the honeypot.
- **Server-action replay.** As an admin, intercept the real action request (`page.route`, then abort it so nothing changes).
  Replay it with a lower role's cookies and assert that the state is unchanged. This proves the action re-checks the
  role on the server, not just in the UI.
- **Session revocation.** A copied staff cookie must stop working after sign-out.
- **Bulk-download throttling** per staff member.
- **Role matrix.** Lower roles cannot export, see the audit log, or rank by others' review scores.

Browser (Chrome DevTools MCP, `evaluate_script` in an isolated context):
- **Parser-inserted injection.**
  - Load `<script>` and `onerror=` through an `iframe srcdoc`. Neither may run, and the console must show the CSP violation.
  - Note: a script appended with `createElement` from DevTools *does* run under `'strict-dynamic'`. That is by design, not a bypass.
- **Visible to JavaScript:**
  - `document.cookie` and `cookieStore.getAll()` must be empty (HttpOnly).
  - `localStorage` / `sessionStorage` must hold no tokens.
  - Third-party scripts: only the allow-listed ones.

## 6. Tools: practical notes
- **Semgrep.** The registry (semgrep.dev) may be blocked by proxies or sandboxes. `scan.sh` then pulls the same rules from
  `github.com/semgrep/semgrep-rules`. Run it with `--metrics=off`. Expect lots of i18n/style INFO findings; triage only ERROR and WARNING security categories.
- **eslint-plugin-security.** Turn `detect-object-injection` off (noise in typed code). Keep regex, fs-path, child-process,
  eval, timing and bidi as errors. Every suppression needs a `-- reason` comment.
- **AgentShield.** It flags `package-lock.json` integrity hashes as cloud keys. It has no exclude flag, so document this rather than baselining everything.
- **OSV without the binary:** POST every lockfile package to `https://api.osv.dev/v1/querybatch`.
- **ZAP:** `zap.sh -cmd -quickurl $TARGET -quickout report.html` for a quick run. For a deeper scan, use the ZAP desktop app with an
  authenticated context (staff login) against the target only.
- **Nuclei:** limit it to `-tags exposure,misconfig,cve,xss,ssrf,redirect,lfi,headers,nextjs` and set a rate limit (`-rl 50`).
- **Gitleaks:** `gitleaks dir` scans ignored files too, so it reports build output (Next.js writes fresh preview/server-action keys into `.next/` on every build) and scanner output. Copy `.gitleaks.toml`: default rules, plus an allowlist by path for generated directories and by **exact value** for documented test-only secrets. Never allowlist by rule or by a broad regex. Pass `-c .gitleaks.toml` explicitly.
- **Semgrep `nosemgrep`:** with local rule files, the rule ID is prefixed by the rules' path, so `nosemgrep: <registry id>` does not match. Use a bare `nosemgrep -- reason` on the single line.
- **ZAP findings worth knowing:** "CSP header not set" on the bare API prefix (`/api`) means the middleware matcher's negative lookahead is too wide (`api` instead of `api/`). Also give JSON responses `default-src 'none'; frame-ancestors 'none'`. `style-src 'unsafe-inline'` is a deliberate trade-off when the script policy is nonce + `strict-dynamic`. The Info alerts (comments in minified JS, User-Agent fuzzer) are noise.
- **Installing the tools:** run `install-tools.sh` yourself (the agent's classifier blocks binary downloads), then prefix `PATH="$HOME/.local/bin:$PATH"`. ZAP needs Java 17+. A full scan with ZAP and Nuclei takes about 10 minutes, so run it in the background.
- **`pkill -f <pattern>` from an agent shell can kill that shell**, because the pattern matches its own command line. Kill by PID (`ss -ltnp | grep :PORT`).

## 7. Pitfalls met, and the fix

1. **The sandbox's outbound network is flaky.** Node's `fetch` timed out reaching Cloudflare while `curl` worked. The CAPTCHA then
   failed closed (correctly) and blocked authenticated tests.
   - Retest before concluding.
   - The authenticated suite needs outbound HTTPS to `challenges.cloudflare.com`.
   - A login that fails with "security check failed" is environmental. Re-run that test.
2. **Binary downloads may be blocked by the agent's permission classifier.** Ship an installer script (with checksum verification) the human runs once. Meanwhile, use npm/npx fallbacks so no layer is skipped.
3. **A dictionary- or keyword-driven file filter is bypassable.** Do not let attacker-controlled metadata decide whether you inspect a byte range. Decode everything you can, and fail closed on what you cannot.
4. **Hardening can reject legitimate files.** Before shipping a stricter inspector, diff old and new on a corpus of real
   files. This caught two real-world PDF shapes and showed that the existing filter already rejected 23/40 normal PDFs (decision D-3).
5. **"Submitted" does not mean "safe to keep".** Pages that resume a session must stop serving personal data once the flow completes. Shared computers are the threat model for public-sector applicants.
6. **A score or ranking can leak through sorting** even when the values are hidden. Enforce visibility rules on sort keys too.
7. **Demo flags must be scoped.** `ALLOW_MOCK_IN_PRODUCTION` silently relaxed an unrelated check. Tie each exemption to the exact mode it is for.
8. **The `"first link in the table"` selector picks the sort header.** Target data links by URL pattern in tests.
9. **Diagnose before loosening a filter.** Rejections can be keyword hits in binary data rather than real features: here, `/AA` and `/JS` appeared by chance in image bytes and base64 thumbnails. Fix by matching keys only where a value of the right type follows. Then allow only the narrow legitimate shape (a navigation-only `/OpenAction`). Write the bypass attempts as tests before shipping: a nested action, an action after the dictionary ends, `>>` inside a string, duplicate keys, an unresolvable or redefined reference, and a flood of repeats.
10. **Make programme-rule decisions switchable when the owner is unsure** (`SCORECARD_LOCK`). Default to current behaviour, refuse invalid values (zod enum), run e2e in the stricter mode, and enforce the rule against stored state, not the UI, so a replayed request is refused too.
11. **A regex built per match is a slowdown vector.** Building an object lookup per `/OpenAction` over a 5 MB file is O(n·m). Index once (memoised) and cap the repeats. `eslint-plugin-security`'s `detect-non-literal-regexp` flagged it.
12. **Security fixes need their own independent review.** Round 3 found that a same-day fix to the PDF filter had introduced a CPU denial of service and five bypasses (pentest F-20). Run ECC's `security-reviewer` (and the language reviewers) on every security change, with the instruction to *verify bypasses by running them*. Keep their proof-of-concept files as regression tests.
13. **JavaScript `\s` is not your parser's whitespace.** PDF whitespace includes NUL and excludes Unicode spaces; other formats differ too. Use the format's exact class, e.g. `[\0\t\n\f\r ]`.
14. **Never claim "linear" for a regex with a nested quantifier.** `(?:\s|%[^\r\n]*[\r\n])*` backtracks when the comment has no line end. Prefer a fixed prefix, a single character class, then one character. Add a full-size timing test for every new pattern.
15. **Pattern matching cannot resolve object references in a format with an index** (PDF xref): decoy definitions in strings, comments or object streams stand in for the real one. Refuse references instead of resolving them.
16. **Exceptions are expensive in hot loops.** Thousands of `inflateSync` failures cost seconds. Pre-check cheap invariants first (here, the two-byte zlib header with its checksum).
17. **`next.config.ts` headers replace a route handler's header of the same name.** A route's stricter `Content-Security-Policy: sandbox` was silently dropped. Assert the exact header on a real response in e2e.
18. **Search boxes leak personal data through GET.** Post them to a server action and keep the term in a sealed, user-bound cookie; links carry a flag, never the term.
19. **Parse upstream success bodies, not just error bodies.** Use zod with unknown keys stripped, and return explicitly picked fields to the browser.
20. **Use ECC's deterministic tools and new skills too:** `/harness-audit` (its script needs `@iarna/toml`; install it into a scratch `NODE_PATH`, not the plugin cache) and `web-perimeter-owasp-2025-audit` (on ECC main). Check `git ls-remote` for unreleased skills before concluding that ECC has nothing new.

## 8. Testing a backend you do not own (authorised, non-destructive)

Done for YBIC on 25 Nov 2026: `tests/live/backend-security.live.test.ts` (BS-01 to BS-30), report
`docs/security/backend-pentest-2026-11-25.md`.

- **Get written authorisation from the owning team first**, naming the environment, and agree rules of engagement:
  no floods (scanners rate-limited, e.g. Nuclei `-rl 5`), no deletion, no irreversible business actions (here
  announce-winners and complete-challenge), settings only changed to test validation and restored at once, synthetic
  data only, test accounts left disabled. Record the authorisation in the report.
- **Write the attacks as a repeatable suite** with one command (`LIVE_SECURITY=1 npm run security:backend`), its own
  config and results file, never run with the functional suites. Each case asserts the *safe* behaviour, so a FAIL is a
  finding. Log method, path, status and time only.
- **Cover per role:** no token, forged token, token in URL/cookie, lifetime, disabled account; each role against every
  endpoint above it; IDOR on detail and documents; mass assignment on public and staff writes; validation of scores and
  settings; skipped workflow steps; hostile and oversized uploads; enumeration and rate limits; SQL-style and malformed
  input; framework/debug files (`.env`, `.git`, logs, Telescope, Horizon, Ignition, Debugbar); CORS; headers.
- **Only touch your own test data.** A probe that may be accepted (here an unknown mark key) can change real records:
  target only records your suites created (filter by the synthetic name), and disclose anything touched by mistake.
- **Run rate-limit cases last**: they use up the limits and make later cases answer 429 instead of the real result.
- **Some probes need curl:** Node's fetch refuses `TRACE`.
- **Hand the findings over as the owner's to-do:** severity, observed, why it matters, exact replayable request, fix,
  and the case to re-run.
