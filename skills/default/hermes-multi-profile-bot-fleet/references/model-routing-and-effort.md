# Model choice, reasoning effort, final checks, token cost, cron tiers

Moved verbatim from SKILL.md. Read when choosing models/effort per bot or task, routing a final check, cutting token spend, creating Discord-delivered cron jobs, or running a timed A/B trial.

## Contents

- Model choice: mixed fleet beats one big model
- Spending spare API credits ("API 크레딧 활용")

## Model choice: mixed fleet beats one big model

When most of the workload is repeated measurement, log collection, and bulk runs, keep those on
the cheap model and reserve the expensive one for design decisions and reviews — its output is
short and its call count low, so it buys judgment without carrying the token volume. Do not
switch the whole fleet to a single premium model to "simplify"; that pays premium rates for the
bulk work the cheap model already does well. Per-task pins (`--model`) refine this, but a pin
also applies to the task's review run — routing table in `references/kanban-review-loop.md`.
A pin-routing table must name every tier, including the default workhorse (e.g. reviewer-owned
non-design chores → Sonnet), not only the exceptions. Mechanical no-review chores (move/archive
files, reformat, list, summarize logs) go to the cheap **bot** (assign `helper-bot`), not a Haiku
pin on another bot — its SOUL then applies. A quick-answers helper SOUL usually says "hand off
file work", so add a "kanban chores assigned to you" section first (do them, stay in scope, no
logic changes, `kanban_complete`, never `request-review`, `kanban_block` if it needs judgment).
Never route a task that will be reviewed to the cheap bot — the review run inherits the model.
The cheapest tier also misfits user-facing chat that must follow verification markers or
load-first tables: run the skill trigger eval per bot before trusting it there, and when it fails,
present "stronger model (cost) vs narrower role" as the user's decision.

Reasoning effort per stage: without any task pin, each run uses its assignee profile's
`agent.reasoning_effort` (`hermes -p <bot> config get agent.reasoning_effort`), and a review run
is dispatched as the reviewer — so "high only at review" already holds when the reviewer profile
is high and the implementer medium. Recommend keeping design on high (spec defects are a real
share of rejects and cost more loops than the effort saves) and cutting cost via model routing.
The user leans toward high-or-above effort to avoid rework loops; answer that with the rework
numbers (reject + blocked rate per effort) and keep the measured setting when data is
inconclusive. Replay evidence for a Sonnet-class implementer (synthetic hidden-test tasks, ITT):
medium misses latent spec deviations outside the reported symptom (clean ≈0.58), high catches
nearly all of them (≈0.96), xhigh adds only ≈+4%p at ≈2.3× the cost and wall time of high, and
fully specified easy tasks show no difference at any level. Default the implementer to `high` and
keep xhigh as a per-task pin for cards where an unnoticed deviation is expensive. When they want the answer faster or "확실하게/정확히", offer a controlled replay
experiment instead of waiting out a field trial, and have the reviewer review a pre-registered
design before the paid run (see `hidden-test-eval-taskset`). Field vs replay effort comparisons: `references/fleet-design-doc.md` → Effort
(or model) comparisons.

Final checks prefer a separate final-check bot on a different model (see Adding a bot to the
fleet): the reviewer SOUL routes "최종점검" to it as a task with `--assignee <final-bot>
--workspace dir:<project>` and NO `--model`/effort pin. Verify the route end to end on a throwaway
board: a FRESH reviewer one-shot asked only "최종점검해줘" on data with one planted error must
create the task for the final bot (`model_override`/`reasoning_effort` empty, zero
`reasoning_effort_set` events), the worker session's `model` must be the final bot's, and the
report must catch the planted error. Grep every SOUL/AGENTS and the ops docs for leftover
"xhigh final check" and "decides with <model> outside Hermes" wording after switching.

Make the route visible in the thread. The reviewer SOUL must start its reply with a fixed line
for each path: `🔀 최종점검 → <final-bot> (<model>) · <task_id> · 결과는 이 스레드로 옵니다` when
it delegates, and `🔍 reviewer(<model>) 직접 검증 — 최종점검 아님` when it checks inline. Only
the literal trigger word should route. "자세히 검증해줘" stays with the reviewer, because routing
every "verify" to the premium bot makes routine checks expensive. Without the 🔍 line the user
cannot tell which model did the check. Test both phrasings on a throwaway board in fresh
one-shots.

Handoff content: the reviewer's task body (decision at stake, artifact paths, pass criteria from
AGENTS.md, what it already checked) is the default route — fewest tokens, a board record, and no
conversation to anchor the checker on the reviewer's conclusions. Put paths and criteria in the
body, not verdicts, because whatever the reviewer missed is also missing from its summary. Tagging
the final bot in a thread is the quick path: it reads only the last ≤50 visible Discord messages
(never the other bot's tool calls or files), so cost is bounded; no need to shrink the backfill.
Tell the user the reviewer route works only in threads started after the SOUL change, while
tagging a brand-new final bot works in any thread (it has no old session).

The per-task effort route below remains for other uses. A per-task effort is possible: the kanban DB
has a `reasoning_effort` column, the dispatcher adds `--reasoning <v>` to every worker of that
task, and it survives `unblock` — but the CLI and bot tools cannot set it. Call
`hermes_cli.kanban_db.set_reasoning_effort` from a small script (the ops repo's
`kanban_set_effort.py`, run with the Hermes venv). Because it applies to EVERY run of the task,
the final check must be its own task: `create --initial-status blocked` → set effort →
`kanban unblock` (a `ready` task can be claimed before you set it). Prove it offline with
`kanban_db_dispatch._worker_argv(task, ...)` containing `--reasoning xhigh`. Put "only when the
user explicitly asks for a final check" in the reviewer SOUL, and tell the user the trigger is that
word to the reviewer bot in a new thread — a generic "verify carefully", or asking the operator
chat, does not switch effort. When the user reports "I asked and it didn't change", find the turn
in the bot's state.db (`messages` by timestamp → `session_id`), then compare that session's
`started_at` with the SOUL.md mtime and grep its tool calls for the effort script: a thread older
than the rule runs the old SOUL and just does the check inline. Offer two fixes: spell the
procedure out in the message (blocked task → set effort → unblock) so the old thread follows it,
or have the old thread write a handoff doc and continue in a new thread (files, kanban, memory
carry over; only the chat flow does not). The effort-watch alerts (`references/scheduled-alerts.md`) let them
see it apply. Cost: effort raises only the
thinking/output share, a small part of a cache-heavy session's bill.

Switching effort mid-conversation does not invalidate the prompt cache in practice: alternating
high/xhigh/none across turns of one resumed session (`hermes -p <bot> chat --resume <id>
--reasoning <v>`) kept the ~13k system+tools prefix as cache reads every turn. Measure such
claims this way (per-turn deltas of `sessions.cache_read_tokens/cache_write_tokens` in the
profile's state.db) instead of quoting provider docs; `thinking` (on/off/adaptive) and `effort`
are separate API parameters, and Hermes changes only `effort` between high and xhigh.

Token saving: find where the spend actually goes before tuning the final-check path. Sum
`input_tokens+cache_read_tokens` and `cache_write_tokens` per profile and per session over 7 days
from each `state.db`. One long-lived thread typically outweighs everything else, and cache writes
cost about 12× reads, from idle-expiry and prompt rebuilds. The lever is "one job per thread, new
thread when done". To retire a long thread without posting into it, run one resumed one-shot:
`hermes -p <bot> chat -Q -t file,terminal --resume <session_id> -q "write a handoff to
<project>/docs/봇_인계_<date>.md: state, done phases + doc paths, open tasks, decisions/user
instructions, next steps, pitfalls; re-check numbers from files/kanban; write nothing else"`.
Spot-check its numbers yourself, then give the user a paste-ready first message for the new
thread.

Cron jobs are not a model tier: check `cron/jobs.json` per profile before claiming which bot
"does cron". A job's delivery uses its OWN profile's platform credentials — the multiplexed
gateway does not lend a bot's token to another profile's cron. A default-profile job with
`--deliver discord:<ch>` fails preflight (`blocked_config … has no gateway credentials`) when
only the bot profiles hold `DISCORD_BOT_TOKEN`. Create Discord-delivered jobs in a bot profile
(`hermes -p <bot> cron create …`; the job then runs on that bot's `model.default`, or pin with
`--model`), make any skill it uses reachable from that profile (a catalog install lands only in
the chat's profile — link it into the shared skills dir, see Sharing skills across profiles),
remove the failed default copy, then test with `hermes -p <bot> cron run
<id>` and prove delivery from `profiles/<bot>/cron/deliveries.db` (`status=delivered`, empty
`error`) — not from the run's "succeeded" line. Don't copy a bot token into the default `.env`
to fix it: two connections on one token knock each other off.
A `--script` job runs under launchd's minimal PATH: call `hermes` by absolute path
(`shutil.which("hermes") or ~/.hermes/hermes-agent/.hermes/bin/hermes`) and test the script with
`env -i HOME=$HOME PATH=/usr/bin:/bin python3 <script>` before scheduling. A script started by
the gateway also inherits the gateway's `PYTHONPATH`, which points at the gateway runtime's own
site-packages (a different Python minor). A script that execs another venv's python then imports
compiled packages built for the wrong interpreter and dies with `ImportError` (e.g.
`pydantic_core … ArgsKwargs`) — only on code paths that import them, so the job fails
intermittently. Put `unset PYTHONPATH` before the interpreter line in every such script, and
diagnose by running the same command with and without `env -u PYTHONPATH`.
For a timed A/B (effort, model), freeze the baseline window's numbers into the script at start — `insights
--days 7` run on the judgment day only covers the trial week. One-shot schedule = ISO timestamp
(`hermes cron create "2026-11-27T10:30:00" …`).
When the user wants other work by the trial bot to proceed during the trial, isolate it instead of
refusing: run it on a board the comparison script does not read (e.g. the default board, whose DB
is outside the `kanban/boards/*` glob — a newly created throwaway board is inside it, so test runs
during a trial go to a separate `itest-*` profile instead) and add a
line to the script printing that board's run count for the trial bot, because `insights` cannot be
split by board and will include those runs in the cost. Until the judgment, build-and-test only:
do not enable new plugins, apply SOUL wording, change the bot's config/skills, or restart with
workers running — each changes the behavior or failed-run count being measured.
To move implementation off the trial bot, read the candidate bot's SOUL first: a quick-task helper
SOUL typically forbids program logic and `request-review` in kanban, so a code card to it just
blocks. Working fallback: the operator session implements via a `delegate_task` subagent into
`~/.hermes/plugins-src/<name>/` (offline tests, `live_before.sha` taken before any code, no
install), re-run its acceptance commands yourself, then open a review-only card for the reviewer
("fixes come back to the operator, same card, round cap 2").
If the user wants changes live before the judgment, don't just sacrifice the trial: offer a
card-level A/B instead (alternate cards between the two efforts with `kanban_set_effort.py` over
the same weeks), which stays valid while other changes land. The user's preferred rollout for a
bundle of new mechanisms is "build everything → integrated verification on a throwaway board/
profile → pre-activation fixes → final-check bot report → activate all together with ONE
restart" — put the final-check card in the plan from the start (the user expects it and asks if
it is missing); build + verification usually outlasts a 1-week
trial anyway, so the timed trial can often stay as is — say so.
Monitoring/usage reports should be `no_agent` scripts (zero tokens, deterministic);
put a job on the cheap bot's profile with a model only when its output needs interpretation or
summarizing.

## Spending spare API credits ("API 크레딧 활용")

The bots run on the Claude subscription (Claude Code OAuth), so monthly API credits reach only
the components that hold an API key: the separate eval key (`~/.hermes/evals/.env`) and anything
else you find. The user does not want them spent on competition work. Procedure:
1. Inventory key holders by variable NAME only (profile `.env`s, `evals/.env`, hub k8s secrets)
   and prove each key live with the free `POST /v1/messages/count_tokens` (print status and error
   type, never the key). A 401 key silently turns every eval job into a no-op — monthly eval spend
   of $0 in the weekly report is the symptom. New key: open the exact file for the user to paste
   into (never via chat), then re-run the live check.
2. Before proposing a paid experiment, grep the decision doc for a follow-up row (`D<n>-결과`) and
   list the eval results dir (`~/.hermes/evals/<kind>/results/`) — a D-row that says "inconclusive,
   re-run planned" may already have its result and an applied setting.
3. Weekly J1/J2 judge submission stays off until calibration passes (`~/.hermes/evals/b/calib/
   j*_status.json` with `"pass": true`, runbook §12.6). The whole procedure (blind pre-labels,
   batch runner, truncation check, label-scope fix, adjudication, activation) lives in the
   `eval-calib-run` skill — load it rather than re-deriving the order here.
   Price it honestly before asking. The `--dry-run` estimate undercounts Korean J1 prompts by
   about 1.5×. Expect re-runs too: truncated answers and a rubric variant can each add a batch.
   A full J1+J2 calibration costs a few tens of dollars, not the first estimate. Once it is
   enabled, quote the weekly cost from the calibration's real per-request cost: J1 on Opus costs
   about $0.10 per row × the weekly sample size. That is usually the largest recurring use of the
   credit.
   Before promising "I'll run it", check every step has a tool. If a step lacks one, say so and
   propose building it (subagent, tests first) before spending anything.
4. Rank uses as: eval/experiments on Batch API (half price) → small quality upgrades (hub
   summary model) → auth-failure insurance. For insurance, never put the API key in a bot's or the
   default `.env` (the profile may start billing the key instead of the subscription); add it as a
   lower-priority credential (`hermes auth add anthropic --type api-key`, `fill_first`) only with a
   console spend cap and never on the reviewer — pool rotation also fires on 429 rate limits, and
   reviewer-scale traffic would drain the month's credit in hours.
