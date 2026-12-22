# Scheduling waits and avoiding duplicate cards

## SCHEDULED_UNTIL must be an absolute ISO time with hour 00-23
- `kanban_wake.py` parses the value with `datetime.fromisoformat`. `T24:00:00` raises an error, and the card is reported as a format error and **never wakes**. A relative value (`+30min`, `in 1h`) fails the same way, silently, and the card sits parked for hours.
- When you steer a card to "wait for X, then act", write the exact wake time in your comment (`SCHEDULED_UNTIL=2026-11-19T01:30:00+09:00` or `...Z`), not "+30 min". Workers copy the shape they are given. This also covers retry rules in card bodies ("session limit → +1h", "still running → +30분"). Phrase them as "SCHEDULED_UNTIL = now (`date -u`) + 1h, written as absolute ISO". A relative retry rule in a body produced a `+30min` reason that parked the card for hours.
- In every status sweep, list the `scheduled` cards and read each one's last reason. A card parked with a bad format looks exactly like a card that is waiting correctly.
- After the card parks, read its last `scheduled` event reason (`hermes kanban show <id> | grep 'scheduled {'`). If the value is not absolute ISO, unblock it at once (no live worker) with a comment giving the corrected format.
- After a worker schedules a card, run `python ~/.hermes/scripts/kanban_wake.py --dry-run` to confirm the value parses.
- You cannot re-schedule a card that is already `scheduled` (`hermes kanban schedule` returns "cannot schedule"). To fix it:
  1. Comment with the correct format, e.g. `2026-11-09T00:30:00+09:00`.
  2. `unblock` the card (only when no worker is running).
  3. The next worker queries the status once and re-schedules with the corrected time.

## Chained cards waiting on one external job
- **A chain-head card parked for a partial external limit (a legacy host's daily traffic cap, an API quota) holds every child behind it.** In each status sweep, check what the parked card still lacks. If it is a small remainder and the children do not need it, split the card. Comment on the parked card to finish now with what it has, report the shortfall as "received X = plan − pending N" and write the exact pending list into its report. Then `unblock` it (no live worker). Create a follow-up card with `--parent <it>` that waits until the limit resets, carries the **original totals** as its gate and refuses to load while sibling cards write the same DB. This is re-ordering, not loosening: say so in both cards and in the decisions file. Otherwise a few hundred missing files delay the whole chain by a day.
- When the job a chain waits on finishes before the cards' `SCHEDULED_UNTIL`, wake every waiting card now: confirm no live worker (`runs <id>` last run not running), comment why, then `unblock`. Each card re-checks the job state itself, so an early wake is safe, and waiting for the parked time wastes hours of GPU queue.
- Set the wake for a remote job at its earliest plausible finish, not at estimate + margin. The first time you saw it RUNNING only bounds its start from above: the job may have left the queue hours before. So the run can finish well before "first RUNNING + estimated duration". When the user says the job looks done, or any status sweep touches the thread, run `platform-cli kernels status <slug>` first. If it is COMPLETE, wake the card at once (comment + `unblock`). In the comment, restate the card's own post-run checks: COMPLETE does not mean training succeeded, so it reads the metrics/launcher logs. Also give the pre-approved next step, so the worker does not stop at "결정 필요".
- Before arming GPU pushes for a fixed time, list every cron and scheduled card that pushes on the same the remote platform account in that window, including other projects' one-shot jobs. A second concurrent GPU session can be refused, and the weekly quota is shared. Make sure the card body treats a session-limit refusal as "retry later, not counted", and state the combined quota estimate.
- **An overnight wait on a remote run has two silent failure points; design for both in the card.** (1) The auto-wake cron runs on the orchestrator's laptop, so laptop sleep delays every `SCHEDULED_UNTIL` wake by hours, and a remote run that dies early sits idle until morning. (2) A side watcher the card starts next to the run (early-stop checker, progress logger) usually exits when the run exits, so a resume relaunches the run without it. In the card: have the remote job write an exit marker (`exit=<rc> wall_s=` line) the next wake reads first; make the resume step relaunch every side watcher and check its pid; and when answering "the laptop was off, restart it", read the remote log for the real stop cause before blaming the laptop.

## Holding a card the user paused ("the GPU is busy, I'll tell you")
- When the user pauses a card whose worker already parked it with a `SCHEDULED_UNTIL=` retry, the auto-wake will still fire it. Re-park it without the marker. `schedule` refuses an already-`scheduled` card, so run both steps in one shell command while no worker is live: `hermes kanban --board <b> unblock <id> && hermes kanban --board <b> schedule <id> "<user hold reason, no SCHEDULED_UNTIL>"`. Run separately, the card sits in `ready` long enough for the dispatcher to claim it and push.
- Put the resume rule in the reason: the reviewer unblocks on the user's word, and any external rejection caused by the user's own use (e.g. a session-limit refusal) resets the card's retry count.
- Verify afterwards: `runs <id>` shows no new worker, `kanban_wake.py --dry-run` does not list the card, and the external resource is untouched (e.g. `platform-cli kernels status` → not found / no new version).

## Never block a card that is only waiting
- A `block` on a long external wait (TPU queue, the remote platform scoring) can loop into `block_loop_detected` and **auto-decomposition**.
- One such decomposition produced six child cards, one of them "push kernel exactly once". That child would have made a second, unapproved external push.
- In the card body, tell the worker:
  - Keep scheduling until a hard deadline, e.g. push+48h.
  - At the deadline, leave only a comment.
  - Never split the card into subtasks.
- A card that blocks twice for real spec questions trips the same detector (limit 2) even though nothing is waiting. When you answer the first block, answer every question the worker will predictably hit next (tool/permission allowances, sibling hard-coded values, file-count expectations), not only the one it raised.
- This includes the fallback branch of your own steering comments: on a card that has blocked before, never write "if X fails, `kanban_block`". Write "schedule with a HOLD reason (no SCHEDULED_UNTIL) and comment" instead; one fallback block tripped triage and spawned five duplicate children within a minute.
- If decomposition has already happened:
  0. Children can start within seconds: `reclaim` any child with a `worker_pid` before archiving, then check `git status` for files it already created.
  1. Confirm the children have no `worker_pid`.
  2. `hermes kanban unlink <child> <root>` for each child: the decomposer makes the children parents of the root, so the root stays `todo` behind them.
  3. Archive all the children immediately. The root then returns to `ready` by itself, so `unblock` is not needed (it answers "not blocked"). If the root must not run yet, `schedule` it right away, or the dispatcher claims it.
  4. Put the decisions for the original block reasons in one comment on the root, so the next run continues as a single card.
  5. Check git status (or the file baseline) for anything a child already ran.

## Completion watchers (background poll loops)
- Stop an old watcher by its pid (`kill <pid>` from the start response). Never use `pkill -f '<card ids>'` from inside the new watcher command. The pattern also matches the new shell's own command line, so the new watcher kills itself and no completion notice ever arrives.
- After any block, unblock or relink, restart the watcher with the current card list. A watcher that exited on a block, or whose list lacks newly inserted cards, stays silent.

## Re-ordering a queue: link the new parent before unlinking the old
- To move a queued child behind a different card, run `hermes kanban link <new_parent> <child>` **first**, then `unlink <old_parent> <child>`.
- In the other order, the child has no open parent for a moment, flips to `ready`, and the dispatcher can claim it and start a GPU job on a host another card needs.
- After the move, check `hermes kanban runs <child>` (it should show no runs yet) and `show --json` (status `todo`, parents = the new card). Leave a comment that says why the order changed.

## Design cards spawn their own implementation cards
- A design card assigned to `reviewer-bot` is dispatched to a worker within seconds. That worker may refine the design and create its **own** coder card, which duplicates the one you created.
- `complete` on the design card fails while its worker is live ("a live worker is running it").
- Pick one path:
  - Let the design worker create the implementation card, or
  - Write the design only to an outbox file and create just the coder card.
  - Keep the design as a board record without dispatch: `create ... --assignee reviewer-bot --initial-status blocked --body-file <design.md> --json`, then `complete <id> --summary ...` at once (no worker ever starts, so complete succeeds), then `create ... --assignee coder-bot --parent <design_id>`. The parent is already `done`, so the child is `ready` immediately.
- If duplicates exist:
  1. Compare `worker_pid`, start time, and files already present in the repo.
  2. Keep the further-along card.
  3. Archive the other with a comment that names the survivor.
  4. Fold any missing scope into a comment on the survivor.
