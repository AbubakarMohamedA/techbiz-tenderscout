# Playbook: auditing and hardening the persistence tier and back-end with ECC

A reusable method for any project: how to check the database tier and the server code of an application against a standard
(here ICTA.6.003:2023 and OWASP ASVS 4.0.3 L2), fix what is found, prove it, and record what is left — using the ECC agents in
Claude Code. Written from the MMG-MSB audit (DEC-68, 20–21 Nov 2026, 11 commits; register of about 100 finding ids: 14 high rows, 27 medium
rows, the rest low). The MMG specifics
are given as worked examples; replace them with your own.

**Prerequisite:** Claude Code with the ECC plugin (version 2.2.3 was used); if your version names the agents differently, map them
by role. ECC reviews are **inputs**: the reviews a standard requires (independent security review, DBA walkthrough) still need a
human decision, recorded in the sign-off table (§4).

**Worked example files (this repository):** register and checklists `docs/persistence-audit-plan.md`; evidence and residual risks
`docs/security/persistence-audit-2026-11.md`; deploy steps `docs/deploy-plesk.md` §1.1, §5, §6.

---

## 1. When to use it, and the ground rules
Use it before the go-live of a high-risk system, after a large change of the data tier (a new database engine, a new adapter), or
when a production bug points at concurrency or data integrity.

Ground rules (agree them with the owner first and record them as a decision):
1. **One branch, one group at a time, one local commit per group.** Nothing is pushed until the close; the owner decides the merge.
2. **Every group ends with an ECC review of its own diff and the full gates.** A group is not committed while a gate is red. A
   gate that passes only on a rerun counts as red: record the flake, fix its cause (a timeout, reused keys), rerun the whole gate.
3. **Fix in the right tier.** A rule enforced by the database stays in the database; a business rule stays in the services; the
   tier check stays green.
4. **Every fix gets a test that would have failed before**, concurrency cases included, on every database engine you support.
   Where an engine cannot run a case, record the gap and cover it by review or a live-server run (MMG: PostgreSQL concurrency
   cannot run on PGlite, one connection; the DBA review covered it).
5. **What is not fixed is recorded** as a residual risk with the reason, the mitigation and a proposal — never silently dropped.
   No high finding may stay a residual.
6. **Security first, then integrity, then resources.** Performance work (N+1) never weakens a check.
7. **Stop and ask** when a fix needs an owner decision (a workflow change, a new rule, a cost); record it as a decision.
8. **Protect the owner's environment:** never stage the user's local files; never touch databases you were not given (MMG: the
   machine's MySQL on :3306 is off limits; tests use a throw-away MariaDB on :3307).

## 2. Phase A — Discover (read-only, in parallel)
Run five ECC specialist reviews **at the same time, read-only**, each with the same instruction: *verify every finding in the code
and give file:line, severity, a failure scenario and a fix*. Give each the clauses of the standard that bite on its area.

| Agent | Scope | What to ask for |
|---|---|---|
| `ecc:database-reviewer` (engine 1, e.g. PostgreSQL) | schema, migrations, row-level security, grants, functions, adapters | races (read-modify-write, check-then-insert), missing CHECKs/FKs/indexes, rights of the runtime role (TRUNCATE, UPDATE/DELETE on append-only tables), `SECURITY DEFINER` and `search_path`, timeouts, TLS |
| `ecc:database-reviewer` (engine 2, e.g. MariaDB) | the second adapter and parity | behaviour that differs between engines, lock order and deadlocks, retry on 1213/1205, guards that live only in code, TLS options |
| `ecc:performance-optimizer` | services and hot routes | N+1 loops, work repeated per request or per poll, writes on read paths, unbounded lists, missing or unsafe caches |
| `ecc:security-reviewer` | routes, server actions, services | ASVS L2 chapter by chapter: authorisation per action (IDOR), rate limits, enumeration oracles, body limits, origin checks, secrets and key reuse, `npm audit` |
| `ecc:silent-failure-hunter` | all server code | swallowed errors (`catch(() => null)`), side effects inside transactions (SMS, e-mail), one failure aborting a whole batch, personal data in logs |

Severity scale (re-checked by hand after the reviewers, who over-report):
- **critical** — exploitable now for data loss, takeover or a leak of personal data at scale;
- **high** — wrong or lost data, an authorisation bypass, or an outage under normal use (races, IDOR, missing TLS, duplicate sends);
- **medium** — needs unusual conditions or an insider, or wastes resources noticeably (missing CHECKs, forgeable audit rows, N+1);
- **low** — hardening, hygiene, small leaks of non-personal detail.

Then **check by hand** every high finding before it enters the register, merge duplicates (`PG-2 / M-3`), and write the register:
- ids by source: `PG-` engine 1, `M-` engine 2, `P-` performance, `S-` security, `SF-` silent failure;
- columns: id, finding (one sentence, with the failure), the group that fixes it, or **R** (residual for the owner);
- a short map of the standard's clauses to where they bite in this system;
- the **baseline**: every gate on the starting commit with its counts (MMG: 1 059 tests green; lint failed only on untracked local
  tool files under `.claude/` — fixed in G0 so that a later red means something).

Commit the register as group 0. Template: `docs/persistence-audit-plan.md` sections 1–3.

## 3. Phase B — Fix, group by group
Order the groups by risk: what can corrupt or leak data first, then what can take the service down, then load. The MMG order fits
most web applications with a relational database:

| Group | Theme | Fix patterns used |
|---|---|---|
| G1 | **Connections and transport** | TLS to the database enforced unless the host is local; pool limits, connect/idle timeouts; per-session `statement_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout` (MariaDB: `max_statement_time`, `innodb_lock_wait_timeout`); `pool.on('error')`; environment name required at production start (cookies lose `Secure` otherwise); migrations only as the owner, under a lock (PostgreSQL: advisory lock; MariaDB: `GET_LOCK`) |
| G2 | **Concurrency on the hottest write path** | insert `ON CONFLICT DO NOTHING` (MariaDB: catch 1062 on the named unique key) and treat a duplicate client id as an acknowledgement; lock rows in a fixed order (by id) before the loop; read once per batch, not per row; retry **only** deadlocks, a bounded number of times; an entry without a client id is logged and skipped, an entry failing the shape check is refused with its id, the rest of the batch still runs (a value that passes the shape check but fails a cast in SQL fails the call, so the shape check must catch it); CHECK constraints on each mark quantity and total (score range) |
| G3 | **Atomic counters, jobs, external calls** | counters as one `UPDATE … SET n = n + 1` with the read in the same transaction (`RETURNING` only where the engine has it — MariaDB 10.5 has none for UPDATE), never read-modify-write in code; one-time codes redeemed `WHERE used_at IS NULL`; per-key send limits serialised (PostgreSQL: transaction advisory lock; MariaDB: own row inserted, then a locking read); job completion only under the runner's lease; **the provider (SMS/e-mail) is called with no transaction open** — prepare, call, record; one failing job never aborts the batch |
| G4 | **Audit trail integrity** | the trigger takes the actor from the session whatever the insert says; the chain anchor (daily fingerprint) only moves forward and cannot be deleted; UPDATE/DELETE revoked on append-only tables, a test pins the rights; audit search indexed and LIKE metacharacters escaped; log lines without personal values |
| G5 | **Least privilege and row access** | authorisation in every service action (MMG's IDOR: any signed-in user could overwrite an independent contestant's record); publishing only through the owner's function; `search_path` pinned on every function and a test fails otherwise; `REVOKE CREATE ON SCHEMA public` |
| G6 | **Indexes and constraints** | foreign keys indexed on hot and row-security paths and on referenced file tables; retention indexes and clean-up of expired sessions/tokens; redundant prefix indexes dropped; self-references with an FK and a CHECK; the last raw SQL string removed |
| G7 | **Server resources I: polling hot paths** | throttle writes made on every poll (MMG: `device_seen` ~50 → ~10 writes a second); short TTL caches **per database object** (parity tests never share an entry) with explicit clearing on change; the signed-in actor resolved once per request (`React.cache`) |
| G8 | **Server resources II: N+1** | readiness checked before an expensive recomputation; one category instead of the whole event; one call and two queries per page instead of a transaction per line; a cache cleared at once by every event that changes the view (publication, finalists confirmed, release or withdrawal, a public-field change) in that process, other processes within the TTL (a generation key also works; MMG's G7 book cache uses one) |
| G9 | **Public endpoints and secrets** | the same answer whether a record exists or not; bodies read as a stream up to a limit, whatever `Content-Length` says; without `Origin`, a cross-site `Sec-Fetch-Site` refused; a separate key per purpose derived by HKDF from the master secret; proxy settings (body cap, per-address limits, real client address) written for the host |
| G10 | **Evidence and close** | Phase C |

The same pattern on each engine (MMG: PostgreSQL in production, MariaDB 10.5 on the demo host). Any guard the second engine cannot
enforce is a residual row (MMG: M-6/S-12), never a silent gap.

| Pattern | PostgreSQL | MariaDB 10.5 |
|---|---|---|
| Idempotent insert | `ON CONFLICT (…) DO NOTHING` | catch 1062 on the named unique key |
| Counter | `UPDATE … RETURNING` | `UPDATE`, then read in the same transaction |
| Per-key serialisation | `pg_advisory_xact_lock` | insert own row, then a locking read |
| Migration lock | advisory lock | `GET_LOCK` |
| Audit chain head | `FOR UPDATE` on the head row, in the trigger | `FOR UPDATE` on the head row, in the adapter |
| Row access | row-level security policies | adapter rules (scope/policy code), tested per policy |
| Append-only / frozen rows | revoked rights + triggers | adapter guard (residual: one full-rights account) |
| Statement / lock limits | `statement_timeout`, `lock_timeout` | `max_statement_time`, `innodb_lock_wait_timeout` |
| Retry | deadlock 40P01 or serialization failure 40001 | deadlock 1213 only (not a lock-wait timeout, 1205) |

The loop for each group:
1. Write the group's checklist in the plan (from the register) before touching code.
2. Implement in the right tier, on **every** engine. A new port method is implemented on every adapter, with a contract test.
3. Migrations: generated by the tool plus hand SQL; the second engine's file idempotent and naming the first engine's number;
   derived set-up files regenerated; CHECKs pinned in a parity test; a pre-flight query in the deploy guide when a new constraint
   could fail on existing data.
4. Targeted tests, then the gates (§5).
5. **ECC review of the diff** — `ecc:database-reviewer` for SQL (the "DBA walkthrough" that ICTA.6.003 Annex 9 asks for in MMG's case),
   `ecc:security-reviewer` for routes and sign-in, `ecc:performance-optimizer` for G7/G8, `ecc:code-reviewer` otherwise. Apply
   its notes, or record why not; re-run the gates.
6. Tick the checklist with what was actually done ("checked — no change" and residuals included); commit as
   `fix(scope): what (DEC-nn Gn)` with the gate results in the body (MMG: G7–G10 carry them; the plan's §4 holds the others).
7. Update the project's progress log and the session memory with the commit and the next step, so the work survives a restart.

## 4. Phase C — Evidence and close
1. **Compliance matrix**: one row per clause of the standard → the findings and groups that answer it → status. Template:
   `docs/security/persistence-audit-2026-11.md` §2.
2. **Residual risks**: one row each — risk, why it remains, mitigation now, proposal (accept / change request), including the
   partly closed items and those that need a library or workflow change. No high finding is a residual; each medium residual needs
   a mitigation now and the owner's written decision (name, date) in the sign-off table. Record out-of-scope items separately
   (MMG: plan §5) so they are not mistaken for oversights.
3. **Server checks for the operator and the host**: what the application cannot do itself (schema rights, TLS on the database
   host, proxy limits), as tick-boxes in the deploy guide.
4. Cross-reference the earlier security review and the architecture plan; close the decision in the progress log.
5. **ECC review of the report against the code and the register**: counts, ids, statuses, at least eight code claims checked.
6. Final gates on every engine, browser suites included; the counts in the report; a sign-off table for the independent
   reviewer, the DBA/ICT lead and the owner.
7. Merge only when the owner says so. If a push to the main branch can deploy (MMG: `release.yml` runs after CI when the pushed
   head commit's message contains `--deploy`), check the range before merging: `git log --grep='--deploy' <base>..HEAD` prints
   nothing, and the merge message does not contain it.

## 5. Gates
| Gate | When | Example command (MMG) |
|---|---|---|
| Typecheck, lint, tier rules, i18n, headers, migration and set-up checks, unit and contract tests, production build | every group | `npm run ci` |
| Contract, parity and concurrency suites on the second engine (live server) | every group touching the data tier | `npm run test:mariadb` |
| Browser suite, engine 1 | groups touching routes; the close | `npm run e2e` |
| Browser suite, engine 2 | the close | `npm run e2e:mariadb` |
| Dependency scan | discovery and close | `npm audit --omit=dev` |

Run long gates in the background, one after another (they share ports), into log files, and read only the summary lines
(`EXIT`, `Tests …`, `×`). Tell the owner what is running and roughly how long it takes; a quiet build is not a stuck build — check
the log's time stamp and the CPU of the test workers before calling it stuck.

## 6. Pitfalls met, and the fix
- **A `SECURITY DEFINER` audit writer with its own role check broke a legitimate path** (a judge's fallback start writes audit
  through owner functions). Keep the writer invoker, force the actor in the trigger, restrict who may append by policy.
- **MariaDB 10.5 (MMG's demo host) has no `DROP CHECK`** and the set-up generator refuses `DROP CONSTRAINT`: keep the old CHECK and allow-list it in
  the parity test instead of a migration that cannot run on the target.
- **Seeds with a self-referencing FK**: insert, then update the reference.
- **A comment inserted into a one-line ORM declaration swallowed the code after it** (caught by the typecheck before a commit):
  split the line first.
- **Caches go stale on events nobody listed** (finalists confirmed, a public-field setting): list every writer of the cached view;
  never cache a "not released" answer; state that clearing is per process and other processes expire within the TTL.
- **Concurrency tests reusing keys the previous case deleted** lock not-yet-purged rows under load and fail only in the full suite:
  fresh keys per insert.
- **Start-up migration tests time out as the migration set grows**: give them a realistic timeout.
- **A "fix" that changes nothing is worse than none** (a fail-closed change on a path the library already fails closed): verify the
  real behaviour first and record "checked — no change".
- **Proxy advice must match the hosting panel** (example: MMG's Plesk host): Plesk's additional nginx directives are server level; `limit_req_zone` needs the
  host (http level); a `location /` there replaces the panel's proxy to the app.
- **Operator note (not a finding):** never kill processes by a broad name pattern from a shell; it can kill the shell running it.

## 7. Prompt templates
**Discovery (one per agent, in parallel, read-only):**
> Read-only review, do not edit. Repository `<path>`, branch `<branch>` at `<commit>`. The system is high risk; standard
> `<standard and the clauses for this area>`. Scope: `<files/dirs>`. Find `<the agent's list from §2>`. Verify every finding in
> the code. For each: id, severity (critical/high/medium/low), file:line, failure scenario (inputs → wrong outcome), fix in the
> right tier. No praise, no style nits.

**Group review (after each group):**
> Review the uncommitted diff of group `<Gn>` (`git diff`) against its checklist in `<plan>` §4 and findings `<ids>`. Look for
> regressions on every engine, missing tests, races still open, rights still granted, and any checklist claim the code does not
> fulfil. Severity blocking / should-fix / nit, file:line, the corrected code or text. Do not run the gates.

**Report review (at the close):**
> Check `<report>` against the register and the code: every id exists with the same group and status; the counts; at least eight
> code claims (names, numbers, migrations, tests); the SQL in the deploy guide. Findings with the corrected text.

## 8. Templates to copy
- Register, clause map, checklists, residuals, status: `docs/persistence-audit-plan.md`.
- Evidence, compliance matrix, residual risks, server checks, gates, sign-off: `docs/security/persistence-audit-2026-11.md`.
- Commit message: `fix(security): least privilege and row access (DEC-68 G5)`, bullets of what changed, `Gates: …`.
