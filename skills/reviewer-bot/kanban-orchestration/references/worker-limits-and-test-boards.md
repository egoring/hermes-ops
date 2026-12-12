# What a kanban worker cannot do, and how to write cards around it

Read before writing a card whose verification creates kanban activity, needs a human step, or waits
on a user prerequisite.

## Workers cannot mutate Kanban through the CLI
A kanban worker's env carries `HERMES_DELEGATED_CHILD_CONTEXT`, so `hermes kanban boards create` and
`hermes kanban --board X create|comment` are refused on every board ("delegate_task child contexts
cannot mutate Kanban tasks via the CLI"). The guard is correct; never allow `env -u` around it.

A card whose measurement needs synthetic kanban events (temp boards, card/comment bursts, latency
trials) must say, in the body:
1. The worker writes one driver script (e.g. `docs/<topic>/measure_run.sh`) that does every kanban
   mutation, the scenarios, raw-data output and the final cleanup, with a `--dry-run` mode (zero
   writes, prints the plan). Long observation windows run inside the script under `nohup`.
2. The worker passes dry-run + syntax checks (`bash -n`, `py_compile`), then hands off with
   "reviewer run pending". If the card has already blocked once, the hand-off must be
   `kanban_schedule` (with a SCHEDULED_UNTIL margin), not a second block (see below).
3. You run the script from the Discord session (no guard there) as a tracked background terminal
   process (`nohup`/`setsid` wrappers are refused), then unblock or let the schedule wake it.
4. The worker judges the criteria from the raw data and requests review.

If a worker already blocked on the guard, it was a spec error: say so in a comment ("spec
correction, not a rejection, 0/3") with the steps above. It does not count as a round.

Cards a reviewer worker run creates with `kanban_create` get the creating card's thread subscription copied a few seconds later (`subscribed: false` in the create reply is not final); confirm with a read-only `sqlite3 -readonly <board db> "select task_id,delivery_mode from kanban_notify_subs where task_id in (...)"` instead of trying `notify-subscribe`, which the worker guard refuses.

The same worker terminal guard refuses `hermes update ...` (even `--check`/`--plan`); run those
read-only commands yourself and attach the output.

## A second block on one card triggers auto-decomposition
The 2nd `blocked` run on the same card fires `block_loop_detected` (limit 2). The auto-decomposer then
splits the card into children that re-run already finished work. On 11/09 <카드> got 4 children,
and 2 of them ran before they were caught. Rules:
- Card bodies say "block at most once on this card; waits use `kanban_schedule`, judgement calls go
  in the `request-review` summary."
- If a card was already decomposed: archive the children that have not run, `unlink <child> <root>`
  for each, and comment any running child to complete as a duplicate without code changes.
  Schedule the root first, so it does not dispatch again the moment it is unlinked.

## Temp test boards
- Cards on a temp board get no assignee and `--initial-status blocked`. An assignee makes the
  dispatcher spawn a real, billed worker.
- Always pass `--board <tmp>`; never `hermes kanban boards switch`, because the current board is
  shared CLI state for every session.
- Completion evidence: `hermes kanban --board <tmp> runs` shows 0 runs, and the board is removed
  (`hermes kanban boards rm`) at the end.
- A dashboard may hide boards by name pattern (e.g. a `_tmp` suffix treated as archived). Check
  before relying on a temp board appearing in a UI test.
- Fixture DBs (fake sessions/state.db) live under `$TMPDIR`, never in `~/.hermes/profiles/`: the
  multiplex gateway tries to serve any directory there, even one without `config.yaml`, and logs
  ERRORs. The reader takes an opt-in extra path (default off). The card's evidence includes
  `grep -c <fixture> ~/.hermes/logs/gateway.error.log` and `ls ~/.hermes/profiles`, unchanged
  before and after the run.

## Cards that wait on the user
- A prerequisite only the user can do (install an app, log in, flip a console setting): create the
  card with `hermes kanban create ... --initial-status blocked`, comment the user's steps, and
  unblock when he reports done. For a design→implementation pair the child can be created blocked
  with `--parent <design_id>`.
- A human step in the middle (typing a password into a script, an interactive prompt): write it as
  one planned block with the exact command to run. The bot never asks for, receives or prints the
  secret; it verifies only non-secret evidence (hash prefix, field empty, length).
- Subscribe the thread with `wake` only when the card ends in a user decision; intermediate cards
  get `notify`.
- **A card that will emit a user-action URL mid-run** (account login, "enable Funnel/HTTPS"
  consent link) is a decision card: subscribe it `notify+wake`, arm the blocked-card watcher, and
  relay the URL in the same turn it appears. A login link that sat unrelayed for half an hour was
  dead by the time the user clicked: a parallel card's `down.sh` had killed the daemon waiting on
  it. Keep any daemon that holds a user login out of shared stop scripts (stop the feature, e.g.
  Funnel off, never the daemon or its login), and after the user says "done", verify the login
  yourself (`tailscale --socket <sock> status` → Running + hostname) before unblocking.
- The worker blocks once per user-action URL. If a second URL is expected (login, then consent),
  say in the body that the second hand-off is a comment + `request-review`/`schedule`, or the
  second block trips the triage breaker.

## Security-scan block on a non-essential step

**A worker blocked by the security scan on a non-essential step (e.g. a bulk `rm -rf` cleanup)
should not hold the essential steps hostage.** If the blocked step is not needed for what follows
(enough free space already exists), comment "step deferred to the user; do not retry or bypass;
continue with steps X–Y and document the exact command", unblock, and give the user that command
in chat. Update any sibling card that was gated on the deferred step in the same pass.

## Capability blocks and protected files

- **A worker's capability block** (e.g. a missing local tool, or an install the sandbox
  refuses) is answered on the same card. Post a comment that overrides the body and reroutes
  the blocked step, for example to a kernel the card already plans to run. Keep the push and
  GPU caps unchanged. Then run `kanban unblock <id>` and confirm that `show` reads `ready`.
  Do not create a replacement card. Do not tell the worker to bypass a security scan.
  A legitimate fix to what the scan flagged is allowed. Example: a raw-IP upload is blocked, so you add an ssh config
  alias. When a blocked step needs approval that only the user can give, and the user has already
  approved it in chat, you may run that one step yourself. Examples are a file transfer or a
  token copy. Verify it by hash, then say on the card exactly what you did. Do not edit files in
  the repo.
- **Protected files (AGENTS.md and similar) need interactive write approval.** A headless worker
  times out waiting for it, and so would a helper card. Do not put such an edit in a card at all.
  Give the user the exact old line and the exact new lines in chat, and he edits the file
  himself. He prefers this to clicking through an approval. Then `git diff` the file to confirm
  only the intended hunk changed, and let the next card commit it untouched. If a review card was
  blocked only on that edit and its reviewer run has exited, close it yourself: a verdict comment,
  then `unblock` (it returns to `review`), then `complete --result`. Plain `complete` works
  because no run holds the claim.
