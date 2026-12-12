# Parking a card that waits on an external job (PC chain, the remote platform run)

## Rule
Park with `schedule`, never with a repeated `block`.

The wake reason must carry an absolute timestamp with offset — `SCHEDULED_UNTIL=2026-12-06T10:30:00+09:00 | <what it waits for>`. A relative value (`SCHEDULED_UNTIL=<date>T+30min`) parses as nothing, so the wake script never releases the card and it sits `scheduled` until someone looks. When a worker parks this way, rewrite the reason or `unblock` the card yourself once the wait is over, and repeat the absolute-ISO format in card bodies that may park.

## Why
The board counts same-kind blocks (`block_recurrences`). The 2nd park of the same kind
(e.g. `needs_input`, or `dependency` re-kinded to `needs_input` because the card has no
open parent) routes the card to `triage` (`block_loop_detected`). With
`auto_decompose: true` the decomposer then splits the root into child cards assigned to
the root assignee, which start running at once and can duplicate live work.

## Split instead of parking when only part of the card waits
A card that has already done most of its work and parks for an external quota (a source site's daily traffic limit, an API reset) holds every child behind it until the reset. If the delivered part can be verified on its own, split the card instead of letting it wait:
1. Comment on the parked card: finish now with what was fetched, list the pending items exactly (URL + target row) in its report as the follow-up's input, and keep the audit lines that miss as **FAIL + pending count**. Do not rewrite the check to pass, so the split cannot read as a loosened gate.
2. Create a follow-up card `--parent <first card>` carrying the **original target counts**. Its first step is a clock check that parks itself with an absolute `SCHEDULED_UNTIL=<reset + margin>`. Next it confirms the source is unblocked (re-park +2 h on failure, `block` after 3 days). It also checks that no sibling card is loading the same DB (+1 h if one is). Finally it re-applies anything downstream that already ran, such as redirects or cache revalidation.
3. `unblock` the parked card (no worker is attached to a `scheduled` card) and confirm a worker pid appears within a minute.
Tell the user it is "순서 나누기, 기준 완화 아님" and name both cards.

## How to park a card that is in `review`
`schedule` only accepts todo/ready/running/blocked, so run these in one command:

    K="hermes kanban --board <board>"
    $K assign <id> <coder-profile>
    $K reopen-review <id> --reason "[parking, not a rejection, round N/3 unchanged] ..."
    $K schedule <id> "<what it waits for; which cron releases it>"

The release cron's `unblock` re-opens `scheduled` cards too.

Common refusals and what they mean:
- `cannot schedule <id>` means the card is still in `review`. Run `reopen-review` first.
- `request-changes` answering "not in an active review run" means the review run has already exited. Use `reopen-review` + `schedule` instead.
- `unblock` takes its note only as `--reason "..."`. A positional note is parsed as extra task ids, and the error then echoes your note text followed by "(not blocked/scheduled?)". Read which string the error names before concluding anything. If it names the real card id, the card is already `ready`: the dispatcher will pick it up, so a `comment` alone carries the new instructions. Cron scripts that call `unblock` need `--reason` too, or the release silently does nothing.

A worker that blocks with a capability claim ("python execution is refused in this mode") is not a design problem when other runs of the same profile executed the same tools that day. Treat the block as transient. Write the remaining steps in a comment and re-dispatch the card with `unblock` or `assign`. Do not change config because of it.

A worker blocked by the approval guard on an irreversible step (for example `rm -rf` on a home path, "delete in root path") is different. Nobody can approve it headless, and re-dispatching only repeats the block. Hand the user the exact command. After he runs it, verify the result yourself, then close the card from chat: `comment` the measured numbers, `assign <id> reviewer-bot`, `unblock <id>`, then `complete <id> --result "..."`. `complete` does not accept a `blocked` card directly. Any remaining doc step goes to a small helper card.

If a review run parks the card with `block` itself, as an INTERIM pass, convert it at once:
kill that run's pid, then `assign <id> <coder-profile>` and `schedule <id> "..."`. `schedule`
accepts a `blocked` card directly. The next park would otherwise trip block-loop triage.
Before treating a "blocked; needs attention" notice as a problem, read the card's last comment
and block reason. A review worker that could not run `schedule` from its own context parks with
`block` and writes "PARKED, no human action needed". In that case, verify its claims against the
raw files and tell the user the card is just waiting on the box. If the release cron covers the
card, no conversion is needed.

## Acting on a card whose review run is still claimed
First check whether the claimed review run is doing the same verification you would do. If it is, let it finish and re-read its comment against the raw files afterwards. A kanban review worker can verify and park an INTERIM card correctly on its own.

Keep the worker kill in its own terminal call, apart from the read-only checks. A kill can trigger an approval prompt. If the prompt goes unanswered, the whole call is refused, the read-only verification never runs, and you may not retry it.

When you decide a review from chat while a review worker holds the card:
1. Kill the worker pid.
2. Run `$K reclaim <id>`. Without it, `assign` fails with "currently running (claimed)".
3. Run `$K request-changes <id> "[round N/3] 🔴 ..."`. The reason is positional; there is no
   `--reason` flag. Put the long details in a `comment` first, and keep the reason short.

To approve, run `complete <id> --result "..."` after killing the run.

If the approved artifact can only be submitted after the daily quota resets, do not keep the
card open. Instead, add a one-shot no-agent cron with these parts:
- a time gate (UTC reset + 5 min)
- one call through the locked submit wrapper
- WATCH registration
- a flag file that stops any re-run

After it fires, pause it.

## If triage already fired
1. Kill the child workers: `ps ... | grep "work kanban task <child>"`.
2. `unlink <child> <root>` for each child.
3. `archive <child ...>`.
4. Then park the root as above.

## False "crashed" notices
"crashed (worker exited)" can appear while the worker pid is still alive. The dispatcher
then spawns a second run on the same card, so two runs work it at once. On every such
notice:
1. `ps -axo pid,etime,command | grep "[w]ork kanban task <id>"`: two pids = duplicate.
2. Check what the old run already did (commits, `platform-cli kernels status`, output files).
3. Kill the redundant pid so one run remains.
4. Comment to the survivor what is done and what it must not repeat ("v1 already pushed
   and COMPLETE, do not push again; only re-check gates and request-review").
Never let two runs reach an irreversible step (push, submit) on the same card.

## Cards fed by a detached job

- **A card whose deliverable comes from a detached job (a `nohup` launcher on the GPU box that waits for its inputs and then trains) must not sit in `ready`/`review` while that job runs.** Each worker run finds no result yet and hands off "results pending", and every review of that hand-off returns it, so the card ping-pongs. Each lap spends a coder run and a reviewer run. Park it instead. The steps are below.
  1. Run `reopen-review <id> --reason "[dependency wait, not a rejection, 0/3] ..."` (this works only while the card is in `review`).
  2. Run `kanban schedule <id> "<which result file releases it>"`.
  3. Add a no-agent cron (every 15 min, one-shot flag file) that runs `unblock` when the result file appears, or when the launcher process count is 0 and there is no result file (the launcher died, so the coder must investigate). Route its message through quiet-hours `emit()`.
  4. A card that waits on another card's artifact (e.g. a kernel that needs a checkpoint still training) instead gets `link <producer> <card>`, and it becomes ready when the producer completes.
  5. When you return such a hand-off, label it "dependency wait, not counted" so the round counter stays honest.
  6. A stage handoff that starts the long job (request-changes "[stage handoff] start fold0") must be followed by your own `schedule` as soon as the worker's "started" comment lands. "Do not block" in the reason does not stop the worker from blocking at its terminal call, and that block plus the earlier ones sends the card to triage, where the auto-decomposer splits it.
- **A worker that hands off mid-wait ("1/2: built and pushed, kernel RUNNING") spawns a reviewer run that holds the card.** `schedule` is refused on a card in `review`. Do not park it from the chat. Instead, comment to that run: verify the build stage, do not `complete`, park the card for the external wait. Then make the release cron `assign <id> coder-bot` + `unblock` on the terminal kernel status. The resulting `blocked` notice is your own parking; answer it in one line. Better: in the body, tell the worker to request review only once the external job has finished.
- **A card you `schedule` from `review` keeps `assignee: reviewer-bot`.** A release cron that only runs `unblock` would then spawn a reviewer run instead of the implementer. Make the cron run `assign <id> coder-bot` before `unblock`, and confirm `show` reads the implementer after the release.
