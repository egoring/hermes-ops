# "Is anything running?" / "can we continue where we left off?" / "can we ship before it finishes?"


Answer from the machine and the board, not from memory. Run one batch:

1. `ps aux | grep -iE "python|bench|eval"`: the worker's actual script, its CPU% and start time.
2. `hermes kanban list | grep -viE "done|archived"`, then `kanban show <id>` on each live card for
   the round number and the latest review summary.
3. `ls -lat <card output dir> | head` and the tail of its run log: what was rewritten and when.
   An empty log next to a busy process means the process is still running, not that it hung.

Report per card: what finished, what is running and for how long, and the headline counts
(e.g. how many games passed the fidelity check). Flag counts that look like a spec defect
rather than a worker defect.

**"How can I see what is running from Discord?"** Offer a no-agent status-board cron at fixed hours (e.g. 9/12/15/18/21 local, through quiet-hours `emit()`). It prints one screen:
- box up/down, host-disk free, running job names, and the progress line of the live run
- RUNNING/QUEUED kernels
- best score and PENDING submission refs
- live cards with a status icon and assignee
Long-dead blocked cards are skipped. Pair it with the box-down gate cron, so an outage is reported within minutes instead of through a worker's report. `/kanban --board <b> ls` in the thread is the instant, card-only alternative.

**"Summarise everything so far into an md and upload it"** means a file attached in the chat
(`MEDIA:<abs path>`), not a the remote platform or git upload. Refresh the live facts in one batch first
(submissions list with status and score, every live card's status and last events, `git log`,
remote job progress), because a result often lands while you write. If one did, put it at
the top of both the file and the reply. File sections, in order: header (time, competition,
deadlines, current best, [measured]/[estimated] legend) → submissions table → completed work
by phase with key numbers → in progress with ETAs → decisions needed, each with options and an
advisory pick → ops state (quota, box, active crons, cards) → risks and unverified items →
file locations. Write it in scratch, not in the repo. In chat, give only the new result and the
decisions list, plus the `MEDIA:` line.

**Blocked-on-decision cards are the first line of every status answer.** A coder `block` asking for a choice, or a decision card a review run created (`--initial-status blocked`, assignee = you), wakes nobody under `notify`: the whole chain sits behind it for hours while the chat stays silent. In the status batch, select `status='blocked'` cards with how long they have been blocked, open each one's last comment/summary, and lead the reply with them as numbered decisions (options + measured numbers + advisory pick). Own the delay in one line if it went unreported. When a decision lands, record it on the decision card, unblock/complete it there, and re-check that every downstream card's `parents:` now resolves.

**"What do I need to decide?" / "진행상황" after a chain of `notify`-subscribed cards:** several cards may have been approved by review runs while the chat stayed silent, each review ending with its own "결정 필요" / 🟡 list. Pull the last summary of every card closed since your last report in one query (`sqlite3 -readonly "file:<board db>?mode=ro" "select summary from task_runs where task_id='<id>' order by id desc limit 1"` per card) and read the key numbers from the artifacts the summaries cite (e.g. the extraction REPORT). Then reply: per-card one-line verdict with the gate numbers, then ONE numbered decision list merged across cards (each item: what, the measured number, an advisory pick), grouping small 🟡 follow-ups into one "후속 묶음" item, and offer "추천대로" as the one-word way to accept all picks. On "추천대로", record each pick where it lives (decisions file / spec docs) before creating follow-up cards, and say which items you deferred for numbers.

**Read a card's body and comments before listing its to-do items in a reply** (`select body from tasks where id=…`, plus `task_comments`). A follow-up card a review run created often gains items by comment after creation; describing an item from inference, even tagged [추정], produced a wrong line that needed a `정정:` next turn, while the read is one query.

**A card can close without you noticing.** Small cards (a figure script, a doc edit) finish within
minutes. When the user cancels or changes their mind right after you dispatch, `kanban show` before
replying: if the card is already done, say so, list the artifacts it left (and that nothing was
published), and offer removal as a separate cleanup instead of claiming it was stopped.
A `request-review --reviewer <self>` spawns a separate
reviewer run of your own profile that may approve and complete the card on its own
(a chat-side `complete` then fails with "unknown id or terminal state": post your check as a
comment instead). Before
telling the user a card is "still running" or summarising a build, `kanban show <id>` and read
the run list and last events; if a reviewer run already completed it, re-read the result files it
cited (hash the artifact, open the summary JSONs) and report that verdict as confirmed-by-you.

**"Is there anything left to do?"** First sweep for loose ends: runs whose result files exist but whose card was never judged. A wake cron keyed on a process pattern can miss them. Judge each one from its raw files against its pre-registered gate, then `complete` it. Remove the watch crons of finished phases in the same pass (`hermes cron remove <id>`). Only then list the remaining options as a table: expected Δ, cost, verdict. Say plainly when no experiment is worth starting, and name the cheap standing work instead: daily public-notebook watch, and the final-slot selection.

**"Did we miss anything?" / "review everything"** — run this checklist in one batch and report each line as fixed / OK / needs a decision:
- Work-log doc: `grep -n "^## Phase"` against every card closed since the last sweep. A phase judged in chat or by a reviewer run often has no section (project rule C4). Hand the missing sections to helper-bot with "copy the numbers from the card's last reviewer comment, no recomputation", path-only commit.
- Board: `kanban ls` minus done/archived. Archive long-blocked cards that later phases superseded, with a one-line comment saying which.
- Crons: every job's target terminal? Remove finished-phase one-shots and jobs paused for a week or more. Keep any watcher with a PENDING target, including another competition's submission.
- Our uploads: confirm each private Dataset is really private with an anonymous request (`curl -s -o /dev/null -w "%{http_code}" https://www.platform-cli.com/api/v1/datasets/view/<owner>/<slug>`: 403 = private). Run a known public Dataset alongside it as the 200 control.
- External-data ruling: re-read the host post in the browser and quote the condition we meet, plus any unanswered objection.
- Final slots: whether the user has selected them, and what auto-selection would do on a displayed-score tie.
- In a code competition, a scored submission is fixed: its hidden-test run is already done. Public weights changing later cannot affect it, so do not list a "final-day sha check" for scored submissions. That check applies only to a new submit.
End with the numbered decisions for the user, and @-tag outside quiet hours.

For a resume check, add two things to that batch: `kanban show` on every **blocked** card (its
last comment records why it stopped and what the re-issue plan was), and the output directory of
the most recently closed card. Collected-but-unjudged data is the usual loose end — a collection
card closes "done" while the comparison it fed was never made — so say explicitly which numbers are
raw and not yet a verdict. End with one recommended next step and why (prefer the one that feeds a
pending decision and has no external blocker), then ask.

If the user proposes shipping before the card closes, do not answer "wait for review"
reflexively. Look up which pre-declared gates control *that* artifact. Recompute each one from the
raw results file yourself: completion status, max step time, win counts under the declared
seat-dedupe rule, and per-opponent regression. Hash the file you are handing over against the
copy that was measured. If those gates pass, recommend shipping now, with the post-ship criteria
and the control slot that must stay. The still-running gates keep deciding only the artifacts
they were declared for.
The same applies to "is there anything to submit?" while a push card is still writing docs: the
remote job often finishes long before the card closes. Run `kernels status <slug>` and read the
downloaded log's gate lines (ERRORS, WEIGHTS md5, PARITY, G, EST_SEC) yourself. Then give the user
two labelled options, "final check, then submit" (recommended if the agreed condition said so) or
"submit now", and say which exact words trigger each.

## Pausing for the night / machine shutdown ("노트북 꺼야 돼서 끊을 수 있을 때까지 끊고 기록해둬")

The user is about to power off the host that runs the board's workers. One batch first: `kanban list` minus done, `kanban runs <id>` + `tasks.worker_pid` for each live card, `git status --short` + last commits, `docker ps`.
1. **A card that started minutes ago: ask or follow the user's word, do not reclaim on your own.** "끊을 수 있을 때까지" can mean "let this one finish"; a reclaim kills a worker that was about to commit cleanly. If he says let it finish, make sure nothing is queued behind it (no ready/todo children) so the board goes quiet after it.
2. **Shutdown mid-run is recoverable, say how:** the run shows crashed/released on next boot and the dispatcher retries (within `--max-retries`); committed work survives, uncommitted edits stay on disk — check `git status` before the retry overwrites anything.
3. **Write `<project>/docs/HANDOFF.md`**: stop point + how to check the live card after restart, running containers + their `compose up -d` commands, what is done (paths of deliverables), next steps with the planned card split and the measured estimate range, open company requests, open 🟡. Point "이어서 진행해줘" at this file.
4. **Move scratch-only artifacts into the project** (summary screenshot decks, build scripts that made the deliverables, probe outputs the next step cites) — scratch is pruned after 24 h idle, which a weekend shutdown exceeds. Comment on the live card to commit them with its docs commit so the tree ends clean.
5. On the follow-up "진행하는 거 있나": re-run the batch (list, runs, worker pid alive, `git status` empty, last commits) and answer "safe to power off" or what is still live; containers stopping with the host is fine.

## "Can I restart the gateway now?"

The kanban dispatcher runs inside the gateway, and every worker (`kanban_worker_client`) is its child process, so a restart kills all live runs on **every** board, not just this project. Check before answering:
- For each `~/.hermes/kanban/boards/*/kanban.db` (read-only), `select id,title from tasks where worker_pid is not null`. For each pid, confirm with `ps -o ppid=` that its parent is the gateway pid.
- Killed runs come back as `crashed`, and a card whose effective retry limit is 1 goes straight to `gave_up` and needs a manual revive. Downstream `--parent` chains then stall.
If any worker is live, recommend restarting in the gap between chained cards (after the running card completes, before its child is claimed). Name the cards that would die on each board. If no worker is live, say restarting is safe. The current chat turn is cut either way, which is harmless.

**If the user must restart right now**, answer "yes, restart" within one or two quick batches:
1. Do not `reclaim` or stop the workers first. A reclaimed card goes back to `ready` and the dispatcher starts it again before the restart happens.
2. Check that no worker is in the middle of a write that a kill would leave half done (`ps` for the seed/DB loader, a deploy script, a push or submit). If one is, tell the user to wait for that step only.
3. Comment a resume memo on every live card, on every board: the cut is not a failure, which steps the `진행 k/N` heartbeats already record as finished, which uncommitted files on disk must not be reverted, and which remote process to look for before starting it again.
4. Say what survives: remote jobs whose parent is pid 1 (check over ssh), demo servers, containers. A job running inside a worker's foreground ssh may be cut and is simply re-run.
5. Ask the user to write one line in the thread when it is back. A `notify+wake` card also sends a `crashed` notice once the new gateway reclaims it, but `scheduled` cards and other boards send nothing.

**After the restart (on the user's line or the `crashed` notice)**, check before saying "running again":
1. The gateway's start time (`ps -o lstart`) is newer than the killed run, and the worker log (`~/.hermes/kanban/boards/<b>/logs/<id>.log`) ends in a draining/paused line. That makes it an interruption, not a failed implementation; say so first.
2. Each card has a `worker_bound` event and heartbeats that keep arriving. A `spawned` event with only a `kanban_worker_client` process is not working yet: while an update is still finishing, the actual worker (`managed_worker`) starts a minute or more later.
3. If the restart came with an update, `update.log` says it completed and `hermes --version` shows the new version.
4. Parked cards were released, remote jobs are still alive, `git status` holds what you expect, and no card went to `gave_up` (revive it if so).
5. Post a comment replacing your resume memo on any card that moved on before the restart (e.g. the work was committed and is now in review). The new run reads the old memo as current and would look for uncommitted files that no longer exist.

## "Did the login drop?" / "is this running on Opus?"

Answer from records, not config alone:
- **Login/credential drop:** `select task_id,id,outcome,error from task_runs where started_at > <recent>` on every board — a credential rejection shows as `crashed` with "terminal provider error (exit 78)" on several cards in the same minute. Check whether they were already unblocked and re-claimed (newer runs with heartbeats after the fix) before saying anything is still broken. A second block on any card during the outage can trigger auto-decomposition — scan for `created_by='auto-decomposer'` cards in the same pass.
- **Which model is actually running:** the per-run model lives in the worker profile's `state.db` (`select id, model, title, started_at from sessions where started_at > <recent>`), plus `tasks.model_override` for pins. Report per role (implementation vs review vs chat) with those values; a profile's `config.yaml` default is only what a run uses without a pin. If he only asked to confirm, change nothing.

## Completion notices for work already reported

**A background-process completion notice is not a new request.** When a job you already harvested
finishes, reply in 1–3 lines: which job it was, that its numbers are already in the last report
(or what changed if the final count differs), and what is still running. Do not re-report. The
same holds for a late "handed off for review" or "completed" notice about a card whose approval
you already relayed.

## Checking a result in a turn started by a notice

A turn that a board notice starts has no user present, so the approval policy (`approvals.unattended_mode`) can refuse tools that run arbitrary Python (`execute_code`, `browser_exec`) while the same tools work in a turn the user starts. When that happens:
- Do the pre-check with plain commands: `jq -c` to flatten two JSON snapshots into sorted lines and `diff` them, `sqlite3 -readonly` for board state, `curl | sed | grep` for rendered text, titles and table rows, and the repo's own committed check scripts.
- Do not push the refused Python through a terminal heredoc, and do not change the approval setting yourself. The refusal is the user's policy; name the setting and its trade-off once and let him choose.
- Write the batch without any delete step, because one flagged part refuses the whole command, including its read-only checks. Unpack a commit with `git archive <sha> <paths> | tar -x -C <profile scratch>` and leave it for the scratch pruning. Keep container checks and cleanup out of the batch that holds the checks you need.
- Send several short commands in parallel instead of one long chained script, in any turn: the command guard can refuse an oversized one-liner outright, and a split batch loses only the refused part.
- To tell whether a lint or type error came from the card, run the tool on the unpacked commit and compare with `git diff --name-only <base> <commit>`. The live working tree may hold another running card's edits.
- List what stayed unchecked (usually layout and mobile width) and say who covers it: the review run or the final check.
