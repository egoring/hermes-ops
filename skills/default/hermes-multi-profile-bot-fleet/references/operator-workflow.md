# Operator workflow: bot tasks, health checks, reporting details

Moved verbatim from SKILL.md. Read when acting on blocked/delegated kanban cards, running a full health check, subscribing to card completion, or reviewing outside advice/articles.

## Resuming from a handoff memo ("00_현황.md 읽고 이어서")

The memo is a claim list, not state. Before doing any of its next steps:
0. In the FIRST check batch, before your first reply, check whether THIS chat is the new session
   the memo's "지금 / 사용자" rows ask for (this
   session's first user message in `state.db` `messages` = the memo's resume phrase), and look for
   the artifacts those rows produce (e.g. `<project>/docs/세션인계_<date>.md` with mtime). If they
   exist, mark the rows done in the memo — re-listing finished user steps as to-dos makes the user
   answer "이미 했는데?".
1. Re-check every row of its status table in ONE batch against live state: `git status -sb` +
   `git log --oneline -3` per repo (and `git remote -v` — a repo with no remote is "local only",
   not "unpushed"), uncommitted changes the memo doesn't mention, PIDs via `lsof -t
   ~/.hermes/gateway.sock` + `ps -o etime`, cron/state files it cites.
2. For the next dated judgment in the memo, open the logs it will use now and check their
   schema/location (see `agent-change-impact-evaluation` → Pitfalls) so the plan is feasible
   before the date arrives; write the interim counts into the memo.
3. Fix the memo in place (patch tool) — corrected row + evidence command; mark unknowns 미확인.
4. Split remaining items into user-only (new chats, Discord threads, restarts) vs yours; run the
   gate (leak scan) for anything pending a push, then ask ONCE with the exact commands. On
   "진행해줘", execute, verify (`git status -sb` == origin), and update the memo row again.

## Handing off to a new session ("새 세션으로 진행하기 위한 순서", "오래된 세션 옮겨야 돼?")

Decide per session, from numbers, whether a move is needed:
- `~/.hermes/scripts/session_bloat_watch.py --dry-run --no-discord` lists open sessions over the
  threshold (calls, avg k tokens per call). Its average is cumulative from session start, so it
  lags any compaction change — don't read it as "compaction failed".
- Check which profiles have `compression.idle_compact_after_seconds` (grep each `config.yaml`,
  incl. default). A profile with it doesn't need thread moves; prove the effect with
  `~/.hermes/scripts/perf_review.py --dry-run` (resume-after-idle context median, compaction count).
  The default profile (desktop operator chat) without it only compacts at the context ceiling, so
  recommend a new chat at a topic change rather than a config edit (desktop chat runs inside the
  gateway, so a config change may need a restart).

Operator-side steps before telling the user to switch:
1. Repos clean and equal to origin (`git status -sb` per repo); push or list anything pending.
2. Check the first real run of every cron enabled in this session: read the newest file in
   `profiles/<bot>/cron/output/<job id>/` and the artifact it should create. `last_status: ok`
   hides skip paths that exit 0 (`LOCKED`, `STOP`); fix and document before handing off, or the
   new session inherits a silently dead job.
3. Back up the local-only memo, then prepend a dated `## 0. 새 세션 시작점 (<date time> 기준, 이 절이 최신)`
   block above the stale sections: one line naming the closed session and saying older sections
   are dated; a state table `항목 | 지금 상태 | 확인 방법` (repos, crons with next run, spend,
   recent decisions); a date-ordered to-do table `날짜 | 할 일 | 누가` incl. pending approvals and
   skipped questions. Append the usual log row too. Don't rewrite the whole memo.
4. Reply with one table `# | 할 일 | 누가 | 상태`: your rows ✅ done, the user's rows = stop using
   this chat (no deletion needed), open a new chat in the Hermes app, type the exact resume phrase
   (`~/hermes-ops/docs/00_현황.md 읽고 이어서`), and what the new session checks first.

## Operator vs bot work split — acting on bot tasks

The reviewer bot also unblocks and re-scopes tasks on its own. Before the operator acts on a blocked task, read the events and comments that came after the block: `hermes kanban --board <b> show <id>`, or `task_events` with `id >` the block event's id. It may already be unblocked and running under a new comment that overrides the body (e.g. "write a draft, not the file"). If the operator acted anyway, report the overlap and reconcile the two outputs; do not re-run `unblock`.
When a card blocks on "the design and the data disagree, decide A/B", re-check the bot's evidence
yourself (read-only `state.db`/`task_events`) before relaying the choice, then deliver the user's
decision as `hermes kanban --board <b> comment <id> "사용자 결정: …"` followed by `unblock` — the
resumed run reads the comment as the newest instruction.
Restart ownership on cards: when a bot writes on a card that IT will restart the gateway once workers
are idle, post a correction comment — the user restarts from their own terminal, then the operator
wakes the card (`unblock`; a `WAIT=user_approval` park is `scheduled`) and the bot re-measures. Hermes'
terminal guard rejects any command whose text contains the restart phrase, even inside a comment
string, so write the comment to a scratch file and pass `"$(cat <file>)"`.
When you make a change that shifts a metric a parked card is measuring (dropping tables during a 24 h
disk-growth window, cleaning logs during a rate count), record before/after numbers and post them on
the card with how to adjust the baseline; otherwise the bot's verdict compares across your change.
When the user has delegated a build ("끝나면 알려줘"), decide purely technical blocks yourself —
e.g. the spec's test input is impossible (stored data is post-transform) and the bot proposes an
equivalent input with the expected values unchanged, or an existing test breaks only because of
the card's intended new behavior and the bot proposes a one-line test fix (grant exactly that
line, nothing else) — with a rationale comment + `unblock`, and report it afterwards. Still escalate anything that changes scope, rules, expected values, or
activation. For routine "handed off / completed" notices during a delegated build, reply with a
one-to-three-line status, not a full report; save the full write-up for the end.
The reviewer spawns follow-up cards from its 🟡 findings (and separate bug cards from inside a
review — check `created … by` / `creator_task_id` in `show`): after each completion, find new cards
(`kanban list | grep -v done`) and `notify-subscribe` them, since only subscribed cards report back.
When follow-ups keep multiplying (several per bundle, the same component re-hardened twice), propose
ONE freeze rule and, on the user's OK, post it as a comment on EVERY still-open card of the bundle
(reviewers read card comments at review time): 🔴 → reject to the same card as usual (round cap
unchanged); 🟡/🟢 → don't fix, list at the end of the review summary as `[통합검증 이월] n. issue —
how to check`; out-of-scope must-fix → `kanban_block` with the reason (user decides), never a new
card. After each completion, append its carry-over items (plus older deferred 🟡 with no card) to
one checklist file (`~/.hermes/ops-notion/integration_carryover.md`) that seeds the integrated-
verification card, and flag items that would corrupt a measurement (judge false positives, wrong
answer keys) as "fix before first real run".

## Reporting to this user — notifications, outside advice, research

When the user says "끝나면 알려줘" about a kanban card and wants to be TOLD (they may be away from
the desktop), prefer a zero-token card-status cron that posts to the alert channel: a script reads
the card's `status` (DB `mode=ro`), posts one line per transition (🔎 review, ✅ done, ⛔ blocked
with `payload.reason`, done/blocked with a mention), stores `{status, final}` in a state file
seeded with the CURRENT status so the first run is silent, and goes quiet after done. Register it
`--no-agent --deliver local`, name it "…(끝나면 삭제)", test with a mocked `_notify.send` (one
send, then silence), and remove the cron when you report the result. Tell the user where the
alert will appear. Watch the card's parents too: at the review round cap the reviewer splits the fix
into NEW cards linked as parents (`task_links.child_id = <card>`) and parks the original as `todo`,
so a watcher on the original alone misses the blocked follow-up that actually needs the user. Each
run, re-read `SELECT parent_id FROM task_links WHERE child_id=?`, track `{id: status}` per card, and
go final only when the original is done. For a bundle ("이 카드들 끝나면"), watch the fixed id list
and send one "all done" line with a mention. When instead the agent should act on completion, subscribe this chat —
`hermes kanban --board <b> notify-subscribe <id> --platform local --chat-id <chat> --chat-type dm
--delivery-mode notify+wake`, with `<chat>` taken from the latest `inbound message: platform=local
… chat=local-<hex>` line in `gateway.log`. On the wake, read the deliverable, re-verify its
headline claim yourself, then report only the decisions the user must make. The wake text is
lossy: `Result:` stops at 200 chars, and a `blocked` wake has no reason at all. Always read the
card with `hermes kanban --board <b> show <id>` (latest summary + comments, e.g. the 🟡 list)
before acting on a wake. Record the user's
decisions back into the design doc (a dated "decisions" subsection + status line) and point the
next scheduled report (e.g. the judgment cron's prompt via `hermes cron edit <id> --prompt`) at
the next step. Commit ops-repo changes once at the end of a change set when the user asks.

An attached file under `~/Downloads`/`~/Desktop`/`~/Documents` can fail with `Operation not
permitted` (macOS privacy protection on the Hermes process). Ask the user for one line in their
terminal — `cp <file> ~/.hermes/cache/scratch/` — then read the copy; suggest granting folder
access only if it keeps recurring (it widens the process's reach).

When the user pastes another assistant's improvement advice ("이렇게 얼기하는데 어떻게 생각해?"),
verify each premise locally before agreeing: does the thing it says is missing already exist
(ops docs, change log, compare scripts), is the service it assumes "running" actually answering
(curl the port with a generous timeout and retry once, not just `docker ps`), are the numbers it cites in our docs, and does it
contradict a recorded decision (e.g. a private/no-exposure design decision). Answer per
proposal: already have / missing / blocked-or-risky, the caveat it omits (field before-after
comparisons are confounded — verdicts must allow "판단 불가", and changes activated together
are one bundle), and an ordered plan starting with the cheapest real step (often a follow-up
comparison the metrics doc promised and nobody ran).

When the user asks to check outside docs/articles for something you built, return a table: source
(link) → key finding → what it means for our setup, then a short list of concrete changes. For
"what do others / popular YouTube videos do better", fan out three subagents in parallel (YouTube:
pick by view count, pull transcripts with the youtube-content script, cite timestamps; Hermes
docs + local source for unused features; industry articles), each given a summary of our setup
and weaknesses. Re-verify the highest-impact claim against source/our files before reporting —
children generalize (e.g. a truncation cap that our file sizes never reach). Rank by impact only
when the user asks to drop difficulty, and fold overlapping items (a skill A/B is a case of an
eval set) instead of listing both. On
"근거가 있고 우리거에 넣으면 좋으면 진행", apply every evidence-backed item (backup first) and defer only the
ones whose value depends on a measurement you haven't run yet, saying which measurement decides them.

## Pre-deciding open decisions ("미리 결정할 수 있는지")

1. List every open decision from the memo/to-do table (incl. skipped questions), then refresh the
   data each one depends on in one batch: guard logs since the window start, upstream PR/release
   state (`gh pr view <n> -R <repo> --json state,mergedAt`, `gh release list --exclude-pre-releases`),
   card status for anything waiting on a card, design-doc criteria.
2. Classify each: decidable now (data already settles it, e.g. FP rate far over threshold → "no
   enforce"), decidable conditionally (pre-approve a rule that a script can check on the date —
   see `agent-change-impact-evaluation` → guard procedure step 10), or not yet (needs future
   windows). One table: decision | original date | pre-decidable? | evidence now.
3. Ask all of them in ONE `clarify` call (≤5 questions, recommended choice first). A skipped
   question means undecided — do not act on it; re-ask on its date and write it into the memo.
4. Execute each answered item fully in the same turn (cron + dry-run, edit + one real test run),
   then record the set as one decision row and update the memo.

## macOS popups caused by bot tooling

Headless Chrome launched by bot checks (Lighthouse via `npx lighthouse`/chrome-launcher, with
`CHROME_PATH` = Playwright's "Google Chrome for Testing") asks the login keychain for
"Chromium Safe Storage" on every launch, so a per-page loop stacks one dialog per page on the
user's screen; Playwright's own `chromium.launch()` is not affected (it passes a mock keychain).
1. Find the source: `ps -axo pid,ppid,lstart,command | grep -i "chrome for testing"`, walk ppid
   up to the script and the card/session that runs it; `--user-data-dir=…lighthouse.XXXX` marks
   chrome-launcher. An entry with ppid 1 is an orphan left by a timed-out run — kill it.
2. Tell the user to press 「거부」 (never type the keychain password, never "항상 허용"); the run
   continues without the secret. To clear a stack after the runs end: `kill -9` the user's
   `SecurityAgent` (plain `killall` may not end it); macOS relaunches it on demand. Say that
   this cancels any other pending auth dialog.
3. Fix at the source after any review of that folder finishes: add `--use-mock-keychain
   --password-store=basic` to every `--chrome-flags` (grep the project for `chrome-flags` incl.
   Python `subprocess` calls), back up first, then run ONE page with the same flags and report exit
   code, score, and that the SecurityAgent PID did not change. Ask the user to confirm no dialog
   appeared — screen capture is often unavailable to the agent.
4. If the user says dialogs "keep appearing" after the fix, check whether anything is still asking
   before you act again. Run `log show --predicate 'process == "securityd" AND eventMessage CONTAINS[c]
   "Chrome for Testing"'` and look at the last prompt/approve time. If no new requests show up and
   the only recent SecurityAgent lines are `_reopenWindows…RestorableState`, the windows are
   restored ones: the `kill -9` in step 2 made them come back. In that case do not kill again.
   Tell the user to press 거부 on each one, or to log out and back in.
5. Prevent it from coming back: with the user's approval (it is a SOUL edit), add one line under
   `## Project rules` in the coder and reviewer SOUL. The line says that any check launching
   Chrome directly must pass `--use-mock-keychain --password-store=basic`, and that new or reviewed
   check scripts must be checked for it. Back up the SOUL first and log the change in
   `evals/changes.yaml`. The rule takes effect from new sessions and new kanban workers.

## Docker Desktop won't open ("docker 재실행하려는데 안돼")

Check for a stale backend first with `ps -axo pid,lstart,command | grep com.docker`. If `com.docker.backend` is still alive after the app quit, every relaunch checks in and exits right away. Signs:
- `electron-<date>.log` ends with `app.exit(...)`.
- `com.docker.backend.log` stopped hours ago.
- launchservicesd shows `com.electron.dockerdesktop CHECKIN` with no new electron log lines after it.

Fix it this way:
1. `kill <pid>`, or `kill -9 <pid>` if it is still alive.
2. `open -a Docker`, then poll `docker info`. The engine came up in about 25 s.
3. Start the compose projects that were running before. They have `restart: no`, so use `docker compose -p <p> -f <file> start` for each.
4. Leave containers that a bot created for a test stopped, and mention them in the report.

Logs are in `~/Library/Containers/com.docker.docker/Data/log/host/`.

## Full health check ("전체적으로 확인")

One batch, then a findings table: folder/symlink layout, git (commits, untracked count and
biggest files, no remote, no logs/.venv tracked), AGENTS.md headers + stale-version grep, SOUL
project-word grep, per-bot `terminal.cwd` + model, board `default_workdir`, gateway (launchd PID,
osascript count, CPU, ERROR count since last restart, per-bot connected lines), kanban
non-done tasks, venv import + one real data read, memory files grepped for old paths, disk.
Separate "new findings" (with a proposed fix and a question) from "all green" rows, and fix your
own stale memory entries in the same pass.

When the user asks "또 다른 이상 있는지 전체적으로 점검", run these checks in addition to the list above.
Rank the findings 🔴/🟡/🟢, and give each one a proposal:
- Events that happened between alert runs: count timestamped `ERROR` lines from the last 24 h in
  every `profiles/*/logs/errors.log`. `[Errno 28] No space left on device` means the disk filled
  up between two runs of the resource alert. Compare how often that alert runs (`cron list`
  schedule, `DISK_PCT`) with how fast the disk can fill. Discord `Attempting a reconnect` lines
  at the same minute are a side effect of the full disk, not a separate finding.
- Login: run `claude auth status` and read `loggedIn` and `loginExpiresAt`. All bots share this
  login, so it is a fleet-wide single point of failure.
- Overdue dated judgments: compare the judgment dates in the memo and decision rows (guard
  re-observation, D-number reviews) with today's date. For one that has passed, compute the
  numbers now and report a verdict, instead of only listing it as "pending".
- Installed vs source plugin hashes. A `done` fix card whose code was never installed is easy to
  lose track of.
- Long-blocked cards (3+ days): read the last `blocked` payload `reason`/`kind` before you
  recommend archiving. Most are deliberate holds, such as user postponement or `needs_input`
  waiting on a user action. Report the user action each one waits for.
- Repos: count uncommitted changes by type (untracked results vs modified tracked files vs
  submodule pointers vs tracked `__pycache__`). Propose committing only the tracked rule files,
  not a blanket commit.
- Hub pages, the last backup's cron output, and `find ~/.hermes/kanban -name kanban.db -size 0`.
When the user then answers "추천대로" without having picked an option, choose and execute the
reversible, local parts. Examples: installing a warn-mode plugin, deleting 0-byte DBs. Stop at
anything that spends bot tokens (new cards), commits or pushes, or deletes on another machine.
Present those as a short decision table with ONE recommended action per row ("직접 하시거나…" is
not a recommendation). A second "추천대로" to that table authorizes exactly its rows: create the
card, make the local commit (only the files named; a repo with no remote needs no push), run the
remote delete. Pushes and gateway restarts still need their own OK.

Running a delete that a blocked card could not (terminal refused `rm -rf`): treat the card body's
path list as the only scope.
1. Re-measure each listed path on the target host and compare with the sizes the card recorded.
2. Confirm the card's archive/md5 outputs exist locally with the counts its comment states.
3. Confirm nothing running uses the paths (`ps`, `fuser`).
4. Delete path by path, literal paths, no wildcards; leave look-alikes the list omits (another
   `*_smoke` dir).
5. Re-check free space, that the protected dirs it names are intact, and the remaining matches.
6. Post the numbers as a card comment, then `hermes kanban --board <b> complete <id> --summary
   …` (complete works from `blocked`).

## Log audit ("전체적으로 로그 점검")

1. Sweep: `python3 <skill>/scripts/log_audit.py <since-date>` covers `~/.hermes/logs/*.log`, every
   `profiles/*/logs/*.log` and `~/Library/Logs/hermes-hub-*.log`. The main `gateway.log` holds INFO
   and almost no ERRORs; per-bot Discord errors live in `profiles/<bot>/logs/gateway.log`.
2. Resolve each group before classifying it (see the SKILL.md rule on warning wording):
   - Discord `Fatal discord adapter error … health_stale`: open the profile gateway.log after it
     and find `✓ discord reconnected` (normally within seconds). Tracebacks at the same minute with
     `_resolve_host`/`ws_connect` are the same network blip.
   - kanban notifier `no parent_chat_id anchor`: grep the same task ids for `woke agent`; if woken,
     read the thread itself to confirm the user saw it (Discord REST `GET
     /channels/<thread>/messages?limit=100` with the token loaded by `~/.hermes/scripts/_notify.py`
     `_token()`, never printed).
   - Kanban crashes: `kanban dispatcher [<board>]: … crashed=N` lines with N>0, then the card's runs.
   - Hub: summarizer `runs` table in the api pod DB (status counts for 7 days), not just Error pods;
     `hermes-hub-agent.log` writes only on errors, so a stale mtime is not an outage — curl health.
   - Services: `launchctl list | grep -i hermes` (PID present = running; the middle column is the
     LAST exit code) and `docker ps` for the Langfuse containers' health.
3. Efficiency findings hide in WARNING noise. Count the implementer's refused tool calls from
   `state.db` (`role='tool'` content containing `BLOCKED: Command flagged` / `BLOCKED: execute_code`)
   and bucket by the reason in parentheses, as a share of its assistant calls. Kanban cards run with
   no user to approve, so `python -c`, heredoc, `execute_code` and `rm -r` are refused every time and
   each refusal costs a turn; the fix is one SOUL line telling the worker to `write_file` the script
   and run `python3 <file>.py` (SOUL edit gate applies), then re-count at the next metrics check.
4. Report: "손볼 것" (measured, with fix and its gate) / "선택 사항" / "정상 또는 무시" table with
   the resolving evidence per row; log the pass in the handoff memo.

## Cron cleanup ("쓸데없는 크론 삭제")

1. List every profile's jobs (`hermes [-p <bot>] cron list` for default and each bot). Candidates:
   - `[completed]` one-shots;
   - `[paused]` watchers whose target ended. Prove the target ended from the project `AGENTS.md`
     deadline plus zero open cards on its board.
2. Keep active jobs even when their names look stale, until you have read the script docstring.
   A job named after an ended project can guard a machine that a live project still uses.
3. Back up each profile's `cron/jobs.json` to `~/.hermes/backups/<date>_cron_cleanup/`. Remove the
   jobs with `hermes [-p <bot>] cron remove <id>` and leave the script files in place.
4. Re-list the jobs and report the deleted ones (profile | job | reason) and the remaining count
   per profile. Name any jobs to revisit after a pending judgment date, such as the eval
   collectors once their judgment is done. For "improvement directions" or "설정 체크" questions,
follow `references/fleet-design-doc.md` → Evolving the design from data / Auditing per-bot
config (all boards, runtime model from logs, `model.default` vs `delegation.model`). When the user
asks "한번 더 확인해줘", re-derive each claim with a wider scope and report a claim → re-check →
kept/withdrawn/downgraded table.

After a change session ("수정한거 전체적으로 체크"), check every area you touched, in two or three
batches, as an area → item → result table: `hooks doctor` per profile; `py_compile` of every
script you edited; the hook eval passes AND leaves the hook log line count unchanged; each SOUL
has the new sections once and in order; shared links resolve; locked skills not in `.archive/`;
split checker PASS for every split skill and no skill file over 90k; dashboard repo HEAD ==
pushed == the deployed image tag, plus the new synonyms in the served index; ops repo: run the
snapshot sync, then `git status` must be empty (a post-commit skill edit shows up here) and the
PII check 0; cron next-run/last-status; gateway ERROR count since the change (timestamped lines
only); no leftover eval processes. Fix small gaps in the same pass and list what was only
observed (e.g. bots with no Discord traffic since the change).

## Re-verifying published numbers and design docs ("수치 맞는지 다시 확인 + 설계서 총점검")

Run right after a docs push; treat every number you just published as a claim.
1. Recompute each number from the raw source with the same window (Python over the guard jsonl,
   kanban DB `mode=ro`, rerun tests/replays), never from your earlier report. When the recomputed
   value differs, first check the COUNT BASIS: a judgment row can carry several reasons, so
   "reason items" and "rows with that reason" both look right and disagree. Label the column
   ("사유 항목 수" vs "판정 수"), show both, and state why the item total exceeds the row total.
2. Grep the public docs for stale fleet facts: bot/profile counts ("봇 3개" after a bot was
   added), profile lists missing the newest bot, retired model names, guard modes, versions.
3. Open EVERY design doc's status/header line and compare it with the decision rows and live
   state (plugin dirs, cron lists, app routes, repo log). Design docs freeze at "설계만 / 착수 전 /
   Phase 1 대기" for months. Prepend one dated "현재 상태" line pointing to the decision rows and
   keep the body as the original design; don't rewrite it. Local-only (git-ignored) docs have no
   history, so copy them to `~/.hermes/backups/<date>_docs_status/` before editing.
4. Look for decided-but-unbuilt items: for each adopted decision row, search scripts/plugins for
   its feature name and the boards for its implementation card. None found → report it as an open
   decision (build or formally drop) and fix any doc that says "준비 중".
5. Re-run the plaintext-secret sweep (`find ~/.hermes -path '*backups*' \( -name '*.env*' -o -name
   'env_*' \) ! -name '*.age'`): bots keep writing fresh `.env` backups during their own work.
   Hits under a bot's `cache/scratch/.../fakehome*` are usually test fixtures — prove it by
   comparing per-line sha256 against the live `.env` lines (0 shared lines), never by printing.
6. Fix, gate (hook + whole-tree scan), commit, push, and report a claim | 재측정 | 결과 table, a
   doc | 고친 것 table, and a "새로 나온 것" table with one recommendation each.

## Optimization check ("최적화가 잘 됐는지")

Answer with measured efficiency per area, not a config review. Three batches:
1. Config + runtime: flattened `yaml.safe_load` per profile incl. default (`model.default`,
   `agent.reasoning_effort`, `delegation.*`, `compression`, `terminal.cwd`); the default profile's
   own model often stays an old id because the desktop chat overrides it — flag it, but check
   `hermes cron list` `Mode:` before claiming impact (all-`no-agent` crons use no model).
   Gateway: count ERRORs in `logs/gateway.error.log`, `logs/errors.log` and each profile's
   `logs/agent.log` since the start — `gateway.log` carries INFO lines, so counting ERROR there
   reports a false 0. Grep timestamped lines only (`grep -E '^YYYY-MM-DD (HH|HH):'`): an awk date
   range also passes undated traceback/banner lines and invents restarts. Classify each ERROR
   (Discord `health_stale` disconnect + `reconnected` within seconds is a known recurring
   symptom; compare its per-bot count over the last days). CPU: take the 60 s `ps -o time=` delta
   INSIDE your own terminal call (`t1; sleep 60; t2`) with zero kanban workers — your desktop
   turn is blocked on the tool then, so the number is the real idle cost; idle baseline is
   ~0.3%, and anything over ~2% is a finding (add `top -l 2 -s 5 -pid <G> -stats
   pid,cpu,threads,idlew`), not something to explain away as "my chat".
2. Spend: per profile × `sessions.source` over 7 days (count, `coalesce(actual_cost_usd,
   estimated_cost_usd)`, input+cache tokens, output), then the main spender's cache-read share
   (`cache_read/(input+cache_read+cache_write)`, ≥90% is healthy) and tokens per API call. Before
   calling a large average context a cost problem, check the pricing page's long-context section for
   that model (some tiers bill >100k/200k prompts higher, current Sonnet/Opus do not). Label every
   $ as an API-price estimate (`cost_status=estimated`) when bots run on a subscription credential.
   Count cron sessions with `api_call_count > 0` only — `no_agent` script runs are recorded as
   untitled sessions with zero calls and zero cost and inflate the count ~20×.
3. Hygiene: every profile's `cron list` grepped for `error|fail` in Last run (then read the job's
   last 7 output files before trusting "silent"), SKILL.md files >20k (own skills → split) and
   >100k (edits will fail; leave official hub skills alone), recommend-hook latency p50/p90 from
   its log, `kanban_metrics.py --days 7` summed over EVERY board section it prints (the first
   section is only the default board), disk from `df -h /System/Volumes/Data` (on macOS `df /`
   shows the sealed system volume and looks nearly empty) + backup dir total, and one-shot crons
   whose purpose already concluded (offer deletion).
Fix the clear false alarm in the same pass (backup first), then a "good" table and a numbered
"remaining" table with impact + recommendation, asking only for the gated ones. Apply the scope
rules above BEFORE the first report — when the user later asks for a false-positive re-check, every
narrowly scoped claim (one log, one board, one volume, estimated $) flips and costs trust.

## Quality improvement review ("성능과 품질을 더 끌어올리는 방법")

The user ranks quality above cost, so start from measured output quality, not from skill counts or
tokens. The same applies when the request names a technique ("프롬프트 엔지니어링이나 컨텍스트 관리 넣을 수
있을까"): the goal behind it is the best possible output, so find why outputs failed before building
the named thing, and say what already exists (compaction threshold, idle compaction, prompt skills)
with its measured effect. If they ask what the term means, define it plainly first. Do not change a
compaction setting while a scheduled before/after report on it is pending. Read-only, one batch:
1. Latest `~/.hermes/evals/reports/<YYYY-Www>.md`: A1 reject rate and A2 pass/denominator PER BOARD
   (quality problems cluster on one board), K1 (gate not re-run after the last edit), K3
   (claimed evidence vs execution), K5 (skill load rate per bot × skill — a project skill at 0 for
   the implementer means its lessons never reach the code).
2. Judge outputs `~/.hermes/evals/b/j1/<week>.jsonl` (sum `counts`: supported / contradicted /
   stale / no_evidence; `insufficient_evidence` per card) and `b/j2/<week>.jsonl` (`primary`
   rejection type per card); decode types from `~/.hermes/evals/judges/j2_v*.md` (D wrong numbers,
   S logic/spec drift, G stated gate fails, G′ gate would have caught it, P the card's own spec is
   contradictory or unrunnable, R rule breach). P rows are the designer's defects, not the coder's.
   Then read the rejection texts themselves, because the counts do not say what to change: every
   `task_runs` row with `outcome='changes_requested'` over ~21 days on every board (`summary`, joined
   to `tasks` for title and body length), plus rejected cards / reviewed cards per board. Tag each by
   hand, tags may overlap: (a) the worker's own check or report said "pass"/"0" and was wrong, (b)
   the reviewer admits the card's premise or criterion was wrong (grep `스펙 오류|제 스펙|설계 쪽|리뷰어
   책임|지시 오류`), (c) implementation bug, missed requirement or wrong source. Say the split is
   your own reading. Open two or three card bodies too: when they already carry tasks and numeric
   criteria, better prompt wording is not the lever.
3. Map each measured gap to the lever that closes it and rank by expected effect:
   (a) high → a short `## 자체 검사` section in the worst board's project AGENTS.md: feed the key check
   one deliberately wrong input and paste the failure; check by a different path than the
   implementation (same extractor = same blind spot); state how many items were excluded or only
   sampled, "0건" only after a full pass. (b) high → one line there for the card author: measure the
   premise and criterion on the current state before writing the card.
   K1/K3 high → move the evidence gate from warn to enforce (run the guard false-positive procedure
   first); P rejections → a reviewer "self-check the spec before `kanban_create`" rule (acceptance
   command runs, no contradictory requirements); implementer K5 = 0 for a project skill → lift that
   skill's core rules into the project AGENTS.md (workers always receive it); a completion-report
   template that cites command output or file:line per claim and ends with a short `근거` list
   (claim — evidence, ≤5 lines) so reviewer and user can check the end of the report; effort or
   model tuning last, by A/B, since there is no data yet.
   Do NOT present J1 `no_evidence` share as a quality defect: the judge sees only transcript
   fragments, and the board with the highest share can have the lowest reject rate — put the
   per-board no_evidence share next to the per-board reject rate before quoting it.
   Check first whether the worst board's workdir (`kanban.db` `tasks.workspace_path`) even has an
   `AGENTS.md`; a project with none gets only the generic SOUL rules, and a 4-line report-rule file
   there is the cheapest lever. When the user wants it local-only, add `AGENTS.md` to the repo's
   `.git/info/exclude` (back it up) and prove it with `git check-ignore -v AGENTS.md`; workers still
   read the file because it is on disk.
4. Report one metric | value | meaning table, then the ranked levers (light text levers first,
   enforcement as optional), then the limits (one week of data, metric definitions that changed,
   causes marked as inference). Offer to start the first
   lever's read-only analysis; the switch itself (plugin mode, SOUL) waits for the user's OK, and
   every applied change goes into `evals/changes.yaml` so the weekly report can compare before/after.
Cost items (skill index size, background-review cadence) go after these — see
`references/skills-management.md` → Skill performance review.
