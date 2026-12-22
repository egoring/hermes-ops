# Writing the fleet design document

## Contents

- Sources to read (read_file/search_files, no approval needed)
- Section order that worked
- Revising
- Revising after a structural change (folder move, rule split)
- Evolving the design from data ("발전시킬 방법")
  - Auditing per-bot config ("설정 체크")
- Turning text rules into enforcement ("규칙을 강제")
  - Building, testing and activating guard plugins
  - Keeping post-hoc eval checks in step with the gate
- Skill routing: recommend → use → self-improve
- Integrated verification before activating a bundle
- Evaluating a change without re-running tasks
  - Judging a past rule change from kanban events (before/after, zero cost)
  - Effort (or model) comparisons: field data vs replay
  - Running eval LLM calls on a separate API key
  - Skill-effect trial harness: blinding and answer keys

The user wants the bot-fleet architecture as a Markdown file with Mermaid diagrams, saved in
the project's `docs/` directory (ask location/format once if not known). Every value must come
from files read this session — never from memory, which has held wrong IDs before (a user ID
recorded as the channel ID).

## Sources to read (read_file/search_files, no approval needed)

| What | Where |
|---|---|
| model, reasoning_effort, discord channel/mention, delegation.model, logging | `~/.hermes/profiles/<bot>/config.yaml` |
| role rules | `~/.hermes/profiles/<bot>/SOUL.md` |
| project rules | `<project>/AGENTS.md` |
| kanban global settings (dispatch interval, failure_limit) | `~/.hermes/config.yaml` → `kanban:` |
| board workdir | `~/.hermes/kanban/boards/<board>/board.json` (`default_workdir`) |
| services | `~/Library/LaunchAgents/ai.hermes.*.plist` |
| dispatcher owner | gateway log line "another gateway already holds the dispatcher lock" |

## Section order that worked

0. Change log (version / date / change / applied-or-pending) + backup paths
1. Overview table + topology flowchart; design principles table with rationale
2. Runtime processes (launchd labels, run command, logs, restart = approval)
3. Per-profile config comparison table (flag odd values like stale delegation models)
4. Rule layers diagram (SOUL always / AGENTS only when cwd is the project), role table,
   role-boundary example requests, shared rules, AGENTS summary by section
5. Kanban pipeline: scale modes, sequence diagram with the bounded review loop, severity
   table, round cap, per-stage responsibilities ending in a DECIDE stage owned by the user
   (plus any external decision model), and a decision-authority table
6. Session & cost operations (fresh session = new channel mention under auto-thread; `/new`
   only inside a thread; kanban workers are always fresh; cache; model-swap procedure)
7. Verification: load checks + numbered behavior tests
8. Known issues table with a Status column (unverified / not done / pending / resolved)
   and "what we deliberately did not adopt" with reasons
9. File map; appendix with any edit that could not be applied (exact patch text)

## Revising

- When comparing against an external agent-team template collection, adopt mechanisms that
  bound cost (severity levels, round caps, scale modes, explicit trigger/non-trigger examples,
  fixed behavior tests) and reject ones that multiply agents on a machine that can only run
  one heavy job at a time. Record both in the doc.
- Apply the adopted rules to SOUL.md files first (backups), then rewrite the doc marking each
  change applied vs pending — never describe an unapplied edit as live.
- When pending items get done later, patch the doc in place: flip the change-log status, strike
  resolved known-issue rows (`~~...~~` + "resolved"), relabel the appendix as "applied, for the
  record", and add a behavior-test results table (test / pass-fail / evidence / how it was run,
  and which tests were left for the user and why).
- `write_file` refuses to overwrite a file this session only wrote; `read_file` it first.
- When the user reports a step that happens outside the fleet (a final decision made with another
  tool/model), put it in the topology diagram as a dashed external node and in the sequence
  diagram as a `Note` after review — the doc must show where the pipeline's authority ends.
- When a project-rule drift is found during behavior tests (a standard stated in one bot's SOUL
  but only vaguely in AGENTS.md), fix it by making AGENTS.md the single explicit source and
  mark the known-issue row resolved.

## Revising after a structural change (folder move, rule split)

The doc drifts section by section, not just in the change log. Grep it for the old path, old
baseline version, `/new`, old AGENTS section numbers (`§1[0-3]`) and model ids, then list every
hit as a table (section / now says / should say) plus "records to add" and show it before
editing. Apply all replacements in one `execute_code` pass that asserts each old string exists
(fail loudly on drift), re-grep afterwards, and commit. Also: add a note that pre-change
change-log rows use the old section numbering instead of rewriting history; replace an
"appendix of pending patches" with a pointer once applied (git keeps it); add a "new project
start procedure" section; keep old test results as a dated subsection. An ops doc about the
fleet belongs in its own ops repo, not inside any project — see `ops-repo-publishing.md`; update
your memory pointer when it moves.

## Evolving the design from data ("발전시킬 방법")

Don't answer from the doc alone — mine the kanban DB first and anchor each proposal to a number.
Scope first: `hermes kanban boards` lists every board with counts, and `kanban list` without
`--board` shows only the CURRENT board (often a finished project) — loop all boards before any
fleet-wide claim ("bot X is never used", "blocked tasks pile up"), or one stale board drives the
conclusions. Don't classify tasks by title keywords alone: "구현 전 — 최종점검" or "구현 검토" are
not implementation; exclude them and spot-read a sample's body/`created by` before calling it a
role violation (user-created assignments mean the rule doesn't match practice, not that a bot broke it).

```bash
q(){ sqlite3 -header -column ~/.hermes/kanban/boards/<b>/kanban.db "$1"; }
q "select assignee,status,count(*) from tasks group by 1,2"
q "select kind,count(*) from task_events group by 1 order by 2 desc"      # changes_requested, crashed, block_loop_detected, protocol_violation
q "select assignee,round(avg((completed_at-started_at)/60.0),1) from tasks where completed_at is not null group by 1"
q "select count(*),sum(model_override is not null),sum(reasoning_effort is not null),sum(workflow_template_id is not null) from tasks"
```

An implementer's normal run outcome is `review_requested`, not `completed` — count both as
success, and attribute `changes_requested` events through `task_id in (select task_id from
task_runs where profile=<bot>)`, because the card's assignee flips to the reviewer.
Count work per profile from `task_runs`, not `tasks.assignee`: `request-review --reviewer`
reassigns the card, so finished tasks show the reviewer as assignee and make the implementer look
idle. Per-run numbers (last 30 days, all boards in one loop):

```bash
q "select profile,count(*),group_concat(distinct outcome),round(avg((ended_at-started_at)/60.0),1)
   from task_runs where started_at>strftime('%s','now','-30 days') group by 1"
q "select profile,outcome,count(*) from task_runs where started_at>strftime('%s','now','-30 days')
   and outcome not in ('completed','review_requested') group by 1,2 order by 3 desc"
# bucket blocked runs by their summary: waiting vs approval-gate vs real decision
q "select count(*), sum(s like '%RUNNING%' or s like '%QUEUED%' or s like '%대기%' or s like '%waiting%'),
   sum(s like '%approval%' or s like '%protected%' or s like '%Tirith%')
   from (select coalesce(summary,error,'') s from task_runs where outcome='blocked')"
# crashes that died mid-wait (error carries the worker's last output)
q "select count(*) from task_runs where outcome='crashed' and error like '%sleep %'"
```

Typical finding: a large share of `blocked` is "job still RUNNING/QUEUED" and many `crashed`
runs died inside an in-session `sleep` poll — fix with schedule-and-wake (see
`scheduled-alerts.md` → auto-wake), not with more retries. `gateway.log` warnings like
"dispatcher stuck" need a per-day count before being called current; a burst on one old day is
history. Before proposing a rule, grep the shared + per-project AGENTS.md for an existing one
(and check per-project files for conflicting wait/poll rules, since they win on conflict).

### Auditing per-bot config ("설정 체크")

Run this from the desktop chat knowing `hermes gateway restart` is refused there (the chat runs
inside the gateway and would die mid-command): stage edits + backups, then hand the user the
restart and the verify commands for a separate terminal, and check the logs after they report.

1. Parse each `config.yaml` with `yaml.safe_load` and print flattened keys (`model.*`, `agent.*`,
   `delegation.*`, `discord.*`, `terminal.cwd`) — `grep model:` mixes `model.default` with
   `delegation.model`, and an opus id there is easily read as the bot's own model (the user once
   believed a bot was switched when only `delegation.model` held the new id).
2. Prove the runtime model per day from the profile's `logs/agent.log`
   (`grep -hoE 'model=claude-[a-z0-9-]+'` with the date prefix, `uniq -c`) — the switch shows as
   the day the counts flip. Diff against `~/.hermes/backups/*/config.<bot>.yaml` to date a change.
3. Compare config mtime with the serving gateway's start time (`ps -o lstart= -p <pid>`) before
   saying a change is live. Effort proof per surface: kanban runs log `'effort': '<v>'` in the
   profile's `agent.log` (DEBUG logging); Discord turns log nothing and `sessions` stores no
   effort, so evaluate what the gateway resolves — Hermes venv, `HERMES_HOME=<profile dir>`:
   `resolve_reasoning_config(_load_gateway_config(Path(<profile>/config.yaml)), '')` (from
   `gateway.run` / `hermes_constants`). A short reply's `reasoning_tokens=0` proves nothing.
   To explain WHY a value is what it is, read the backup folder names
   (`~/.hermes/backups/<date>_<purpose>/`) and the ops decision record before guessing.
4. A `channel_skill_bindings` skill absent from `profiles/<bot>/skills` is not missing — it may
   resolve from default/shared dirs. Check the binding's own evidence (e.g.
   `logs/channel_skill_autoload.log` `loaded=True`, or a `skill_view` in a session) first.
5. Before proposing an effort value, check the provider adapter accepts it (Anthropic:
   `_supports_xhigh_effort` in `agent/anthropic_adapter.py`). For a bot that owns most tasks,
   recommend per-task xhigh (see SKILL.md per-task effort route) over a profile-wide raise —
   profile effort applies to every chore it runs and lengthens runs already prone to stale_lock.
6. `hermes doctor` → `Anthropic API (Illegal header value b' sk-ant…')` means whitespace inside
   the quoted key in `~/.hermes/.env`. It looks harmless while Claude Code credentials are
   auto-detected, but it is the fallback credential — strip it in Python (backup, chmod 600 kept,
   print only length/prefix check) and confirm `✓ Anthropic API` after the restart.
7. Before recommending a SOUL/AGENTS shrink "because it gets truncated", compare `wc -m` with the
   per-file cap (floor 20,000 chars, `CONTEXT_FILE_MAX_CHARS` in `agent/prompt_builder.py`);
   below it, size is a token-cost argument only.
8. Flag asymmetric keys across bots (only one bot with `subagent_auto_approve`, `allow_bots`,
   a different `delegation.model`, two bots now identical in model+effort) as "intended?" questions,
   and update your own memory where it disagrees with the files.

Then `hermes kanban create --help` to see per-task features the fleet never uses (`--model`,
`--skill`, `--goal`, `--max-runtime`, `--completion-contract`) and `hermes kanban --help` for
`stats`/`specify`/`decompose`. Classify causes before proposing fixes: read every
`changes_requested` reason (payload `reason`) and bucket them (real analysis defect / report or
doc omission / UI / spec error). A high reject share made of real defects means review is
working — the fix is a recurring-pitfall checklist in the project AGENTS.md (each pitfall with
example task IDs and the standard helper to use), not a gate script. Check timing before
proposing a decide stage: approval-blocks that stopped once decision authority entered SOUL need
no new stage. For crashes, check `gateway.log` for restarts at the same minute and the worker
log tail; reclaims with `stale_lock` are lost work on long runs (`--max-runtime`, split tasks).
Zero per-task model overrides → a routing rule (see `kanban-review-loop.md`); plus an ops-metrics section with a weekly check, crash triage, a runbook
(post-update checks, model swap, rollback), and splitting current-state from history. Rank by
impact, recommend "classify causes with data first", and hand log-synthesis analysis to the
reviewer bot.

## Turning text rules into enforcement ("규칙을 강제")

Hand the design to the reviewer as a design-only card on the ops board (`--workspace
dir:<ops repo>`, body: why with measured numbers + sources, what to design, "changes 0 / restart 0
/ push 0", deliverable = one new `docs/NN_*.md`, user decisions collected as recommendation +
alternatives). Expect it to re-measure the premise — accept a disproved premise and say so.
Hermes facts that shape the design (v0.23, re-check on upgrade):
- `pre_tool_call` plugin hook can `block`/`approve`/`modify`; a callback exception or timeout
  (30 s) counts as BLOCK (fail closed) — every callback body must catch all exceptions, plus an
  off-switch file and a `warn` mode that only logs `would_block`.
- There is no task-creation hook: cards created by the user/CLI/dashboard cannot be stopped at
  creation. `on_kanban_task_updated` / `kanban_task_claimed` are observe-only. Enforce on the
  BEHAVIOR inside the worker or session (file writes, `kanban_request_review`/`kanban_complete`
  args) instead of on the card.
- `--goal` cannot gate completion: the loop ends without judging once the worker calls
  `request_review`/`complete`, and a judge transport error passes (fail open).
- Kanban workers cannot change task state through the `hermes kanban` CLI, so the kanban tools
  are the only transition path — a tool hook on them is a complete gate.
- SOUL.md is protected: wording changes are drafts the user applies.
Roll out warn-mode first with a numeric promotion rule (false blocks in a reviewed sample,
no rise in crashed/gave_up/protocol_violation runs), and let a repeatedly blocked handoff
pass on the third try with a `bypassed` marker so a gate never turns into gave_up loops.

### Building, testing and activating guard plugins

Build order: the reviewer turns the design doc into implementer cards (one card that creates the
cards, using the doc's card template with a `## 합격 명령` block), chained with `--parent` where
one plugin depends on another, docs card in parallel. Build-only phase:
- Source + tests live in `~/.hermes/plugins-src/<name>/`, outside every profile, so nothing
  loads them. Before a card edits the source of a plugin that is ALREADY live, confirm the
  profile copies are real directories, not symlinks into `plugins-src` (`ls -la
  profiles/*/plugins/`, and sha256 of the live copy vs a frozen fixture) — with a symlink the
  "build-only" edit is activation. After each card, prove "not active" yourself: no `profiles/*/plugins/<name>`,
  no `<name>` in any profile `config.yaml`, no mode files (`~/.hermes/cache/guards/`), then run
  its tests (`python3 -m pytest tests -q`).
- Resolve per-profile paths (logs, `state.db`) from the plugin's own install location
  (`profiles/<bot>/plugins/<name>/__init__.py` → profile dir) or a profile-aware API, never from
  env `HERMES_HOME`: one multiplex gateway process serves every profile with the default home in
  env, so only kanban workers see the profile there. Test both surfaces (worker AND gateway turn) —
  a throwaway-profile verification exercises only the worker path.
- Acceptance = replay against real `state.db` history with a FIXED expected set (which past
  cards/sessions must block vs allow, would_block ratio over the last N sessions) plus p99 latency
  < 20 ms. A reviewer mutating the code and counting caught mutants is a good extra signal.
- When the reviewer blocks before creating cards because the doc's numbers disagree with the
  records, re-derive the disputed count from `state.db` yourself, then relay the user's A/B as a
  card comment + `unblock`, and fold the doc correction into the docs card.

Gate pitfalls found by replay (design these in from the start):
- A background terminal call (`background=true`, trailing `&`) returns `exit_code: 0` when it
  STARTS — treat it as no exit code and link it to the later `process` wait/poll result, or an
  unfinished test run counts as passing evidence.
- Resolve relative write targets against any `cd` earlier in the same command, not the process
  cwd, or scratch probes count as project code writes.
- Stored tool results in `state.db` can carry appended text after the JSON (LSP diagnostics,
  compaction notes) — parse with `json.JSONDecoder().raw_decode`, not `json.loads`.
- Split shell segments quote-aware: `sed -i 's/a;b/c/' x.py` must keep its target, or real
  code edits are missed and stale evidence looks fresh.
- Compaction can duplicate a tool-result row; when several pending candidates share one
  process id, link the first instead of refusing, or a storage artifact blocks a legit command.
- Exact command matching must ignore a trailing `# expect: N` comment copied from the card.
- Don't match evidence commands literally. Workers quote them abbreviated (`… ; …`, `<tmp>`, `(own files)`, `x6`) or ran them inside a longer chained command. Match on the script path / key token instead, or every handoff reads "no run record" (a warn window had 17/17 such false blocks).
- Read the inner exit code when the command chains `; echo rc=$?`: the tool's exit_code is the echo's 0, so comparing it to the worker's correctly quoted inner rc flags a true claim as a mismatch.
- Scope "re-run after the last code write" to files the command actually reads. A later write of a test file or a results JSON must not invalidate an unrelated status query or another script's run.
- Allow-lists built from the profile home break the same way as log paths on gateway turns. With the default home in env, the bot's own `profiles/<bot>/cache/scratch` falls out of the allow-list, so its verification probes count as code writes (would_approve). The `scripts/` rule also stops matching.
- `state.db` stores assistant text AFTER `transform_llm_output` plugins ran, so a replay of what an
  answer-side guard saw/removed must read the original lines from that guard's own log (joined with
  the session's loaded-skill list from `state.db`); replaying `state.db` alone always shows 0 hits.

When the implementer blocks with "measured ≠ expected because the spec has a gap", it must not
edit the expected value. Decide by the rule: never let a storage artifact block real work; accept
widened detection when the new hits are listed and verified as true positives, re-baseline those
numbers, and add a hard gate that the replay would_block ratio does not get worse.

A false-positive fix round after a warn window (the window's would_block share is too high):
1. Write the card in this order. First label every would_block row of the window as true miss or false positive from the session's tool calls. Store the labels in a fixture keyed by row identity, so a growing log can't shift the denominator. Only then fix.
2. Bucket the candidate causes by command shape before writing the card. New project types bring new shapes. Web projects brought `node x.mjs`/`npx`, runner scripts (`run_all.sh`) that call checks indirectly, `curl` URLs, and pipes. Prose-style evidence commands stay blocked; the worker has to write them properly.
3. Acceptance replays BOTH the new window and every older replay set. Assert exact row sets, not just counts: `old == {…}` and `new == old | {verified new rows}`.
4. A fix often closes a loophole and newly blocks an old row. Verify that row yourself in `state.db` (write → run → edit → no re-run). If it is a true miss, relay the decision to raise the old bound by exactly that row (see `kanban-orchestrator` → human-in-the-loop). Never loosen the new per-file rule to get the old number back.
5. After approval, install in warn mode:
   - Back up the live `__init__.py` and `cmp` it against the frozen pre-fix fixture.
   - Copy, then `cmp` src vs live.
   - Check zero running/ready cards, then have the user restart.
   - Re-observe for 3 days, then decide on enforce.
   - Reviewer 🟡 leftovers become one follow-up card (source + tests only). Create it after the restart.

Activation (only after any A/B trial on the same bot has been judged): ship the instruction and
its gate together — apply the SOUL wording that tells the bot to produce the evidence on the
same day the evidence gate goes to warn mode. A replay where nearly every session fails
"evidence missing" means the instruction is absent, and warn logs collected then are useless.
Then the role guard in warn mode, restart (user, zero workers), warn for ~3 days, and promote to
enforce only after the replay-found fixes are merged.

### Keeping post-hoc eval checks in step with the gate

Eval code checks that "re-measure the gate's rule after the fact" (K1/K3 in `~/.hermes/evals/bin/eval_kchecks.py`)
drift silently every time the gate gets a false-positive fix round: the gate gains token/fragment
matching, `rc=N` exits, "script really ran" conditions, and the eval check keeps the old literal rule.
The symptom is a parity test (`test_k3_agrees_with_evidence_gate_e2`) failing for weeks, and a weekly
mismatch rate that mostly measures the old gate's false positives.
1. Add "run `tests/test_eval_kchecks.py`" to every gate fix card's acceptance. A gate change that
   breaks eval parity is not finished.
2. When parity breaks, decide which side is right before touching code. Build a minimal
   case plus a control that differs only in the disputed feature (e.g. `echo a # expect: 0 && echo b`
   vs `echo a && echo b` — `#` starts a shell comment, so the gate's pass is correct). Only a
   gate pass on the control would be a fail-open bug.
3. Fix the eval side by loading the gate's own functions, never by copying them:
   `evallib.load_gate_rules()` exposes them by `getattr(mod, "_name", None)`, and the check falls back
   to the old rule when a name is missing. Load the matcher, the exit reader, and the record builder
   together (`_item_cands`, `_record_exits`, `_exit_masked`, `_record_extras` with the shell cwd =
   workdir > previous result's `cwd`). A matcher without the record fields (`rcs`, `xcmd`, segments)
   is only half the parity.
4. Measure the definition change before shipping it. Run the check over the whole history
   into a separate `--out <backup>/before|after` folder (never the live `b/`). Count flips by direction,
   bucket fail→pass by matching stage, and diff every other check (only derived cross-tables such as
   K7 may move). Open each pass→fail row's session yourself: a mention inside a heredoc doc write is
   not a run.
5. Recompute only the current report-week windows in the live `b/k_checks.jsonl` (`--day`, same-window
   rows are replaced), after copying the file. Leave earlier weeks as reported. Write the definition break into the eval
   design doc's check table and the status memo ("W<n> 이전 수치와 직접 비교 금지"), so the next weekly
   report is not read as a sudden improvement.

## Skill routing: recommend → use → self-improve

The user's goal is "the right skill gets recommended and the bot chooses to use it", not "skills
get loaded". Forcing (`kanban create --skill`) makes the load rate 100% and proves nothing; keep it
as the last resort for a skill that is still skipped after recommendation. Success metrics:
recommendation precision/recall, use rate after recommendation, and outcome (reject rate A1,
first-review pass A2) — never the raw load rate.

Diagnose first (SKILL.md → "Bots skip installed skills", step 0), then combine:
- **Recommend in kanban**: run the recommend hook for workers, querying only the card title,
  one-line summary and scope section — whole card bodies are full of boilerplate ("근거 문서")
  that swamps keyword scoring, the same reason keyword-based card-type classification put
  ~97% of cards into "docs".
- **Designer recommendation**: the card author writes `추천 스킬: <name> — <why>`; the person who
  scoped the task is the best recommender. Make the card type an explicit field at creation;
  never infer it from the body.
- **Comply or explain**: a recommended skill is loaded, or a one-line reason for not using it goes
  into the completion evidence metadata — not forced, but not silently ignorable.
- **Review feedback**: the reviewer marks "missed skill X / unnecessary skill Y" in the review,
  which becomes the strongest label.
- One source of truth: extend the SOUL load-first table into a routing table (type → skills,
  acceptance template, review checklist) and check SOUL against it with a script, so two tables
  cannot drift.

Self-improvement loop (scripted, LLM-free except medium-risk proposals):
1. Ledger per card/run: recommendation source, skills recommended, loaded?, non-use reason,
   reviewer's missed/unnecessary marks, rejected?
2. Signals: recommended→loaded→passed (weak +), recommended→unused+reason (false-positive
   candidate), not recommended→self-loaded (recall miss → trigger candidate from the title),
   reviewer "missed" (strong miss), "unnecessary" (strong false positive).
3. Weekly aggregation: precision/recall/use-after-recommendation per skill and trigger.
4. Apply by risk: low (trigger words, synonyms, weights, per-profile exclusions) = automatic,
   only after a replay on past labelled cards shows recall up and precision not down, max ~3
   changes/week, versioned in git; medium (skill description "Use when", routing-table rows) =
   reviewer card → user approval; high (skill content, add/remove) = human.
5. Guards: ~20% control cards on the previous rule version, auto-revert when next week's metrics
   drop, record-only for the first two weeks before any auto-tuning.

Stacking several behavior changes in one window makes reject-rate movements unattributable.
The user's rollout is still "build all → integrated verification → activate together with one
restart", so don't serialize activation to fix this — attribute instead: the routing loop's ~20%
control cards isolate its effect, and a card-level A/B covers effort. Warn the user when new
mechanisms pile up faster than data comes in, and propose a freeze on further additions until the
measurements read out.

## Integrated verification before activating a bundle

When several build-only mechanisms (guards, routing hook/ledger, eval pipeline) must go live
together, give the reviewer ONE design card that writes a local-only `docs/NN_통합검증.md` and
creates 3–4 implementer cards, with open decisions marked "provisionally adopted" so the build
never waits on the user. Seed it with the carry-over checklist and have every item classified:
verify now / fix before activation / observe after activation / defer. Layers to require:
1. All test suites in one pass, sync/routing checkers in check-only mode, py_compile on the
   oldest interpreter the scripts claim. Never run pytest while an eval batch uses the same tmp root.
2. Co-load: install EVERY new plugin/hook in warn/record mode into throwaway `itest-*` profiles at
   once — load errors, two plugins on one hook event, summed per-turn latency p99.
3. End to end on a throwaway board with 4–6 sample cards chosen to trigger each warning (no-evidence
   review request, reviewer writing code in kanban, a title that should get a skill
   recommendation, a docs-numbers card): expect warn logs + ledger rows, zero blocks, zero failed
   runs, no new gateway ERRORs.
4. Minimal real eval calls on the eval key only, with a hard $ cap read from the eval ledger.
5. Each cron wrapper run once by hand, unregistered (stdout, exit code, quiet-hours effect).
6. A rollback drill on the test profiles, ending with zero traces.
7. The activation runbook: one ordered table of commands, checks and rollback, with a single
   restart preceded by a "zero running workers" check.
Protect live state in the card: test cards never go to a bot under a running A/B — comparison
scripts that glob `kanban/boards/*/kanban.db` include any new throwaway board (only the default
board's `~/.hermes/kanban.db` sits outside that glob), so isolate by PROFILE, not by board; check
that tools iterating `profiles/*` (routing/SOUL checkers, skill sync) give unchanged live results
with the test profiles present; copy no Discord token; and if dispatching to a new profile turns
out to need a gateway restart, the card blocks for the user instead of restarting.

Running it:
- The human step between the measuring cards (create test board/cards, live eval calls, unblock
  the next card) runs from the operator session as `terminal(background=true, notify=true)` with a
  console log — workers cannot run `hermes kanban` writes, and an eval runner that waits for zero
  workers would wait on its own worker. Make the script stop (not continue) on any live-guard DIFF
  and leave the next card blocked.
- Live-guard DIFFs from the scheduler itself are expected noise, not leaks: a one-shot cron firing
  or a repeat cron reaching its count flips `enabled/state` in `jobs.json`; quiet-hours emitters
  add/remove `cache/quiet_hold/*.jsonl`. Confirm the job's `last_run_at`/schedule read-only, keep
  the old baseline, re-snapshot, rerun; tell reviewers the cause in a card comment so the DIFF is
  judged, not "fixed". Compare `auth.json` by structure, never raw hash (it is rewritten on live turns).
- If the script dies mid-way on its own bug, don't restart from the top (it would redo live calls
  and card creation): back up the original, fix the line, and build a resume script from the
  original's header + the remaining step ranges with the already-known ids filled in; record the
  stop cause and resume point on the next card.
- Shell pitfall in such scripts: write `${i}` when a variable is followed by non-ASCII text
  (`수거 ${i}회`) — under a UTF-8 locale bash reads the following bytes as part of the name and
  `set -u` kills the run with `unbound variable`.
- After the verification cards, one "pre-activation fixes" card bundles every must-fix finding
  (reviewer splits it into 1–2 implementer cards), then a final-check card to the final-check bot
  (read-only, advisory: go / conditional go / hold, per-layer table, runbook gaps, user decision
  list) before the activation date. Final checks typically find runbook gaps the reviewers did
  not: no dispatch freeze while activating (pause wake crons, ready/running = 0), a hot-reloading
  `plugins enable` needing its own zero-worker check, and SOUL wording that was never tested in
  its final combined form.

Activation day (executing the runbook from the operator session):
- Run every pre-restart step in one turn once the user says go, stopping only for the SOUL gate:
  re-run `soul_patch_build.py check --expect base` right before writing (live SOUL may have moved),
  ask approval with ONE clarify carrying a one-line summary per bot, copy the prepared
  `<bot>.SOUL.after.md` files, then `check --expect after`. End the turn with the restart command
  for the user's terminal plus the Discord action you need from them for the post-restart check.
- Re-derive the freeze list that day, not from the prep table: list every profile's agent crons
  (`cron/jobs.json`, `no_agent` false) whose `next_run_at` falls inside the freeze window and pause
  them with the card-mutating ones — bots keep creating crons after the table is written, and a
  turn landing on half-enabled guards pollutes their warn logs. Resume them in the unfreeze step.
- `hermes kanban boards rm <slug>` leaves a tombstone `boards/<slug>/board.json` with
  `"archived": true`, so `test ! -e boards/<slug>` fails after a correct cleanup. Check the board's
  absence via the `boards list` name column and the missing `kanban.db` instead; tar the profiles
  and copy the board DB to a dated backup before `profile delete -y`.
- Install plugin copies with `rsync -a --exclude tests --exclude __pycache__ <src>/ <profile>/plugins/<name>/`,
  prove with `diff -rq -x tests -x __pycache__`, and run each source suite just before — suites
  grow after the verification report, so quote the fresh pass count.
- Fold every pending config value (effort decision, curator flags) into the same pre-restart pass,
  edited with an exact-count Python replace and a `yaml.safe_load` check, so one restart carries the
  whole bundle. If the runbook leaves a value undefined (e.g. a cron alert target), pick the shared
  ops channel and say so in the report rather than stopping.
- After the user's restart, prove the bundle from logs, not from `plugins list`: new launchd pid,
  one `discord connected (profile: <bot>)` per bot, ERROR count since the start line, and per profile
  `logs/agent.log` lines for each new plugin (`capability_check plugin=<name>`, `Wired native
  handlers`). `capability=tools.override decision=deny` is normal for hook-only plugins (old,
  working plugins log it too). Prove a changed effort from a real run's request, not the config:
  `'output_config': {'effort': '<v>'}` in that profile's `agent.log` DEBUG request options. Filter on timestamped lines (`grep -E '^2026-MM-DD HH:M'`) — an awk
  date range also passes undated traceback continuation lines from old errors.
- Post-restart behavior check = ONE minimal coder card on scratch (tiny function + a one-line
  `## 합격 명령`, finish with `kanban_complete` carrying `metadata.verification`, "답은 한국어로
  쓴다"), body in a file under `~/.hermes/ops-notion/`. `kanban create --max-retries` must be ≥ 1;
  if a create call errors, query the DB for the title before retrying so no duplicate card lands
  inside the freeze window. Pass `--board <slug>` explicitly — without it the card lands on the
  CLI's CURRENT board (often a project board), and a waiter polling `~/.hermes/kanban.db` never
  sees it; read status with `hermes kanban show <id>` (board-agnostic) or that board's DB. Wait on
  it with a background terminal + notify (foreground caps at 600 s), and meanwhile do the
  change-ledger step and ask the user for the Discord-side check.
- Read a guard's log conditions in its source before telling the user what a live probe will show.
  role-guard writes rows only for code-file writes, `kanban_create`, and terminal commands matching
  its write patterns (`sed -i`, `tee `, `cat >`, `git apply`, `git commit`), so a Q&A turn or a
  read-only command (`hermes --version`) leaves 0 rows — probe with `echo probe | tee $TMPDIR/x`,
  or let the warn window collect rows.
- Look for plugin logs in BOTH homes: in a multiplex gateway, Discord/desktop turns run with env
  `HERMES_HOME` = the default home, so a plugin that builds paths from `HERMES_HOME` logs to
  `~/.hermes/logs/<name>.jsonl` on gateway turns and to `profiles/<bot>/logs/` only in kanban workers
  (separate per-profile processes). Warn-window counts must sum both; a `<HERMES_HOME>/state.db`
  fallback lookup opens the DEFAULT profile's DB on gateway turns — fix that before enforce. After unfreezing, a
  catch-up wake may unblock a `scheduled` card that immediately re-schedules itself (still waiting
  on its external job); that is the wait rule working, not a stray run.
- When the bundle changes a plugin's behavior that a bot-authored skill describes (limits, error
  codes), fix that skill line in the same pass (backup first), taking the error names from the
  installed plugin source (`grep '"error":' plugins/<name>/*.py`), not from memory.

## Evaluating a change without re-running tasks

A re-run benchmark (N past tasks × 3 trials in an isolated HOME) is the most direct test but
costs N×3 full runs per arm plus an A/A noise run. With an `oauth`/subscription credential the
real limit is the shared usage quota of the live bots, not dollars — state both. Offer cheaper
alternatives, in this order:
1. Existing metrics before/after (zero cost): reject rate, reject-reason class, rounds,
   failed runs — per week and per project, attributed by `task_runs` (first-run profile).
2. Trace scoring of real runs: deterministic checks over `state.db` messages/tool calls (gate
   re-run after the last edit, evidence present, skill loaded, probes left in project dirs) plus
   an LLM judge only where meaning is needed (e.g. document numbers vs the session's actual tool
   output). Calibrate the judge on a human-labelled sample; binary verdict + short reason.
   Warn-mode guard logs are already this kind of evaluation.
3. Short fixed problems (1–3 turns) for skill on/off comparisons — repeatable and cheap.
4. A reduced re-run (few tasks × 2) only for big changes such as a model swap.
A skill A/B is a case of the eval set; fold it in rather than listing it separately.

### Judging a past rule change from kanban events (before/after, zero cost)

Use this for item 1 when a metrics doc promised "compare again in a week" (it usually never ran).
1. Anchor the change time to the exact commit/apply time (`git log -S '<rule heading>' -- AGENTS.md`),
   not the decision date. Windows: N days before vs now; report both lengths.
2. Read `task_events` from every board DB incl. the default board (`~/.hermes/kanban.db`), opened
   `mode=ro`. Classify from payloads: `crashed.worker_output` (last output, e.g. `sleep N`≥30 /
   polling = died waiting), `blocked.reason` (external wait vs approval/decision vs other —
   check approval words first), and count the event the rule SHOULD produce instead
   (`scheduled`) as mechanism evidence.
3. If the baseline's original query was not saved, never compare new counts to the old doc
   numbers — define the rules once and apply them to both windows; save the script next to the
   ops scripts and the result into the metrics doc under the promised-comparison line, so the
   next judgment reuses it.
4. Normalize per 100 `spawned` runs. Then redo it per board for boards present in BOTH windows
   (boards start/end between windows) with a Fisher exact test; a fleet-wide drop that vanishes
   within boards is board mix.
5. Exclude look-alikes: `blocked` with reason `initial_status` (cards created blocked) is not a
   wait. A drop in ALL crashes across a Hermes update is not the rule's effect — claim only the
   rule-specific class.
6. Verdict = improved / worse / inconclusive, scoped to the bundle that went live together
   (rule + its cron the same day are one bundle). Résumé-style lines quote only these measured
   numbers.

### Effort (or model) comparisons: field data vs replay

Field before/after comparison (one profile, effort A week vs effort B week):
- Break runs down per board for both windows before reading anything — the task mix shifts
  between weeks (a board present in one window and absent in the other), so time/reject deltas
  are confounded. Report a small reject-rate gap as "no difference detectable", never "same
  quality", and never imply a level that was not run (e.g. `high` when only medium/xhigh ran).
- While the trial bot is frozen for other work, its data stops accruing: count its runs per day
  per board (`task_runs where profile=<bot>` grouped by date) before telling the user to wait
  for the judgment date — if only a few runs/day trickle in, end the trial early.
- `insights` $ on a subscription credential is an estimate, not the bill; the real constraints are
  the shared quota and wall time. Its `--days 7` window also straddles the trial start.
- When the data is inconclusive, recommend keeping the already-measured setting over switching to
  an untested level on an activation/restart day (it would be confounded with the other changes).

Replay experiment (same cards × effort levels, isolated HOME, eval key) — check the candidate
pool BEFORE building the harness:
- Real cards rarely carry machine-checkable `# expect: N` acceptance commands, and after
  excluding network/GPU/untracked-data/absolute-path/push cards the reproducible remainder tends
  to be sub-minute doc edits — every arm scores at ceiling and the experiment answers nothing.
  Print the remaining candidates' original durations and reject history first; if they are all
  trivial, switch to synthetic tasks of realistic difficulty with hidden tests (reviewer checks
  difficulty) rather than running the matrix. Hidden tests mined from real commits need commits
  that touch tests — check `git log --name-only` for that share first.
- Materialize each pre-task state with `git archive <commit> <subdir> | tar -x` into scratch;
  never `git worktree add` (writes into the real repo's `.git`).
- Put trial HOMEs outside `~/.hermes` (e.g. `/tmp/evals/<exp>/…`): a HOME under
  `~/.hermes/cache/scratch` is resolved as the default profile and the child exits with
  "host gateway already serves 'default'" before any API call.
- Set only `agent.reasoning_effort` in the trial config and delete `agent.reasoning_overrides`
  (it wins); record the resolved provider effort per trial row.
- Pilot exactly one trial, re-set the cost estimate from it, and show the full-run command +
  projected cost to the user before scheduling the matrix.
- Synthetic hidden-test task building, calibration, pre-registered analysis (power simulation,
  ITT, block plan, ordered decision rules) and safe overnight launch: `hidden-test-eval-taskset`
  skill. Expect card-sized, fully specified tasks to sit at ceiling even at medium effort; the
  measurable difference is thoroughness on latent spec deviations, so report the effect scoped to
  that task population.

### Running eval LLM calls on a separate API key

When the fleet runs on a subscription credential, put judge/eval calls on a separate
pay-as-you-go key so they never draw from the bots' shared quota (and get a real bill, a console
spend cap, and Batch pricing):
1. The user creates the key in the console (choose the "use an API key" option, not the CLI-login
   ones — those store a machine login that the env-file flow below never reads) and sets the
   monthly spend cap there.
2. Prepare the slot for them: `~/.hermes/evals/` (700) with `.env` (600) holding
   `HERMES_EVAL_ANTHROPIC_API_KEY=` and `open -e` it. **Never put it in `~/.hermes/.env`
   `ANTHROPIC_API_KEY`** — that variable is the fleet's credential, so replacing it moves every
   bot onto the paid key.
3. Verify without printing it: `scripts/check_eval_key.py` (prefix class, not the subscription
   `sk-ant-oat` form, sha256 differs from the bot key, `models.retrieve` for each judge model id,
   one `max_tokens=5` call). Console keys can carry a prefix other than `sk-ant-api` (e.g.
   `sk-ant-usr`); when the live calls pass, confirm the origin with the user and accept it rather
   than demanding a new key.
4. Eval processes read the key from that file into their own environment only, and unset
   `ANTHROPIC_TOKEN`/`CLAUDE_CODE_OAUTH_TOKEN` (they route to the Claude Code credential path,
   which can rotate the bots' token). Single-turn judges call the Anthropic SDK directly with
   Message Batches (50% off) and a cached rubric — no Hermes tool plumbing needed; skill-on/off
   trials still go through `hermes chat` in a temp HOME with the key in env.
5. With the quota no longer shared, drop night-only scheduling; keep "stop on 429/overloaded" and
   a token/$ ledger from the SDK usage fields.
6. Build cards for the eval code forbid real LLM calls (mock client / fake `hermes` only); the one
   allowed live call is `check_key` once. Verify "no spend" yourself after each card: no
   `ledger*.jsonl` under `~/.hermes/evals`, and the key is read only from the eval env file
   (grep the new `bin/*.py` for the variable name; nothing opens `~/.hermes/.env`).

### Skill-effect trial harness: blinding and answer keys

Put these in the harness cards from the start; reviews found each one only after a build round:
- Nothing that names the arm (on/off, skill id, problem id) may appear in HERMES_HOME, cwd,
  TMPDIR or any trial path: Hermes writes the scratch dir and profile home into the system prompt,
  so `home-on`/`home-off` tells the model its condition. Use `trials/<seq>-<random>/{home,ws,tmp}`,
  fresh per trial, moved to results and deleted after, with an arm-word scan of the built prompt.
- Per trial: fresh HOME, skills as copies, tool + child-env allowlists, eval-folder access =
  trial invalid, invalid rate reported per arm (an arm-skewed invalid rate biases the comparison),
  in-trial budget check.
- Answer keys: probe the scorer with the CORRECT answer for every problem before any real run — a
  key that marks a true defect as "not a defect" penalizes the right finding (e.g. ×0.8 per
  off-key red). Fix the problem text or the key, keeping the defect-type totals unchanged, and
  check that no key text crosses into what the model is sent.
- A `hermes chat` child in a temp HERMES_HOME starts its own `--idle-exit` runtime gateway
  (launchd `com.nousresearch.hermes.runtime.<hash>`, minutes of idle life) that holds logs and the
  kanban dispatcher lock, so the trial-folder delete fails and an isolation check halts the batch
  after trial 1. Per trial: stop the daemon whose HERMES_HOME is that trial home (TERM, then KILL),
  remove only its runtime label, then delete with retries; keep a failed delete as a hard stop.
  Never use `hermes gateway stop` for this — it resolves the installed host service first and can
  take down the live fleet. Pre-checks must scan `$TMPDIR/evals/...` as well as `/tmp` and look
  for leftover runtime labels; the runner should also remove its own empty run root.
- Batch-level before/after checks on live files must use identity fingerprints (pool entry id,
  label, source, auth type, secret fingerprint), not raw `auth.json` sha256 — any live bot turn
  rewrites `updated_at`, invalidating every batch during normal operation.
- Read the first real pair before any big batch: ON and OFF both at ceiling means the problem
  cannot discriminate (replace it per the design's pilot-score band); OFF arms disable only the
  target skill, so the model may self-load a sibling (e.g. code-review) and the measure becomes
  the marginal effect — state that in the report; `-s` preloads are ephemeral and absent from
  `state.db`, so the runner must record its own skill-load evidence per trial. Real per-trial cost
  was ~10× below a whole-session estimate — re-set the cost estimate from the first real trials.
- Claim extractors: commit hashes may be all-digit or all-letter; a "must mix digits and letters"
  filter drops them and makes hash-dependent tests flaky. Pin `GIT_AUTHOR_DATE`/
  `GIT_COMMITTER_DATE` in such tests — repeated runs within one second reuse the same hash.
