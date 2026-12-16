# Scheduled alerts without token cost

## Contents

- Use no_agent cron for anything a script can decide
- Delivering an alert to the user's desktop
- Moving ops alerts to a dedicated alert channel
- Edge-triggered, not level-triggered
- Standard fleet automation set
- Measure before claiming a threshold
- Usage/cost reporting spans profiles

## Use no_agent cron for anything a script can decide

A cron job with `no_agent=true` plus `script` runs the script on schedule and delivers its
stdout verbatim — no LLM call, zero tokens. Reserve agent-backed jobs for work that genuinely
needs reasoning. Resource alerts, usage reports and health checks are script work.

```
cronjob_manage(action='create', name='...', schedule='0 9,21 * * *',
               script='resource_alert.py', no_agent=True, deliver='local')
```

Scripts resolve under `~/.hermes/scripts/`. `.sh`/`.bash` run via bash, anything else via Python.

**Empty stdout sends nothing.** That is the watchdog pattern: the script stays silent when there
is nothing to report, so a daily job does not train the user to ignore it. Non-zero exit or a
timeout does raise an error notice.

When the job posts to a chat platform itself (its own HTTP call), keep `deliver='local'` so the
scheduler does not also echo the stdout into a channel.

A pipeline job whose script prints a summary on every run (hourly collector, nightly submitter,
checker) must not be registered with `--deliver <discord>`: each run's stdout becomes a channel
message — 24 a day for an hourly job, inside the user's 23–09 quiet hours, and "STOP"/skip lines
count too. Register such jobs `--deliver local --failure-deliver <discord target>` and send only
the human-facing report (weekly summary) to the channel. Failure notices bypass quiet hours, so
night-scheduled jobs alert at night when they fail. Check every registration line in a runbook
for this before activation, and run each wrapper once by hand to see what it prints.

## Delivering an alert to the user's desktop ("알림은 여기로")

In the Hermes app a cron job's `origin` delivery to a local/desktop chat is a history NOTE: it is
injected into the agent's next turn and does not show up live on the user's screen. The
`Cronjob Response` block you receive is not proof the user saw anything — never report "도착
확인" from it. Say this BEFORE re-pointing anything when the user asks for alerts "here": the
route that is both visible and confirmable is a Discord channel (the user can see the test
message; a Mac banner can't be confirmed from here — `screencapture` needs Screen Recording
permission). Recommend a dedicated Discord alert channel (next section) as the default and offer
the Mac banner only as an extra. If you add one anyway, have the script raise a macOS
notification itself and keep the chat note as the record:

```python
def _mac(title, body):  # same pattern as hermes-hub notify.py
    s = f'display notification {json.dumps(body[:200])} with title "Hermes" subtitle {json.dumps(title[:80])}'
    subprocess.run(["osascript", "-e", s], check=False, capture_output=True, timeout=10)
```

Give the script a `--test-mac` flag and ask the user whether the test banner appeared:
`osascript` exits 0 even when Notification Center permission hides it.

Re-pointing an existing job to "this chat": `origin` is stamped only at CREATE from the creating
session's env, and `update deliver=origin` does not re-stamp it (the job keeps the old chat, or
falls back to the home channel when it has none). Create the job anew from the target chat
(omit `deliver`), check `origin.chat_id` in `cron/jobs.json` equals this session's id, then remove
the old job. A chat-bound alert keeps going to that chat after the user moves to a new session —
note that in the handoff memo.

To test a send-once alert without waiting for a new hit: back up its state file, drop one
already-alerted id, `cronjob_manage(action='run')`, then diff the state against the backup (the
run re-adds the id) and delete the backup.

If the user can't confirm the banner, revert to Discord immediately: flip the script default back
to sending (opt-out flag like `--no-discord`), set the cron `deliver` back to `local`, send one
Discord test message, and ask them to confirm it arrived.

When two alert sources overlap (e.g. a hub "long thread cost" alert and a session-bloat watch),
don't silence one on Discord in favour of an unconfirmed Mac banner. The real complaint is usually
alerts cluttering the chat channel. A dedicated alert channel removes it, and the two alerts use
different criteria (cumulative $ vs per-call context), so they rarely fire together. If you do
build a per-alert toggle, default it to the old behaviour. When the reason for it goes away, save
the diff to a `.patch` in the backup dir (`git apply --check` it), `git checkout` the files, and
remove the env line rather than committing dead code. launchd jobs that source an env file on
every run pick changes up without a reload.

## Moving ops alerts to a dedicated alert channel

Recommend it once automated alerts share the user's chat channel with bot conversations. The
benefits are a clean chat, separate notification settings per channel, and alerts you can look
back through. Steps:

1. The user creates a private text channel, grants send + read-history to every bot that will
   post there (the script-sender bot plus each profile whose cron delivers there), and pastes the
   ID.
2. Verify the ID with each bot's token: `GET /api/v10/channels/<id>` should return `type 0`, the
   expected `name`, and the fleet's `guild_id`. This catches a guild or category ID pasted by
   mistake. Never print the tokens.
3. Inventory every sender of the old channel before editing:
   `grep -rln <old_id> ~/.hermes/scripts ~/.hermes/profiles/*/scripts ~/.config/hermes-hub`.
   Shared sender modules can have per-script duplicate constants. Then walk every profile's
   `cron/jobs.json` (default + `profiles/*/`) for `deliver` AND `failure_deliver` containing the
   old ID. Leave project-specific watchers (one competition's stall watch) where they are.
4. Back up all touched files and each `jobs.json` into one dir. Change the constants and the hub
   env, then run `hermes -p <bot> cron edit <id> --deliver discord:<new>` or
   `--failure-deliver discord:<new>` per job.
5. Re-walk the jobs and re-grep. The old ID must be gone except in the deliberately kept senders.
   Then send one test message per sending bot (`_notify.send` for the script path, a direct
   `POST …/messages` with `allowed_mentions.parse=[]` for each cron bot, `hub_agent.notify --test`
   for the hub) and ask the user to confirm the count that arrived.
A job whose `Last run` says `not delivered … 404 Unknown Channel (10003)` targets a channel or
thread that no longer exists (old threads die quietly; the status is `delivery_failed`, not a
script failure, so "failed" grep sweeps can miss it). Walk every profile's `cron/jobs.json` for
`last_status != ok`. Re-point it to a target the SAME profile already delivers to successfully
(another of its jobs with `last_status: ok` proves that bot token can post there; the shared alert
channel is the usual pick), back up `jobs.json`, `hermes -p <bot> cron edit <id> --deliver
discord:<id>:<id>`, then `hermes -p <bot> cron run <id>` and confirm `Last run … ok` in `cron list`.

6. Keep the channel out of every profile's `allowed_channels` (send-only, so the bots don't react
   to replies there). No gateway restart is needed: scripts and the hub re-read their config on
   every run, and cron delivery reads `jobs.json` at fire time. Record the new ID in memory and
   the handoff memo.

## Edge-triggered, not level-triggered

Alerting every run while a threshold stays breached is noise the user tunes out. Persist the
last state and alert only on transitions:

- newly over threshold → warn (with mention)
- still over → send nothing
- recovered → optional quiet notice, no mention
- breached again after recovery → warn again

Keep the state in a small JSON file beside the script, keyed by check name. Verify the
transition logic by running the script three times with a deliberately low threshold, then the
real one — assert warn / silence / recovery in that order. Reading the code is not verification.

## Standard fleet automation set

Three zero-token jobs worth proposing once a fleet runs kanban daily. Share one sender module
(`~/.hermes/scripts/_notify.py`: token read from a bot profile's `.env`, value never printed,
splits at ~1900 chars, `allowed_mentions` with `parse: []` + `users`) and keep every job
`deliver='local'`, since the script posts itself.

| Job | Schedule | What it does |
|---|---|---|
| kanban anomaly watch | every 30 min | For every board except `_archived`, read `task_events` by id watermark (DB opened `mode=ro`) and alert on new `crashed`, `reclaimed`, `gave_up`, `protocol_violation`, `block_loop_detected`, plus `blocked` tasks older than 24 h (once per task). On crash/reclaim, save evidence to `~/.hermes/kanban/incidents/<board>_<task>_<event>.log`: payload + last 200 lines of `boards/<b>/logs/<task>.log` + `gateway.log` ±3 min. That turns an unexplained-crash issue into data that accumulates. |
| daily backup | 04:30 | `hermes backup -o ~/.hermes-backups/ -k 7`; silent on success, mention on failure or when free disk drops below 10 GB. |
| weekly metrics | Mon 09:10 | Key numbers + delta vs the previous 7 days as plain lines (Discord does not render tables); the full markdown table goes to a git-ignored `reports/weekly/<YYYY-Www>.md`. |

A fourth job when the user wants to *see* that a spoken request (e.g. "final check") really changed
reasoning effort — **effort watch**, every 5 min, three signals:
- 🎚 task effort set: `task_events.kind='reasoning_effort_set'` on any board (payload has the value).
- ⚙️ profile default changed (mention — it moves cost): compare each bot's effective effort with the
  last run's. Resolve it the way the gateway does — `agent.reasoning_overrides[<model.default>]`
  over `agent.reasoning_effort` — by parsing `config.yaml` with `yaml`, not a regex.
- ✅ actually applied: new rows in `profiles/<bot>/state.db` `sessions` whose
  `json_extract(model_config,'$.reasoning_config.effort')` differs from the profile default
  (watermark on `started_at`). This is the proof; 🎚 without ✅ means set but not yet run.

A fifth job when workers wait on long external runs (remote jobs, GPU training) — **kanban
auto-wake**, every 15 min. `kanban_schedule` only parks a card in `scheduled`; it creates no timer
and nothing in Hermes parses its reason, so a parked card stays parked until someone runs
`unblock` (cards sat hours past their own `SCHEDULED_UNTIL=`). Telling workers "schedule instead
of sleep" without a waker just turns crashes into silent stalls. The waker:
- reads `status='scheduled'` cards (DB `mode=ro`), takes the latest `scheduled` event's `reason`,
  matches `SCHEDULED_UNTIL=(\S+)`, parses with `datetime.fromisoformat` after stripping trailing
  punctuation (naive → KST);
- leaves cards WITHOUT the marker alone (reviewer/human parks);
- wakes due cards via `hermes kanban --board <b> unblock <id> --reason "[auto-wake] …"` (unblock
  accepts `scheduled`); counts prior wakes from `task_comments` bodies CONTAINING the tag
  (`like '%[auto-wake]%'`) — the CLI stores the reason as `UNBLOCK: <reason>`, so a prefix match
  counts 0 forever and the cap never fires; stops at a cap (12) with a one-time hang alert;
  one-time alert for an unparseable marker;
- skips boards whose DB has no `tasks` table (empty boards exist); silent when nothing happened.
Test: parser cases (offset, naive, `Z`, garbage) + `--dry-run` against the real boards — it must
list only overdue marked cards and write no state file. After the first real run, prove the whole
chain from the DB, not the script output: card `scheduled → ready` with an `unblocked` event, the
comment counted as 1 by the script's own query, a new `task_runs` row for the assignee within one
dispatcher tick (~1 min, `gateway.log` "spawned=1"), and a second `--dry-run` silent. Before enabling, tell the user which
already-overdue cards the first run will wake (each re-spawns its assignee) and let them exclude
any. Pair it with the worker rule in the shared AGENTS.md (comment status → `kanban_schedule` with
the marker; waiting is not a block reason) and a behavior test for it.

`hermes config set agent.reasoning_effort <v>` prints "not a recognized config key" but it is the
key the gateway reads (`hermes_constants.resolve_reasoning_config`); add `--force` to silence it.

Test each before scheduling, and report the tests:
- **Watcher.** The first run must save a baseline and send nothing, and long-standing blocked tasks count as baseline, or the first run floods the channel. `--dry-run --since-id <past id>` must replay known past crashes. A second real run must print "nothing new". Run `save_evidence` on a real past crash into a scratch dir and check the three sections. Send one real test message, then `cronjob_manage(action='run')`.
- **Backup.** The wrapper must not alert on the benign race where a file vanishes mid-archive: `hermes backup` exits non-zero with `Archive kept, but N file(s) could not be added` + `[Errno 2]` lines when a cron prunes its `cron/output/*.md` during the run, yet the zip is complete. Treat rc as 0 only when that line is present AND every visible error line is `[Errno 2]`, under any path; any other error, such as a permission error or `SQLite safe copy failed`, still alerts. Do not limit the check to `/cron/output/`. Files also vanish from `logs/process-output/proc_*.log|.exit`: one run while the Mac was awake had 78 of them. The CLI shows only 10 error lines and then `... and N more`, and a cron alert that shows only the tail hides the line that caused the failure. Write the full output to `last_run.log`, and wrap the run in `caffeinate -i`. If the Mac sleeps mid-run, the archive spans hours and collects more vanished files. Prune is skipped on any archive with errors, so a week of incomplete runs piles zips beyond `-k`; check the zip count. Fix: prune in the wrapper after a success verdict. Run `ls -t "$OUT"/hermes-backup-*.zip | tail -n +8 | while read z; do rm -f -- "$z"; done`, then `unzip -tq` the newest zip. Check the job's last 7 output files for `Status: script failed` before trusting "silent = fine", and replay the fix against the stored failing log. Time one real run and note its size. Extract `kanban/boards/<b>/kanban.db` from the zip and run `pragma integrity_check` plus a task count. Simulate failure by putting a fake `hermes` that exits non-zero first on `PATH`, against a copy of the script with a scratch output dir, and confirm the alert fires.
- **Effort watch.** On a scratch board, create a task `--initial-status blocked`, set xhigh →
  `--dry-run` must show 🎚; `unblock`, wait for `done`, real run must send 🎚 + ✅ (and the
  session row shows `xhigh`). Flip one bot's default with `config set … --force` and back → two ⚙️
  alerts; `diff` the config against a pre-test copy to prove it was restored. A `--since <epoch>`
  replay over old CLI sessions finding nothing is expected (they ran at the default).
- **Weekly.** Cross-check the posted numbers against direct `sqlite3` counts for the same windows, then `.gitignore` the reports folder before the first run writes into a tracked repo.

`hermes backup` already excludes the code checkout, venvs, `node_modules` and profile
`cache/` except media/citations. A profile whose `du` shows tens of GB (usually
`cache/scratch`) backs up far smaller than `du` suggests; the zip grows mainly with the profiles'
`state.db` files (1–1.5 GB DBs on two bots gave a ~1.5 GB daily zip, ×7 kept ≈ 11 GB), so measure
one run and the `~/.hermes-backups` total instead of estimating from `du`.

## Measure before claiming a threshold

On macOS: `shutil.disk_usage(path)` for disk; `vm_stat` page counts plus `sysctl -n hw.memsize`
for memory (treat free+inactive as available); `os.getloadavg()[1] / os.cpu_count()` for
sustained CPU, where 1.0 means the cores are exactly saturated.

## Usage/cost reporting spans profiles

`hermes insights --days N` reports only the profile it runs under. Sum across homes for a fleet
total:

```bash
HERMES_HOME=~/.hermes/profiles/<bot> hermes insights --days 7
```

Its cost figure is an ESTIMATE from the price catalog and omits sessions with no pricing data —
so a profile can show huge token counts and a tiny dollar figure. Parse the `Unknown: N session(s)`
line and surface it with the total; presenting the estimate as the bill understates it.
