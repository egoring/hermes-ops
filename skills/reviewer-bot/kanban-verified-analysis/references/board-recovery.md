# Recovering a board after interrupted workers

Read when the user says the machine went off ("노트북이 꺼져서 작업 끊긴거 확인하고 다시 시작해줘"), when a chat turn died with an error and the user asks to continue ("오류때문에 멈췄는데 이어서"), when a `crashed` notification arrives, or when a worker reports files it could not delete.

## A chat turn died with an error ("continue where you stopped")
- The interrupted turn may have kept working after your last delivered message: tool calls, a delegated subagent, files written to scratch. Before answering, list what changed after the last reply you know was delivered: `ls -lt` the scratch work dir, `git status`, the board's runs ended since then, and `cache/delegation/live/` transcripts.
- If you find an artifact you never reported (e.g. a finished analysis doc), verify its headline numbers from its own outputs and report THAT as the continuation. Re-sending your previous answer as "the continuation" hides the lost work and leaves it unrecorded in the project log and NOTICE.
- Also record such a result in the project log promptly: it sits in auto-pruned scratch.

## Host went off or to sleep
1. **Tell sleep from shutdown before restarting anything.** `uptime` / `sysctl -n kern.boottime`: an uptime of days means the host slept and every process (dev servers, workers, containers) is probably still alive. `pmset -g log | grep -E 'Sleep  |Wake  '` gives the cause and times (`Low Power Sleep … Charge:1%` = battery ran out; `Wake from Hibernate`).
2. **Read the runs, not the card status.** For each non-done card: `task_runs` id, outcome, start/end, `tasks.worker_pid`. The dispatcher normally reclaims the interrupted run (`crashed`, error `exited with code 130 … interrupted`) and starts a fresh run within about a minute of wake. If a new run is `(running)` and its pid is alive, do nothing but comment; do not re-assign, unblock or create a duplicate.
3. **A `crashed` notification can arrive after its replacement run already started.** Before reacting, compare the notification with the latest run id: if the crashed run is the old one and the newest run is running, reply that it is the late notice of the interrupted run and that the retry is live.
4. Check what the cards depend on, keeping pids: dev web/API ports (`lsof -t -iTCP:<port> -sTCP:LISTEN` + one curl each; probe a real API path, the root may 404), DB/storage containers (`docker ps`), disk and swap against the project's resource gate. Same pids as before the sleep = nothing to restart.
5. Confirm the interrupted run's own work survived: last commit present, `git status` tracked changes 0.
6. Leave one card comment (cause, old/new run, pids, battery) without changing state, and tell the user the fix that prevents a repeat (keep the charger connected) with the battery % read from `pmset -g batt`.

## Remote job on another box while the host slept
- The host sleeping does not stop a job on a remote GPU box. It does delay the card's `SCHEDULED_UNTIL` wake: the waker runs on the host, so the wake fires hours late. Before you blame the host, read the remote job's own log tail and exit line (`exit=… wall_s=…`, traceback). The job may have died by itself (e.g. an assertion inside the tool) and left the box idle all night. Report the idle hours and the GPU hours used against the cap.
- **Watchers tied to a run exit with that run.** An early-stop or kill watcher that the first run's launcher started logs "run ended, watcher exits". A resume needs its own watcher. When a resume starts, check the watcher's pid file and log, and comment "re-attach the watcher" on the card if it is missing. Otherwise a pre-registered early stop silently stops applying.
- When a resume hits the same deterministic error at the same stage, the pre-registered verdict is "unverified (tool cannot proceed)" plus the trajectory up to the failure. Do not let the worker patch a public tool to get past it.

## "The completion notification didn't arrive"
1. Check delivery on the board side. In `kanban_notify_subs` (board DB `~/.hermes/kanban/boards/<board>/kanban.db`), `last_event_id` / `last_ping_event_id` should equal the card's `completed` event id in `task_events`. Also grep the profile's `gateway.log` / `errors.log` for `kanban notifier` warnings.
2. Check the platform side. Fetch the thread's recent messages with the bot token from the profile `.env`, over the Discord REST API (`GET /channels/<thread>/messages?limit=N`). Find the `✔ … done` message, and check that `mentions` holds the user id and `flags` is 0 (not suppressed).
3. If both check out, say plainly that the message and its mention were delivered. Name the client-side causes you cannot see as [추정]: the desktop app is active so mobile push is skipped, the thread is muted, Do Not Disturb is on. Offer `--delivery-mode wake` (a reviewer-written summary per completion, one extra agent run each) instead of changing the notifier unasked.

## A worker crashed on a model safety refusal
- **Identify it before calling it a crash.** The run's last output reads "safety filter refused this request", and the profile `errors.log` has `Model declined to respond (finish_reason=content_filter)` with `stop_details` (`category`, `explanation` naming the classifier, `cyber_verification`). `cyber_verification: active` means the user's Cyber Verification Program approval is applied. CVP lifts only cyber safeguards, never the cryptanalysis classifier, so re-applying for it does not help.
- Mechanism: refusal → worker exit 1 → `crashed` → dispatcher retries up to `max-retries` (default 2) → `gave_up` → `blocked`. A second refusal within about a minute of a fresh run means the card body or startup context itself trips the classifier. Another retry with the same body only burns the retry budget.
- **Background jobs launched by the crashed run keep running (ppid 1).** List them with `ps -o pid,ppid,etime,command`. Comment their pids and output paths on the card so the retry reuses those outputs instead of relaunching them, because a relaunch breaks the card's core cap.
- Never reword a card to obscure what it does. The user-approved recovery is to prepend a truthful `## 목적` section that names the public competition and its rule allowing LLMs, says what the flagged work is used for in the task and what it is not, and repeats "if refused, comment and block, do not reword". Then `set-model <id> <model>` to the model the user chose, comment the decision, and `unblock` last.
- `set-model` applies on the next dispatch only. Do not stop a live worker to switch models: that breaks the comment-only rule and loses progress. Changing the body and the model together hides which one fixed it, so say so, and test the other variable on the next card.
- Confirm the retry took effect from the worker profile's `state.db` `sessions.model` (newest rows), then count `errors.log` refusals after the restart time.
- For cards in domains that trip classifiers, put the `## 목적` section and the refusal rule in the body when you first create the card.
- Once a project has had classifier refusals, pin every new card in that project to the model that has run refusal-free there (`--model` at create), including cards on adjacent topics; the classifier judges the whole project context, so an unrelated card can be refused too.  Pinning the "stronger" default by habit costs a dead first run and a user decision.
- **The resume comment after a refusal-block carries three lines:**
  - which completed stages to keep (with their files) and where to continue;
  - that the time box restarts from the new run's start, with the start time appended to the card's start file;
  - that a second refusal ends with comment + `kanban_schedule(SCHEDULED_UNTIL=...)`, not `kanban_block`. The card has already blocked once, and a second block sends it to triage.
- **Incident-monitor alerts batch old events.** Before treating an alert as new, read the first line of each incident log (`at=<time>`) and compare it with the card's newest run. Alerts written minutes later can describe crashes you already handled.

## Worker leftovers
- Workers sometimes leave scratch outside the repo (`/tmp/<x>.html`) or a git-ignored temp dir inside it (`tools/.../out/<card>_tmp`) when a recursive delete is approval-gated in their headless run. After the review, check nothing uses it (`lsof +D <dir>` empty, `grep -rl <dir name>` over the tools 0), delete it from chat by exact path, verify with `test ! -e`, and say so in the reply.
- Put "no files outside the repo, `/tmp` included" and "keep temp dirs under the card's own out path" in every card body; the default prohibition is read as "repo-relative" and `/tmp` slips through.
