# Recovering stuck, crashed, or mis-steered kanban cards

## Contents

- Headless workers cannot pass approvals
- "Crashed" does not mean dead
- Waiting on a shared remote slot is not a decision block
- Resource-limit blocks are card-design defects
- Dispatcher state-machine traps
- Taking over a card another session of yours stopped
- Moving delivery to a new chat thread
- Recovery rules (moved from SKILL.md)

Depth for the Recovery section of SKILL.md. Each item: the rule, then why.

## Headless workers cannot pass approvals

- **Dangerous commands (force push, history rewrite, remote-destructive).** The card blocks
  with `needs_input` at that step, because nobody is there to approve it. Plan for it in the
  card:
  - the worker stops after the local result and a backup (`git bundle`);
  - you verify the local result yourself;
  - you run the single push from the interactive session once the user asks, with
    `--force-with-lease=<branch>:<expected old sha>`;
  - you check the remote SHA and per-path state through the API, and close the card with a
    comment that records who pushed.
- **Protected files such as `AGENTS.md`.** The approval prompt times out and the card
  blocks.
  - Have the worker write `docs/<name>.draft`. Review the draft, then give the user a
    one-line `cp` to install it.
  - Afterwards confirm the installed file with md5 and a section-level diff.
  - If the user already wrote their own version, build a merged preview that keeps their
    edits (for example a header line they added) instead of overwriting it.
- **Your own verification in a headless reviewer run.** `execute_code` and `bash -c`/`sh -c` are refused outright. To dry-run a card's acceptance command, `grep` the exact line out of the body draft into a scratch `.sh`, `sed` the `cd` path to a scratch copy for the positive case, and run it with `sh <file>`.
- **Destructive cleanup (`docker rm`/`network rm`/`volume rm`, `git worktree remove`, deleting credential files).** Do not route it to helper-bot: the run blocks with `capability` before deleting anything. Run it from the chat session only after the user agrees, and tell him an approval button will appear and must be clicked within 5 minutes. A chat reply ("추천대로", "진행해줘") does not pass the gate, and a timed-out prompt must not be retried until he answers again. Container removal may be auto-approved while volume removal still needs the click, so expect a half-done state and report it as such. Before removing a worktree, diff its uncommitted changes against main and move any record that exists only there (deploy-log rows) into main first. Close the blocked card yourself with a comment listing the counts deleted and what was kept.
- **`pip install`.** The security scan's threat-intel lookup times out, and nobody can
  approve the install.
  - Do not route around the scan with conda, other indexes or vendored wheels.
  - Put a small stdlib or numpy implementation of the needed algorithm into the card, step
    by step, with the paper citation.
  - Loosen only the criteria that the substitution itself affects. For example, fold sizes
    vary slightly under iterative stratification.

## "Crashed" does not mean dead

The dispatcher can record "pid not alive" while the old worker process keeps running. The
retry run then works the same card alongside it, and both can push or poll the same
external job.

1. Before you tell the user it crashed, or write instructions for the retry, run
   `ps -axo pid,ppid,etime,command | grep <task_id>`.
2. Terminate the stale run with `kill -TERM <pid>`. Comment on the card which run survives.
3. **Killing it does not undo what it already did.** Read what each run executed from the
   worker's session DB. `~/.hermes/profiles/<worker>/state.db`, table `messages`
   (session_id, timestamp, role, content), holds every tool result.
   - Grep it for the side-effect marker, e.g. `content like '%successfully pushed%'`.
   - Answer "is there only one?" from that evidence, not from a listing that collapses
     versions.
   - If you already told the user a wrong count, correct it plainly and say why the first
     check missed it.
4. Do not assume the cause is a long foreground wait. Many "pid not alive" verdicts land on
   workers that are still running, a dispatcher fingerprint issue (see
   `pipeline-health-audit.md` §3). Long waits are still a cost and a real crash source on
   their own: for cards that wait on a remote job, require short single status calls or
   repeated plain `sleep N` calls, never wait-loop scripts.

**When the remote job consumes a scarce quota, prevent a repeat on two layers:**
- A pre-push checklist commented on **every** card of the board:
  - the remote job is not RUNNING/QUEUED;
  - there is no second live worker for the card;
  - a retry run picks up the previous run's push instead of pushing again.
  Each push is logged as a card comment.
- A `no_agent` cron watchdog, every 10 min, silent when nothing changed.
  - It reads new push markers from the worker's `state.db`.
  - It warns on more than one quota-using push in the window, or more than one live worker
    pid per card.
  - Its first run takes a silent baseline so old pushes are not replayed.
  - Replay a known past incident to test it before scheduling.

## Waiting on a shared remote slot is not a decision block

A worker that blocks because a remote push is refused for capacity (e.g. the account's
concurrent GPU-session cap is full, sometimes with another project's job holding a slot) is
waiting on a resource, not asking for a decision.
- Comment a retry policy: interval (≈5–10 min), a hard cutoff (hours), the rule that refused
  attempts do not count toward the push cap, and **never cancel or touch another project's
  job**. Then `unblock`. Name which card goes first if two cards compete for the slot.
  The pre-push "nothing of ours is RUNNING" check (`<platform-cli> jobs list --mine`) does not
  prove a free slot: the account-wide cap counts sessions the list does not show (other
  projects, web-UI sessions). Expect the refusal, and write the retry policy into the GPU
  card's body up front so the worker does not block.
- For a card that pushed and now waits for the remote job to finish, park it with
  `reopen-review` → `schedule` → `assign <worker>`. Add a no-agent cron (every 10 min) that
  polls the remote status and, on the first terminal status, runs `assign` + `unblock --reason
  <next steps>` once (flag file per job). The reason carries the verified decision, so the
  resumed worker does not re-derive it. Without this, the worker either long-polls (crash
  risk) or blocks repeatedly (triage risk).
- **User approves the GPU card before its prep card is done ("GPU 바로 진행해줘").** The push
  cannot happen yet, because the kernel does not exist. Record the approval as a comment on the
  blocked GPU card. Then arm a no-agent cron (10 min) whose script unblocks the GPU card once,
  when the prep card reaches `done`, i.e. after the dispatched review approved it. It stays
  silent while the prep card is running, in review or bounced, so an unreviewed kernel never
  spends quota. Give it an expiry that reports once, a state file so it acts only once, and
  route its output through the quiet-hours emitter. `hermes kanban show <id> --json` nests the
  fields under `"task"`; read `d["task"]["status"]`, and test the reader on the live cards
  before arming (a top-level `.get("status")` returns None and the watcher never fires).
  Tell the user the approval is recorded and when the push will happen, not that it is running.
- **A one-shot submit cron is not a score notifier.** After it submits, its idempotency lock
  makes every later tick exit silently, so the result is never announced. Once the submit is
  confirmed in the submission list, report it to the user, move the plan file to `_disabled`,
  remove the cron, and check that a result-watch cron is scheduled for the new ref (re-arm it
  if not).
- **"Delete the crons we don't use":** read every profile's `cron/jobs.json` in one script (id, name, schedule, enabled, next/last run, repeat completed/times, deliver). Remove only your own profile's jobs that are disabled or one-shots whose repeat count is used up. Keep live watchers and future one-shots. List other profiles' jobs as untouched, with any that will expire by themselves. Re-read the list after removal. Use the same sweep to look for collisions: two projects' GPU pushes minutes apart at a quota reset on the same account make the second push hit the session cap. Flag it, and check that the second card's retry rule covers it.
- When you finish with a one-shot release cron, remove it, or pause it if it can be re-armed.
  To re-arm a release cron for a new phase of the same card, switch it to a new flag name and
  seed its seen-line state to the current log length, so old lines do not fire it.

## Resource-limit blocks are card-design defects

When a card stops on disk, quota, or rate limits, the worker asks which resource it may
consume. Answering that directly ("delete these directories") authorises destroying the
user's data to keep a bad plan running.
- Re-scope the work instead so the limit stops binding: stream and discard rather than
  accumulate, sample rather than exhaust.
- Then `comment` the new design and `unblock`.
- Ask what the card actually needs to keep; it is often a tiny fraction of what it was
  collecting.
- **A card parked on an external daily quota (a legacy host's "traffic resets at midnight" page) while a chain of children waits behind it: split it, do not wait.** Comment that the card finishes now with what it fetched. It reports the shortfall against the original plan exactly (planned − pending = loaded, as sets), and the audit lines stay FAIL with the pending count rather than being rewritten to pass. It writes the pending list (URL + target row) into its report. Create a follow-up card for the pending items that keeps the **original** totals as its criterion and whose step 0 is "if before <reset+30 min>, `kanban_schedule` SCHEDULED_UNTIL and stop". Give it a no-concurrent-load rule (skip and wait an hour if a sibling load card is running) and a step that patches anything the chain built meanwhile from the incomplete set (redirects, caches). Then `unblock` the parked card. Tell the user it is a re-ordering, not a looser criterion. Waiting idles every child card for most of a day over a few percent of the rows.
- Deleting the user's accumulated artifacts is never the orchestrator's call, and never the
  orchestrator's hands either.

## Dispatcher state-machine traps

- `hermes kanban reclaim <id>` releases an active claim.
- **Your own blocks count toward the card's failure limit.** Blocking to change instructions
  looks to the dispatcher like a worker failing repeatedly. Enough of them route a card whose
  work was fine into `triage` and record it against the assignee. To redirect a card that is
  *not* mid-run, `comment` and let the dispatcher re-claim it. Keep `block` for genuinely
  halting work.
- `reclaim` right before `block`, or a short `unblock`/`block` cycle, trips the loop
  detector and dumps the card into `triage`.
- **A card that needs several user clicks in a row (account login, then a feature-enable page) must not block once per click.** The second `needs_input` block on the same card hits the block-loop limit (2) and lands it in `triage`; the board then rewrote the body and re-promoted it on its own within about a minute. Write into such cards: comment each URL, then poll the status with short calls or `kanban_schedule` a short wake instead of blocking again. If it already went to triage and came back, `grep` the rewritten body for the criteria, review flag and bans before letting it run.
- **Give each user-approved retry of a remote job its own card.** A push → fail → fix →
  "wait for re-approval" cycle blocks the same card once per attempt, and the second or third
  approval-wait block reaches the failure limit and routes a healthy card to `triage`. Write
  the attempt number into the title (v2, v3) and link the new card to the old one; keep the
  old card for its outputs only.
- **`triage` has no way back.** `promote` rejects it ("promote only applies to 'todo' or
  'blocked'"). `unblock` rejects it ("not blocked/scheduled"). `complete` rejects it
  ("unknown id or terminal state"). The only exit is `hermes kanban archive <id>`. When the
  deliverable is already produced and verified, archive it with a comment recording the
  verification and why the card ended up there.
- **A card in `triage` does not sit still.** The auto-decomposer can rewrite its title/body
  (even translate it) and re-promote it to `todo`. A worker then claims it with no new
  decision and blocks again, and you get a second "routed to triage" notification for the same
  unresolved question. As soon as a card lands in `triage` with a decision still pending,
  `archive` it with a comment recording what exists (artifacts, measured gate values, what was
  NOT run). Put the continuation on a fresh card created after the user decides. Put the
  user's decision on that new card as a `사용자 결정(override): ...` comment, with "do not
  re-ask".
- A card that stops on a pre-registered gate (e.g. "stop before the one-shot evaluation if
  the drift check fails") needs a user decision to continue. Don't unblock it expecting
  progress: the worker correctly refuses again, and that refusal counts toward the failure
  limit.
- A parent card blocked or in review keeps its children in `todo`. Completing or unlinking
  the parent promotes them to `ready`.
- Close a card that met its stated goal even if the outcome disappointed. A faithfully
  implemented spec that underperformed is a spec failure, not a worker failure. Put the
  performance question on a new card.

## Taking over a card another session of yours stopped

When the user hands you a card another session halted ("다른 세션에서 하던 거, 해야 되면 진행해줘"):
1. Read `runs <id>` and the whole comment thread. Two sessions often left conflicting
   instructions (a dispatched-review bounce and a chat comment a minute apart).
2. Decide whether the card is still worth finishing given what changed since (a newer card
   may have made its question secondary). Shrink it to what is still needed.
3. Post one reconciliation comment: the rule the worker follows, the instruction withdrawn in
   so many words, and why (usually the scarce resource).
4. List the files the stopped worker left (`git status --short`) as "unverified, re-verify",
   and name other cards' files that must stay out of the commit.
5. Say what happens to a remote job still running: no further push; read its output as
   reference only, or record "user stopped, no result" once the user cancels it in the web UI.
6. Only then `assign` back to the worker and `unblock` (check no live run first).
7. At review, look for the withdrawn instruction surviving as a changed default in the code; it
   does not touch results but breaks reproduction of the recorded numbers.

## Moving delivery to a new chat thread

When the user moves the work to a new thread ("여기서 하게 변경해줘"), move every path in one script:
- cron `--deliver` for each job of that project, including jobs set to `origin` (it resolves
  to the chat that created the job, i.e. the old thread);
- ids hard-coded inside watcher scripts: grep the profile's `scripts/` for the old id, replace,
  then `py_compile`;
- every open card's subscription: `notify-subscribe` the new thread first and
  `notify-unsubscribe` the old one second, so no event falls in the gap; keep each card's
  mode. `notify-list` prints `mode=` only for non-default modes, so a parser that greps
  `mode=` must set notify-mode rows explicitly;
- remove watchers whose job is done instead of moving them, and update the thread id in the
  project skill.
Verify with `notify-list` (new id on every open card) and `cron list` (Deliver lines).

## Recovery rules (moved from SKILL.md)

- **"The host rebooted or powered off, is anything affected?"**
  - Run `uptime` to get the boot time. A long uptime means the Mac slept, not powered off (often low-battery sleep): `pmset -g log | grep -E "Sleep  |Wake  "` gives the real gap and cause (`Charge:1%`). Processes survived, but every wall-clock job, including the 15-min `kanban_wake` cron, did nothing during the gap.
  - On wake the dispatcher re-spawns runs that died in the gap by itself (gateway.log `kanban dispatcher [<board>]: spawned=1 … crashed=1` at the wake minute). Confirm with `runs <id>` and change nothing.
  - For each `scheduled` card waiting on a remote job, make one status call. If the job finished during the gap, `unblock --reason "<job> COMPLETE; continue: collect, judge, request-review --reviewer reviewer-bot"` now instead of waiting for SCHEDULED_UNTIL.
  - If cards are scheduled to wake while the user may be away, tell him to keep the host on power: the wake cron runs only while the Mac is awake, so a sleeping host silently delays every wake.
  - Check every board for cards in `running` or claimed with a `worker_pid`. A card whose last event (`scheduled`, `review_requested`, `done`) predates the boot lost nothing.
  - Re-read each `scheduled` card's reason and confirm the wake cron's `last_run_at` after boot is `ok`.
  - Run `hermes cron list` and confirm each job has a next run.
  - Look for `.git/index.lock` in each repo and check `git log`.
  - Remote jobs (remote jobs, pending submissions) are unaffected. Confirm them with one status call.
  - Report per item. Work that was idle at boot needs no action.
- **"The quota ran out mid-work, is anything broken?" — audit four things, then the live service.**
  (1) `runs <id>` for every active card. A `rate_limited (quota wall)` row means the run was requeued without counting a failure, so the review round counter did not move. (2) The current run's latest heartbeat time in `show --json` events. (3) `git status --short` and `git log` for half-written files or a missing handoff commit. (4) Card comments for a partial verdict from an aborted review. Then check any service that bills the same subscription (a bot on a CLI token) with one real call. Report each item as found or not found, and flag the shared-quota risk for the next critical window.
- **A `crashed` run is not proof that the worker is dead.** Before you report a crash or
  write retry instructions, run `ps -axo pid,ppid,etime,command | grep <task_id>` and
  `kill -TERM` any stale run. Then read what each run already did (push, upload) from the
  worker's `state.db` before you tell the user how many of anything exist.
- **Card-event notifications can arrive after you already handled the event.** A
  "blocked" wake for a run you resolved minutes ago looks like a new block. Run `runs <id>`
  first. If the newest row is `(running)` and started after your `unblock`, the
  notification is about the old run. Answer in one line (old run, already fixed, current
  run live since HH:MM) and change nothing.
- **"게이트웨이 재시작해도 괜찮나?" — check before answering, across every board.** For each `~/.hermes/kanban/boards/*/kanban.db`, list tasks with a non-null `worker_pid`; `ps -o ppid=` of each pid shows the gateway as parent (the dispatcher runs inside the gateway). Any live worker → advise against restarting now, name each card and board, and propose the gap between chained cards (after the running card finishes, before its child is claimed) as the moment. If he must restart now, promise the post-restart sweep below. Also say the chat session itself drops briefly — harmless.
- **A gateway restart kills every live worker at once.** Signatures: `Kanban owner silent for Ns: Gateway starting`, `owner admission settled interrupted`, `managed_worker_failed`, a worker last output `Kanban owner refused: Kanban execution unknown; retained by owner` (a stalled gateway, before any restart), plus `owner_unavailable` lines in errors.log at the same minute. The dispatcher re-dispatches each card (new run, new pid) and one crash notice per card arrives, often after the retry is already running. A card whose effective failure limit is 1 does not retry: it goes `crashed` → `gave_up` and stays down until you revive it. After a restart, query `task_events` for `gave_up` at that minute on every board. Per card: `runs <id>` (newest row `(running)` after the crash → change nothing), confirm the committed work survived (`git log`), and comment the new run to continue from the dead run's uncommitted files (`git status`) instead of rebuilding. A killed review run loses only the review; the coder's commit stands.
- **"Hermes stalled, I restarted the gateway — anything affected?" Check that a restart happened before blaming it.** Compare `ps -o etime` of the launchd gateway (`launchctl list | grep hermes`) and the dispatcher pid in the `claim_lock` of fresh events. If both predate the stall, the user restarted something else (often the desktop app) and the workers died on their own. The worker's last output "Hermes couldn't save this conversation … another Hermes process is holding the database" with plenty of free disk points to a locked worker `state.db`. Then, per card: crash events on every board in the window, a new run with a live `worker_pid` and heartbeats after it (→ no action), and the last progress note before the crash. **If the crash landed mid-DB-load, comment the new run to check for partial rows first, rerun the load from the start, prove idempotence (second run created 0), and record the interruption in the report.** If it landed mid-build, tell it to continue from the worktree's uncommitted files and rebuild before measuring, since a test server may still serve the old build. Cards on other projects' boards that hit `gave_up`: check whether that project's own session already revived them (an `unblocked` event by your profile), and ask before touching the rest. Say plainly that no further restart is needed when the workers are live again.
  - **A graceful restart can still be pending.** `hermes gateway restart` sends SIGUSR1; gateway.log shows `Restart requested; waiting for idle` with the sessions/crons holding it, and the gateway pid's `ps -o lstart` stays older than the request. Platform adapters may reconnect meanwhile, so the bot looks restarted. When it finally goes idle and exits, every worker it re-dispatched since dies again. Tell the user what is holding it (named local chat sessions, cron ids) and that closing them completes it; expect to revive the cards once more afterwards.
  - **Worker-launched background scripts outlive the worker.** A `bash tools/run_*.sh` started by the dead run is reparented to launchd and keeps writing results. Before `unblock`, `ps -axo pid,ppid,lstart,command | grep <workspace>` and tail their logs; comment the pids, what each has finished and what remains, and "do not relaunch, wait for them (C9 schedule if >10 min)". A relaunched copy doubles CPU load on the same verifier and writes duplicate result rows.
  - A card that crashed twice in the outage sits in `blocked` with `gave_up` (failure limit 2). Revive it with that state comment first, then `unblock --reason`, then confirm `runs <id>` shows a new `(running)` row.
  - **After a restart, check for 0-byte `kanban.db` files on archived/temporary boards** (`find ~/.hermes/kanban/boards -name kanban.db -size 0`). Something opening every board during startup creates them, and any per-board collector (eval snapshot crons) then fails with `no such table: task_runs` on every tick and exits non-zero, flooding alerts (held overnight, then flushed in a burst). Before calling it an outage, confirm the real boards are still collected (the collector's high-water per board = the board's max finished run id). Fix in the collector — skip boards whose DB is empty, lacks the table, or whose `board.json` says `archived` — on a worker card with tests for the three cases; do not delete the empty files (unneeded once skipped, and deletion is approval-gated).
  - During a pending restart, `hermes kanban list`/`hermes gateway status` can hang for over a minute. Read state directly instead: `sqlite3 -cmd '.timeout 3000' ~/.hermes/kanban/boards/<b>/kanban.db "select id,status,worker_pid from tasks where status in ('running','blocked','ready','review')"`, `show <id>` per card, and grep gateway.log for the restart lines.
- **"로그인 풀린 것 같다" — separate the model-provider login from the tool logins, then sweep every board.** A provider sign-in rejection kills every worker that calls the model in that minute, on all boards and profiles at once. Signature: `crashed` with `exit_kind terminal_provider`, `exit_code 78`, and a last output "Anthropic rejected your sign-in", followed by `gave_up` on the same second. Steps:
  1. Query `task_events` on every `kanban.db` for `exit_code 78` / `rejected your sign-in` in the last few hours. List board, card and minute.
  2. Count the same pattern in the last 10 minutes to tell whether it is still happening.
  3. For each hit, check the card's current status and `runs <id>`. A newer `(running)` run or a `review_requested`/`done` row after the crash means it was already re-dispatched, so change nothing. A card still in `gave_up`/blocked needs the revive recipe above.
  4. Check the tool logins separately with one real call each (e.g. `platform-cli competitions submissions -c <slug>`).
  5. Report: the window, the count per board, what recovered, and what still needs action. Do not speculate on the cause (expired token vs provider side) beyond "unknown".
  - A run that crashed mid-work usually committed before dying. A short rerun that only hands off is normal: check the commit and the work-log section rather than doubting the speed.
- **Attribute a crash only after checking the host's disk.** A worker whose last log line says "provider failure … retrying the turn in place" may have died because the disk filled (`[Errno 28] No space left on device` on `state.db` writes in the same minute). Before naming a cause to the user, grep every profile's `logs/*.log` for `Errno 28|No space left` in the crash minute and run `df -h /System/Volumes/Data`. A disk-full cause recurs until space is freed (it also stops Docker Desktop), so it changes the advice from "auto-retry, nothing to do" to "free space now" — recipe in the `local-disk-cleanup` skill.
- **After a network or host outage, stale crash notices arrive in a burst, days late.** Each one looks like a new failure. Before answering, read `runs <id>`: if the crash time predates the outage end and the card is now blocked with no `worker_pid`, answer in one line (crash time, current state, when it resumes) and change nothing. Answer the first one fully instead: sweep every card that had an overnight wake, since they usually all died together and nobody was woken, then check the remote jobs those cards were watching (a queued remote job may have finished meanwhile).
- **"뭐가 block 상태야?" — list every blocked card with a reason class, not only the one you are tracking.** Run `kanban list --json` filtered to blocked/scheduled/triage. For each card, read the last `blocked {reason}` event and put it in one of three classes: normal wait (a remote or GPU run is in progress, with its ETA), user action needed (give the exact step, e.g. a licence page URL), or stale. For a stale card (days old), re-check its preconditions against the current files, such as a pinned md5 or whether the edit already landed. Then recommend archive or re-scope rather than unblock, because an old body resumed as written stops at once or edits the wrong state.
- **Headless workers cannot pass approvals.** Force pushes, protected files such as
  `AGENTS.md`, `pip install`, and container lifecycle commands (`docker compose restart|up`
  for a deploy step) all block. Design the card around that (draft + user `cp`,
  local result + interactive push, numpy reimplementation). Never route around the security
  scan. Before `create`, grep the body file for `AGENTS.md` and other protected names. A
  protected file never goes on a headless card, not even inside a "update the date in
  AGENTS·OPS·WORKLOG" doc card that looks routine; the card edits the rest and blocks on
  that one line.
  A `capability` block for a missing environment piece (a package or a native library the
  worker may not install) is setup, not authorship. Install it from the interactive
  session. Then re-run the exact import the worker reported failing, comment the fix on
  the card and `unblock`. The worker writes no code until it is unblocked. Put the import
  check into the first card's step 1, so the block fires before any work starts.
  For a deploy step, order the card as commit → tests → deploy, and write "if the restart
  is refused, do not block; hand off with request-review and put the exact command in the
  summary". A block/unblock cycle counts toward the failure limit and costs an extra wake.
  Before reviewing, the orchestrator runs only that one command, touching only the named
  service, and verifies it (host vs container sha of the changed files, other containers'
  StartedAt unchanged, the live probe). It comments the results on the card so the review
  run does not repeat them. If deploy comes before commit,
  the block leaves uncommitted work behind. Put the exact replacement line in your reply instead. Offer to apply it yourself
  once the user approves (single-file commit, diff = 1 line), or let him paste it.
  - Ask for the `cp` only after the last card that edits the draft is approved; otherwise the
    user installs a stale file. Leave the parent blocked meanwhile, and `unlink` it from the
    editing child so the child is not stuck waiting on it.
  - If the user tells you to do the copy yourself, first check `diff` shows only the
    intended lines. Then make the current file recoverable. If `git diff --quiet HEAD -- <file>`
    passes, the last commit is the backup. Otherwise write `AGENTS.md.bak_<date>_<reason>`.
    Copy, verify with `cmp`, and commit that path alone (`git commit -- <file>`, never `-a`).
    A git-ignored file (`git check-ignore -v`) cannot be committed: the `.bak` + `cmp` is the record. Comment it on every running card that
    must follow the new rule, and complete the blocked parent.
  - Later rule additions go into the same reviewed draft file. Diff the draft against the
    committed file before each copy, since the user approves the whole delta, not just the
    newest line.
- **Scarce remote quota (GPU hours): guard on two layers.** Put a pre-push checklist comment
  on every card and run a `no_agent` push watchdog cron. Cards that wait on a remote job use
  short status calls, never long foreground wait loops.
- **A resource-limit block is a card-design defect.** Re-scope so the limit stops binding;
  never authorise deleting the user's data to keep a bad plan running.
- **A remote capacity refusal (GPU-session cap full) is a wait, not a decision.** Comment a
  retry interval + cutoff ("never touch another project's job; refused attempts are not
  pushes") and unblock. Park cards waiting on a remote job and have a no-agent status cron
  release them. The recipe is in `references/recovery.md`.
- **Your own blocks count toward the failure limit.** Redirect idle cards with `comment`,
  not `block`. Avoid `reclaim`→`block` and quick `unblock`/`block` cycles; `triage` can only
  be left through `archive`. A card in `triage` can also be picked up by the auto-decomposer
  and re-promoted with a rewritten title and body. The worker then blocks again for the
  same missing decision, and you get a second triage notification. Once a card lands in
  `triage`, archive it with a comment that records its results and why it stopped. Carry
  the work on in a new card that is created only after the user decides.
  The decomposer can also split a blocked card into several new child cards, and one of
  them starts running at once. That repeats side effects the parent was capped at, such as
  a second push. Right after any block or triage event, run `ls`. Archive every
  `auto-decomposer` card, using `show` → `created ... by auto-decomposer` to identify
  them. Kill the live worker pid of each, then confirm with `ps` and the remote status that
  nothing ran. To prevent it, write "do not decompose this card into sub-cards" in the
  body of every card that has an irreversible step.
- **Check the side effect before killing a run you think is in the wrong mode.** Unblocking a
  card that was blocked from `review` returns it to `review`; after reassigning it to the
  worker, the dispatcher starts the worker with the review skill, and that run can still
  execute the PUSH_OK step. Before `kill`, read the remote state (`<platform-cli> jobs list
  --mine`, `kernels status`, submissions list). If the side effect already happened, do not
  kill. If you already did, comment "already pushed at <time>, do NOT push again; only wait,
  collect and verify" before the next run claims it.
