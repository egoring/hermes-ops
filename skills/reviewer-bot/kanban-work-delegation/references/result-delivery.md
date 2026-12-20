# Getting results to the user without being asked

Use whenever a card, delegate_task, or cron produces a result the user is waiting on.

- **Standing user rule: results arrive before he asks.** When you promise "I'll post it when it lands", the promise is yours, not the wake system's. At every turn, first check each pending result's artifact (card status/comments, subagent output file, submission status) and post anything finished in your own words before answering the new message. A "아직 안됐어?" from the user means this check was skipped.
  - Scan **every** card you created or chained this session (`sqlite3 ... where created_at >= <session start>`), not only the card the new message is about. That includes cards on other boards: a side-task helper card on the default board (cleanup, file moves) finishes in about a minute while the thread is busy with the main project, and goes unreported until the user asks. Chained cards (prep → notebook push → review) often finish while you are answering unrelated questions. A child card that auto-started and completed is just as much a pending result.
  - Treat `blocked` as the most urgent pending result: a worker block on a design conflict stalls every child in the chain, and a `notify`-mode subscription does not wake you to act on it. Report it with the decision options (and an @-tag outside quiet hours) the first time you see it — hours of a silently blocked chain cost more than one extra wake.
  - **Every card a dispatched review run creates (decision cards, follow-up fix cards) must be subscribed to the thread in the same run, decision cards with `wake`.** Review runs create cards with the CLI, which never auto-subscribes, so a decision card blocked on the user posts nothing and the whole chain idles until he asks "진행상황". Put the `notify-subscribe` line in the review-run checklist, and on any status question run `select id,status,datetime(updated_at,'unixepoch','localtime') from tasks where status='blocked'` first and lead the reply with what waits on the user and since when.
- **A visual deliverable (prototype/screen captures) is shown, not described.** A dispatched review run approves it in text only, so its notification never carries the pictures. When such a card reaches done, open the key before/after captures yourself, then post them as `MEDIA:` lines with your own per-screen findings (what improved, what still looks wrong). Treat "나오면 먼저 보여줘" as already overdue if the board shows it done.
- **Diagnose a missed delivery by path before fixing anything:** (1) card → `notify-list <id>` (no subscription?); (2) delegate/watch → grep `not admitted` / `admission_conflict` in `logs/agent.log` from the completion time; (3) cron → `cron.scheduler: Job '<id>'` lines (`delivered to ... message_id=` proves it reached the chat; `empty stdout` means nothing was printed); (4) quiet hours → the hold file. Correct any earlier "it was missed" claim the logs disprove.
  - (5) "The result came but I got no alert": check the chat itself before touching config. Read the thread's recent messages with the bot token (`GET /api/v10/channels/<thread>/messages?limit=N`, header `Authorization: Bot <token>` from the profile `.env`) and confirm the completion message, its `mentions` (contains the user id) and `flags` (0 = not suppressed). Pair it with `kanban_notify_subs.last_ping_event_id` = the completion event id. If both hold, the alert was sent and the gap is on the device side (app focus, thread mute, DND). Say that plainly, leave the subscription alone, and offer the costed alternative (a `wake` summary in your own voice) only as an option. This user's standing answer: keep the system, and put the @-tag into every substantive reply outside quiet hours.

- **CLI `hermes kanban create` does NOT auto-subscribe** (only the `kanban_create` tool does; CLI is excluded on purpose). After every CLI create whose result the user waits on (fable final check, review, GPU), subscribe the thread in the shape that has actually delivered here: `hermes kanban --board <b> notify-subscribe <id> --platform discord --chat-id <thread> --thread-id <thread> --chat-type thread --parent-chat-id <channel> --guild-id <guild> --notifier-profile reviewer-bot --delivery-mode wake` (no `--user-id`). `wake` goes through session admission, so it also needs the admission fix below.
- **`notify-list` showing the row proves nothing; prove the subscription FIRES.** After the card's first event (claim, heartbeat, review request), its `last_event_id` in `~/.hermes/kanban/boards/<b>/kanban.db` table `kanban_notify_subs` must have moved past the value it had at creation. A row whose cursor still sits at its creation event is not being processed (seen with `--user-id` + `--delivery-mode notify` rows: no ping, no log line, for hours). Compare against a row on another board that did deliver (`gateway.run: kanban notifier: woke agent for <id>` in the gateway log) and copy its shape.
- **For a result the user is waiting on, keep one delivery path that is proven in this chat:** cron delivery with `deliver: origin` (the scheduler logs `delivered to discord:<thread> ... message_id=`). It does not depend on subscriptions or admission. Two shapes:
  - no_agent cron + a script that prints one line only when a watched item changes (submission watchers);
  - for kanban cards, an agent cron gated by `monitor=<script>`: the script prints a deterministic snapshot (e.g. `sqlite3 ~/.hermes/kanban/boards/<b>/kanban.db "select id,status,assignee,substr(title,1,60) from tasks where created_at >= <epoch> and status != 'archived' order by created_at"`, no timestamps), so the agent runs only when a status changes. Its prompt runs `kanban show` on the changed cards, posts 2–4 lines of verdict numbers, tags the user on review/blocked/final verdict outside quiet hours, outputs exactly `[SILENT]` on the first baseline tick, and never changes card state. Restrict it to the terminal toolset and set `workdir` to the project.
  After the first real status change, confirm the scheduler logged `delivered to discord:<thread>` before trusting it.
  - The same shape covers external results that trigger analysis (e.g. each new submission score must be sized, judged and, on certain rounds, followed by a script run). The monitor prints only the watched rows (ref | status | score). The prompt carries every decision rule and threshold verbatim, with the current numbers and the no-submit and quiet-hour rules, because the job runs with no chat context. To add a step to an existing `no_agent` reminder at a fixed time, update it to `no_agent=false` with a prompt: the script's stdout becomes context, so the old reminder text still goes out first.
- **In-session shell watchers** (terminal `background=true` + `notify=true`, a loop over `hermes kanban show <id>` that exits when the number of done/blocked cards grows) are the light option while you are in the chat:
  - One watcher per chain, covering every open card. Each time you create or insert a card into the chain, start a fresh watcher with the full current id list; an older watcher never reports cards created after it.
  - It exits on the first done/blocked event. Restart it in the same turn you report that event, or later completions arrive silently.
  - Stop an old watcher with `kill <pid>` from its start result. Never `pkill -f '<id list>'` inside the command that launches the new watcher: that command line contains the same string, so pkill kills the new watcher as well and nothing reports.
  - On "진행상황 알려줘", read `show`/`runs` for every chain card directly rather than trusting the last watcher message.
- **A watcher script that exits 0 on every parse failure is silently dead.** A CLI that starts printing an update warning before its CSV header made a `stdout.startswith("ref,")` check treat every tick as "transient failure", so score alerts stopped for days with only `empty stdout` in the scheduler log. Find the header offset instead of testing the first line, and keep a failure counter in the state file that prints one loud line after ~3 consecutive parse failures. After fixing, run the script once by hand: backlogged results print immediately, which also proves the fix.
- **Gateway restart preflight.** Kanban workers run as children of the gateway process (`ps -o ppid= -p <worker_pid>`), and the dispatcher docs say a restart can kill them. Before proposing a restart window, list running cards on EVERY board (`sqlite3 ~/.hermes/kanban/boards/<b>/kanban.db "select id,status,assignee,worker_pid from tasks where status in ('running','review') or worker_pid is not null"`). Name each one and how long it has run. The worst moment is a GPU card polling a pushed remote job: the kernel keeps running, but a respawned worker may redo the card. Recommend "restart when running = 0" and offer a cron that announces that moment; do not restart over live workers without the user weighing the loss.
- **Renamed Discord thread => every async wake (delegate_task completion, watch notices) is refused with `admission_conflict`, retried every minute forever.** Cause: `gateway/session_automation.py::_route_identity` compares display fields (chat_name, auto_thread_created, auto_thread_initial_name) of sessions.json `origin` (creation-time name) against the last committed human message source (current name). Diagnose: `grep "not admitted for discord chat=<thread>" logs/agent.log`. Local fix patch: `~/.hermes/local-patches/route_identity_display_fields.patch` (re-apply after `hermes update`). **An approved gateway patch does nothing until the gateway restarts**: when its review passes, tell the user in that same turn and ask for a restart window (a restart drops the live chat turn and running workers, so check that no card is running first). Until it is live, never trust delegate completion to arrive: poll the subagents' output files at your next turn and report proactively. If the user declines the restart, treat the cron watchers as the delivery path for good. Route result-bearing work through watched kanban cards instead of delegate_task. Do not ask again for a restart window: the patch applies on the next natural restart.
- Cron no_agent delivery (`deliver: origin`) uses the live adapter and is NOT affected by the admission bug.
- **A completion notice's `Result:` line is only the first line of the summary.** A checker summary that opens with a skill-usage line (`🧩 스킬: …`) therefore arrives with no content at all. Read the full summary with `hermes kanban show <id> --json` (the last run's summary) before replying. Relay a final check as a decision packet in your own words:
  1. what it verified
  2. what is still unverified, and the defects with their severity
  3. the checker's advice, then your own view
  4. numbered decisions for the user, recommended option first, each with its gain and its cost, e.g. "hold the submit until the rehearsal passes: +~3 h, removes a silent-ERROR risk"
  
  Fix the reviewer's own operational defects that it flags (watcher scripts, markers) in the same turn as the user's "추천대로".
- **A watcher reports only what it was told to watch.** A submission watcher keyed on a `watch` list in its state file never discovers new refs; every submit card (or queued-submit script) must append the new ref with a note, and the reply that announces the submit names the ref and confirms the watcher entry. When the user reports a score you did not post, check the watch list before blaming delivery.
- Before deleting a no_agent cron that uses `quiet_hours.emit`, check `cache/quiet_hold/<name>.jsonl`: held 23-09 messages flush only on that same job's next daytime run, so deleting the job strands them.
- **"Delete the crons we don't use":** read the profile's `cron/jobs.json` and remove only jobs that are disabled or are one-shots whose repeat count is used up (`repeat.completed >= repeat.times`). Keep every enabled watcher and every one-shot still scheduled in the future, even when it belongs to another project in this profile. Leave other profiles' jobs alone and say so in the reply. Report three lists: removed (name and why), kept (name and purpose), not touched (other profiles). While reading the kept list, flag any jobs that collide in time or resource, such as two GPU pushes on one account minutes apart. Also flag recurring agent-mode jobs (`no_agent` false, hourly or faster) as cost candidates, but leave them for the user to stop: whether their series is finished is his knowledge, not yours. Before removing any job (especially an enabled one he waved off), save its full job object from `jobs.json` to a durable reviewer folder (not the 24 h scratch) and name the path, so it can be recreated.

## Route notifications through yourself (step 5)

```bash
hermes kanban notify-subscribe <id> --platform <p> --chat-id <id> --thread-id <id> \
  --chat-type thread --notifier-profile <orchestrator> --delivery-mode wake
```

`--delivery-mode` choices: `notify` pastes the worker's own summary into the chat;
`wake` wakes the orchestrator to read the board and speak in its own voice; `notify+wake`
does both. **Use `wake` when the user should hear one voice** — `notify+wake` leaks the
worker's raw summary and looks like the worker is answering directly. Re-running
`notify-subscribe` on an existing subscription updates it in place.
Every `wake` replays the orchestrator's whole chat context. Use `wake` for completion
and decision events, and `notify` for intermediate ones (review requested,
handed off), which a dispatched reviewer run already handles.

To watch another board's card from this thread, subscribe to it here. Remove it with
`notify-unsubscribe <id> --platform <p> --chat-id <id> --thread-id <id>` once the
dependency is gone. Otherwise its events keep landing in the wrong conversation.

**Moving a project's alerts to a new thread ("크론 답변 여기서 하게 해줘", or a handoff doc that moves the work to a new thread) has three layers; do all three in one script.** When a session resumes from a handoff doc that lists running cards, do this in the first turn without being asked: the old thread still holds every subscription, so completions land there and the user has to ask why nothing arrives here. Each `hermes kanban` CLI call takes ~20 s; give the script a timeout of ≥60 s per card (a 3-card subscribe/unsubscribe/list loop hit a 60 s limit halfway, leaving one card on the old thread), and re-list every card afterwards.
0. Get the new thread's `parent_chat_id` and `guild_id` from `state.db` table `sessions`, column `origin_json`, where `chat_id = <new thread>`. Do not assume the old thread's parent; read it.
1. Cron jobs: `hermes cron edit <id> --deliver <platform>:<chat>:<thread>` for every job of the project. A job set to "origin" follows the chat that created it, so pin it explicitly. Remove a watcher cron whose trigger already fired (e.g. an access-approval poller), rather than moving it.
2. Scripts: grep the profile's `scripts/` for the old thread id. Watchers that auto-subscribe new cards often hard-code it. The edit is worker work (unattended scripts belong to workers): open a helper card (backup, replace, `py_compile`, old-id hits = 0, new-id count), then re-run those greps yourself before reporting it done.
3. Card subscriptions: dump `notify-list` first and keep each card's delivery mode. For every open card, `notify-subscribe` the new thread **before** `notify-unsubscribe` of the old one, so no event falls into a gap. Then print the list again and check every card shows the new id.
Also update the thread id in the project skill note, or the next session's card template brings back the old thread.

**Live progress in the chat for a long worker job.** "Can I watch it here" means periodic
aggregates, not a stream. Stream the raw work only if it contains no restricted content
and would not flood the thread; neither is usually true. Recipe:
- The card makes the worker keep a `progress.json` with fixed field names: done/total,
  batches, failures, ISO start and last-update times, running cost, per-category rates.
  Post the field list as a card comment too.
- Create a `cronjob_manage` job with `no_agent=true`, a script in the profile's `scripts/`,
  `deliver=<platform>:<chat>:<thread>`, `failure_deliver=local`, every 30 min. The script
  prints one summary line with an ETA. It prints nothing when unchanged or not started, and
  warns **once** when progress stalls. Test it on a fake progress file first: fresh,
  unchanged and stalled cases.
- It costs no tokens and never sends restricted text (e.g. competition data).
- **Respect the user's quiet hours (23:00–09:00 local).** No-agent alert scripts must not
  print during that window. Route their output through a shared helper
  (`scripts/quiet_hours.py` `emit(msgs, name)` in the profile). Overnight it appends to a
  hold file and prints nothing. The first run after 09:00 prints "held overnight: N" and
  then the held lines. Test it on 22/23/00/08/09 o'clock timestamps. Your own @-mentions
  follow the same window: overnight wake-ups get a short reply with no tag. When the user lifts the window for specific work ("시간상관없이 알려줘"), scope the exception to those cards. Comment it on each card (approve/bounce/block results may tag overnight; this card only) so the dispatched review run follows it too. Do not set the global `OVERRIDE_UNTIL` file for this, because it also releases every unrelated cron alert overnight. Tell the user that other alerts stay quiet. Tell the user
  two things. Card-event wake-ups still post to the thread overnight; muting the thread to
  mentions-only silences them. A held duplicate-GPU alert costs up to one session of
  quota, so offer to exempt that single alert class.
- `hermes cron create --script` takes a script name only, with no arguments. To reuse a
  parameterised watcher (slug, state file, label, warn hours), have the card add a small
  wrapper script in the profile's `scripts/`. The wrapper imports the watcher's `check()`,
  calls it with fixed arguments, and prints through `emit()`. Before you register it, test
  it with a fake `status_fn` and a temporary state file. Then run it once for real: while
  the job is still running it must print nothing.
- Pause a progress cron once its job is finished (`hermes cron pause <id>`), and do not leave
  it posting "no change".
