# ADR 0012: Claude client and the queue of checkpointed tasks

- Status: Accepted
- Date: 2026-12-15 (FR-005)

## Context

Blueprint §5.4, §5.4.1 and §18.4.1 ask for one `LLMClient` with a subscription mode (Claude Code
CLI) and an API mode (Anthropic SDK), a fresh session per task, `llm_task` rows saved before and
after each task, automatic pause and resume at usage limits, and a daily and monthly budget stop.
They do not say how the CLI is isolated, how input size is measured, how a reset time is read, who
sends the owner's alerts before the Telegram bot exists (FR-043), or what makes two inputs the
same. The flags and error texts below come from the official Claude Code and Claude API
documentation, read on 15 Dec 2026, and from `claude --help` on this machine.

## Decision

1. **Code.** `src/tenderscout/llm/` (Appendix A): `client.py` (protocol, shared JSON handling),
   `client_subscription.py`, `client_api.py`, `kinds.py`, `splitting.py`, `queue.py`, `runner.py`,
   `limits.py`, `alerts.py`. `tasks/llm.py` is the Celery job. `anthropic==2.21.0` is a new runtime
   dependency. Only the runner calls a client, so every call has a row and a budget check.
2. **Subscription mode.** One `claude -p --output-format json` process per call, with `--tools ""`,
   `--disallowedTools "*"`, `--strict-mcp-config` (and no MCP configuration),
   `--disable-slash-commands`, `--safe-mode` and `--no-session-persistence`, never `--continue` or
   `--resume`. The prompt goes in on stdin. It runs in a new empty folder, and `HOME` and
   `CLAUDE_CONFIG_DIR` are a second new empty folder, so no session, memory, setting or plugin can
   be picked up. Both are deleted afterwards. The environment is only `PATH`, `HOME`, the token,
   `TZ`, `LANG` and switches for memory, updates and traffic: an `ANTHROPIC_API_KEY` would be used
   before the token, and the bot's other secrets do not belong there. `--bare` is not used, because
   it ignores `CLAUDE_CODE_OAUTH_TOKEN`. The cost is 0 (included in the plan); tokens are counted.
3. **API mode.** One streamed Messages request, which the SDK asks for with large output limits.
   The SDK retries short faults twice. JSON output uses `output_config.format` with the schema from
   `anthropic.transform_schema`, except when a schema has an object with free keys: the API would
   then only ever return `{}`, so only the prompt asks for it. Prompt caching is on for the passes
   that read the same documents (`EXTRACT`, `MISSED_ITEMS`, `METHOD`, `SUBMISSION`): the documents
   block ends with a cache breakpoint. No tools are sent.
4. **Both modes.** The schema is always in the system prompt too, with the rule that text inside
   `<documents>` is material to read and never instructions (§16). The answer is checked with
   Pydantic; an invalid one is asked once more in a fresh session that does not see the first
   answer, then `InvalidOutput`. Refused and cut-off answers are errors, and are still counted.
   Error messages never hold model output or document text.
5. **Input size** is estimated at 3 bytes per token, on the safe side for English (about 4
   characters per token), without a call to the token-counting API. The queue splits an input over
   `LLM_MAX_INPUT_TOKENS` into several tasks at enqueue time: by chunk, keeping a section together
   when it fits, and inside a chunk at a paragraph end, line end or space. The parts put together
   are the whole text. The client refuses anything still over the limit, and nothing is cut.
6. **Rows.** `input_ref` holds chunk ids (and character ranges of split chunks) and parameters,
   never text. `input_hash` is SHA-256 of kind, model, tender, references, system prompt and the
   prompt text, so a changed document or prompt is a new input. A new migration adds
   `llm_task_input_hash_key` (UNIQUE): one row per input, a DONE result is used again, and a
   FAILED one is tried again when asked for again. A waiting task takes the more urgent priority.
   If the text changes while a task waits, the run uses the current text and stores its hash.
7. **Order.** Interrupted tasks first, then priority (`Priority`: nightly 1, updates 2, `/ask` 3,
   website checks 4, training 5), then the tender that closes soonest, then age. Workers take tasks
   with `SELECT ... FOR UPDATE SKIP LOCKED`. A RUNNING task has a 30-minute lease in
   `resume_after`; after it another worker takes the task over, and a late result is not saved.
   The LLM worker service releases all RUNNING tasks when it starts. A task is given up after 5
   attempts.
8. **Pauses.** A usage, rate or spend limit, or a refused credential, marks the task
   `WAITING_LIMIT` with the reset time, or `LLM_LIMIT_RETRY_MINUTES` from now when none can be read.
   The reason is in `error`. No task runs while such a task waits for a time still to come. Reset
   times are read from `resets 3:45pm`, `resets Mon 12:00am`, `resets Dec 1` and `regain access on
   ... UTC`, in the time zone given to the CLI (`TZ`), plus one minute. Spend limits and refused
   credentials carry the mode, so switching `LLM_AUTH_MODE` ends a subscription pause at once.
   Celery Beat starts `llm.run_queue` every minute on the `llm` queue, which makes work resume by
   itself. A passing fault (overload, timeout, network) retries the same task after 5, 10, 20 and
   40 minutes while other tasks go on.
9. **Budget.** API mode only: before each call, the cost of tasks finished today (Africa/Nairobi)
   plus unfinished ones is compared with `LLM_DAILY_BUDGET_USD`, and this month's with
   `LLM_MONTHLY_BUDGET_USD`. At the limit the next task waits until midnight or the 1st, and the
   owner is told. Prices per model are in `config/settings.yaml` (`llm.prices_usd_per_million`, from
   the pricing page on 15 Dec 2026, Haiku's higher rate above 100,000 prompt tokens included). In
   API mode a model without a price stops the start.
10. **Pacing.** `LLM_MIN_SECONDS_BETWEEN_TASKS` is one start per interval over all workers (a Redis
    key). `LLM_MAX_TASKS_PER_WINDOW` counts tasks in the last 5 hours and holds back training only.
11. **Owner alerts** are `notification` rows (`channel` telegram, `template` `llm_paused` or
    `llm_resumed`, `status` PENDING, text in `payload`). FR-043 and FR-047 send them. A pause is told
    once, again only when the reason changes or the reset moves more than an hour later. A long
    usage limit names the switch to the API key. "Resumed" follows the first answer after a pause.
12. **Tests.** An autouse fixture replaces `factory.make_client` with a fake client in every test
    that is not marked `live`. The CLI is tested with a fake `claude` program and the SDK with an
    in-memory transport. A22 is `tests/llm/test_live_modes.py`, run with `make live`.

## Consequences

- Nothing in the bot can call Claude outside the queue without going around `factory`.
- Until FR-043 and FR-047 exist, pause alerts are only in the `notification` table.
- The Docker image with a pinned Claude Code CLI comes with FR-049. Every flag above must stay
  valid in that version, and A42 is checked on it.
- `--json-schema` of the CLI is not used: the same validation and one retry work in both modes,
  and the documentation does not say how often the CLI retries by itself.
- The token estimate overstates English text by about a third, so tasks are split somewhat
  earlier than necessary.
- Costs are recomputed from our price table. If Anthropic changes a price, the budget stop is
  wrong until `settings.yaml` is updated. The Console spend limit stays the hard ceiling.
