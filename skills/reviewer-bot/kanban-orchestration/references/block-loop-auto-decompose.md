# A card blocked twice stops in `triage`

## Current state: auto-decompose is off
`kanban.auto_decompose` is `false` (user decision). A card that blocks twice logs `block_loop_detected` and stays in `triage` with its body unchanged. Nothing splits, rewrites or restarts it, so it waits until someone releases it. Check with `grep auto_decompose ~/.hermes/config.yaml`; do not turn it back on without the user.

Release it in place (same id, body, comments and history):
1. Settle what blocked it. If that needs the user, ask first and leave the card where it is.
2. Write the decision on the card as a comment, plus "for any further problem use request-review or `kanban_schedule`, not block". The block counter is not reset, so the next block sends it straight back to `triage`.
3. Run `python3 ~/.hermes/scripts/kanban_untriage.py <board> <id>`. It moves triage → ready (or `todo` while a parent is open), and the assignee starts within about a minute. It refuses any card that is not in `triage`.
4. If the card must keep waiting, run `hermes kanban --board <b> schedule <id> "<what it waits for>"` right after step 3, in the same command.

`unblock`, `promote`, `block`, `schedule` and `complete` are refused while the card is in `triage`. Do not use `hermes kanban specify`: it rewrites the body with an LLM. Archive and re-create a card only when its spec has to change.

Everything below about children, the decomposer and automatic rewriting applies only if `auto_decompose` is `true` again, or to cards it split earlier.

# With auto-decompose on: a second block creates duplicate children

When a card is blocked twice (recurrences reaches the limit of 2), Hermes logs `block_loop_detected`, moves the card to `triage`, and the auto-decomposer creates 4-8 child cards (`created by auto-decomposer, from_decompose_of <id>`). It makes them parents of the original card. Some children are promoted and **spawned at once**. The children re-do steps the parent already finished, such as re-uploading a remote dataset or pushing a kernel. That can break per-slug push caps and FROZEN limits.

## What to do as soon as you see `routed to triage` or new child cards
1. List them with `hermes kanban --board <b> list | grep -E "todo|ready|running|triage"` and `show <parent>`, which shows the `parents:` line.
2. For each child: `block <child> "<reason>"`. Running children accept block. `todo` children cannot be blocked, so archive them.
3. Kill the workers that are still running. Find them with `ps aux | grep "work kanban task <child>"`.
4. Run `archive <children...>`, then `unlink <child> <parent>` for each child, so the parent no longer depends on them.
5. Check that no external side effects happened. On the remote platform, the lists of your own jobs and datasets should be unchanged.
6. Put the parent back yourself: `block` it with the reason "waiting on user/reviewer", then `unblock` it once the decision is made.

## How to prevent it
- **Keep interactive approval gates out of unattended coder cards. They are the most common cause of a first block.** In a headless run the terminal security scan (Tirith) refuses `pip install` when its package lookups time out. A write to a protected file such as `AGENTS.md` raises an approval prompt that times out because nobody is there. Use the interpreter that is already set up instead of a new venv. For the remote platform work that is `/opt/anaconda3/bin/python3`, which has sklearn 1.7.2. Collect `AGENTS.md` edits into one card, and tell the user just before it runs so they can click the approval.
- In implementation cards, tell the worker to **comment in detail before blocking** and to avoid a second block on the same card.
- **After a card's first block, every resume comment must say "from now on, for ANY problem, request-review --reviewer reviewer-bot instead of block"**, not only for a repeat of the same error. The recurrence counter is already at 1, so the next block of any kind (e.g. a new API error right after a credential fix) goes straight to triage and spawns children within seconds. Cards that call an external paid API or need a user-side setup step are the usual case: write this rule into the body from the start.
- When you unblock a card after a decision, write the decision as a comment first, so the next worker run has it.
- **A reviewer run of your own profile can also block.** On a card whose recurrence counter is already at 1, the dispatched review run may call block to "escalate a user decision". That block sends the card to triage. Your chat comment telling it to run `request-changes` does not stop this. While a user decision is pending on such a card, do not leave a review run holding it. Before you write the decision options in chat, make the card wait with `reopen-review` + `schedule` yourself. When you `unblock` such a card for a re-measure, the unblock comment must say "if a user decision is needed, `kanban_schedule(reason=\"WAIT=user_decision | <options>\")` — never block"; a re-measuring review run that hit the same unmet gate blocked again and the card was decomposed into five duplicate children within a minute.
- **Releasing a triage card: use `kanban_untriage.py` (top of this file).** When the spec itself has to change, replace the card instead:
  1. Kill the worker.
  2. Comment "archived, not an implementation defect" on the card and archive it.
  3. Create a continuation card with the same `--parent`. Its body is a header plus the original spec. The header lists the finished commits and files, and the cumulative spend. It states the user decision, and "never block; use request-review".
  4. Subscribe the new card with `wake`, and confirm with `ps` that exactly one worker is running.
- **Multi-hour detached jobs (GPU training, long generation): don't keep a worker on the card while the job runs.** A worker that sleep-polls is marked `crashed` once its lease ends. That happens in about 15 min, and also when a terminal call times out. After two crashes the dispatcher gives up and blocks the card, and a blocked run in between can push it to triage. Each crash also spawns a duplicate worker that may relaunch the job.
  - Write the spec in two phases: (1) launch detached, confirm the pid, and comment the log path plus the ALLDONE marker; (2) collect, judge, and request-review.
  - After phase 1, the reviewer parks the card with `schedule <id> "<job> running, ALLDONE expected ~T"`. The reviewer unblocks it once the driver log shows ALLDONE.
  - In the meantime, answer the user's progress questions from the driver log over ssh, not from the card's state.
  - **Parking only works if something wakes you at ALLDONE.** Nothing notifies the reviewer when the driver writes ALLDONE. In NTL P39 the GPU sat idle for 15h because no one re-opened the card. When the job launches, start a `terminal(background=true, notify=true)` loop that polls the driver log for ALLDONE over ssh (`perl -e 'alarm 60'`, sleep ≤300s). On the notify, unblock the card and queue the next GPU card in the same turn. Do the same for the remote job run before a submit: poll `kernels status` from a background loop, not from foreground turns, which hit the 420s cap.
  - **A crash respawn that finds the live job blocks the card with `needs_input`** ("previous worker still alive, kill or wait?"). The block is correct, but the card then stays blocked unseen while the job finishes, and later runs crash and block again. On every `crashed` notice for a long-job card, check `show <id>` for a `blocked` run as well as `ps`. Answer it right away with a comment ("old pid is the real one, do not relaunch, watch the driver log only") and `unblock`. Re-check the card at each ETA milestone you give the user.
- **macOS has no `setsid`.** A Mac-side watcher launched as `nohup setsid bash x.sh &` never starts; its log shows only "nohup: setsid: No such file or directory". After any Mac background launch, confirm the pid with `ps`, and wrap every ssh inside such watchers in `perl -e 'alarm N; exec @ARGV' ssh ...`.
- **Quota-limited generation loops: park with `schedule` from the first stop.** A worker that blocks for each daily-quota stop or for each lost loop sends the card to triage at the second block. In the spec, have the loop end on STOP_QUOTA and the worker hand back via a comment. The reviewer then runs `schedule <id> "리필 대기 ..."` and resumes with `unblock --reason` after the user confirms the refill. A long generation loop started from a worker's terminal dies when that terminal call times out (420 s). Launch it detached with `nohup ... &`, confirm the pid with `ps`, and let the worker only watch it.
- `complete` refuses a `scheduled` card ("unknown id or terminal state"). To close a card parked as `WAIT=user_decision` after the user picks an override, post the decision comment, then run `unblock <id>` and `complete <id> --summary …` in the same shell command so the dispatcher cannot spawn a run in between.
- `promote` works only for `todo` or `blocked` cards. `unblock` fails on `todo` or `triage` cards. After the decomposition is removed, a `triage` card can be blocked or unblocked again.
- A card linked as a parent of a card that is designed to stay `blocked` holds the child in `dependency_wait` forever. Use `unlink` when the link was only for reference.

## Circuit breaker and auto-decomposer cleanup

- **Repeated blocks trip a circuit breaker** (`failure_limit`, default 2) and route the
  card to `triage`. Raise `--max-retries` on cards you expect to iterate on.
  From `triage` an auto-decomposer can split the card into new child cards and make them
  its parents. The children are claimed and spawned at once. They redo steps the card
  already finished, such as a Dataset re-upload or a kernel push, so they can spend
  quota or FROZEN push slots. Handle it right away, before any other action on the card. Children are claimed within
 seconds, and archiving or unblocking the original card does not stop children that
 are already running:
 1. Run `kanban show <card>` and read `parents:`. Then `kanban show` each child and look
     for `created by auto-decomposer`.
  2. Make sure the external side effects did not happen, by checking
     `datasets list --mine` and `kernels list --mine`.
  3. `kanban block` the running children with a reason that says they duplicate the parent.
  4. Kill their worker pids (`ps aux | grep "work kanban task <child>"`), then
     `kanban archive` all of the children.
  5. Run `kanban unlink <child> <card>` for each child. The original card then re-enters
     `todo` → `running` with its comments intact, and your last comment steers it.
  `unblock` and `promote` are refused on a card in `todo` or `running`, so you do not need
  them here.
  **When the user's rule forbids chat-side transitions/kills on cards with a live worker**, comment
  on each running child instead: "duplicate of <parent> (commits …); stop now, revert only the files
  this card changed (name the other cards' paths to leave alone), no commit/restart/measurement,
  `kanban_complete(summary='중복 카드 — 작업 안 함, 되돌린 파일: …')`, do not block". Running children
  picked this up and completed within ~5 min with no kill; then verify with `git log`/`git status`
  that no commit landed and their files were reverted, and ask the user before deleting leftovers. Expect one completion or block notice per child afterwards. Answer each in
  one line: it was a duplicate that you archived.
- **Leaving a card in `triage` is not a safe park: the auto-decomposer can still split it minutes later.** It created three child cards (one `ready` and one `todo` that would redo a remote push and a PC training run) and re-parented the card to them. Do not park in triage. Clean up as above (block/kill/unlink/archive the children; `block` is refused on `todo` children, archive works), then `kanban schedule <id> "<what it waits for>"` once the card is back in `ready`, and confirm `show` reads `scheduled` and any worker spawned during the gap has exited.

## Auto-specify can move a triage card by itself

  The board may run the triage specifier on its own within ~2 min of `block_loop_detected`: it
  rewrites the title/body (shorter paraphrase), moves the card triage → todo → ready and a worker
  claims it. `promote`/`unblock` meanwhile refuse ("is 'triage'"). Before retrying CLI moves, run
  `kanban list | grep <id>` again; if it already left triage, read the new body (sqlite `tasks.body`)
  and confirm the completion criteria, the `request-review --reviewer reviewer-bot` loop and any
  prohibitions survived. If something was dropped, comment "the spec file `docs/cards/<f>.md`
  overrides the rewritten body" rather than editing the body under a live worker.

## Cards in `triage` refuse block/schedule/promote

  A card in `triage` refuses `block`, `schedule` and `promote` from the CLI. `assign <id> coder-bot`
  first takes it out of triage, and after that `block` is accepted, so a parked wait can be set up
  the normal way (block + a release cron that runs `assign` then `unblock`). Without the assign the
  dispatcher does not run it, so it is effectively parked, and a release cron must not try to move
  it: make the cron alert-only and resume the work by hand on the card or on a revised card.
