# Gateway ops: topology, updates, restarts, model switches

Moved verbatim from SKILL.md. Read before any gateway restart/migration, `hermes update`, SOUL/AGENTS edit that must go live, or a model change.

## Contents

- Gateway topology: one multiplexed gateway
- Updating Hermes (`hermes update`)
- Skills vanished ("플러그인이 빠졌다", a big "No longer available" list)
- Editing prompts — always verify the restart landed
- Switching one bot's model
- A new model generation (whole-fleet switch)
- Stale OAuth token in auxiliary calls

## Gateway topology: one multiplexed gateway

The supported direction is one host gateway (default profile, launchd `ai.hermes.gateway`)
serving every profile; per-profile gateways are a deprecated compatibility mode. Each bot still
connects with its own token and uses its own model/SOUL/memory/keys/`terminal.*` per turn.

Migrating (needs user approval — it SIGTERMs every bot gateway):
1. `hermes gateway migrate --multiplex --dry-run` — shows per-profile stop/uninstall steps and
   any blockers (e.g. two profiles sharing one bot token). Show the plan before asking.
2. Check `hermes kanban --board <board> list` for running tasks first.
3. `hermes gateway migrate --multiplex -y`.
4. Verify from state, not the command output: `gateway_state.json` → `served_profiles` lists all
   profiles and every `<profile>:discord` entry is `connected`; `gateway.log` has
   `✓ discord connected (profile: <bot>)` per bot and the kanban dispatcher lock line;
   `launchctl list | grep hermes` shows only the host gateway (+ dashboard).

Trade-offs to state when proposing it: `hermes gateway restart` reconnects all bots at once;
`hermes -p <bot> gateway restart` now hot-unserves/re-serves ONE profile on the host ("Profile
'<bot>' restarted by the host gateway", siblings stay connected). Use it for a single bot's
Discord/config change. If it instead prints the `gateway.standalone: true …` compatibility hint,
nothing was restarted, so don't report it as applied. Watch for the adapter's own `✓ discord
reconnected` line; `stop` parks the profile (`start` unparks). Older builds exited 78 here;
if so, fall back to the full restart;
one crash takes down all bots (launchd relaunches); old chat threads lose continuity because
secondary session keys become `agent:<profile>:…`; no one-command rollback
(`gateway_migration.json` resumes a failed apply, it does not undo — reverting means
`gateway.standalone: true` per profile + reinstalling services).

After migration all bot logs go to `~/.hermes/logs/gateway.log` (profile named per line), and a
`fatal` entry for the default profile's own platform is pre-existing noise if the default
profile is not used as a bot — check its timestamp before attributing it to the migration.

`⚠ Service definition is stale` → `hermes gateway start` regenerates the plist and restarts
(approval needed; all bots reconnect). If the plist was hand-edited on purpose, the stale warning
is expected and `gateway start` / `update` / `install` undo the edit (`hermes gateway restart`
keeps it). Prefer fixing the cause by updating Hermes over keeping a hand-edited plist — see
`references/gateway-resource-usage.md`. `Bootstrap failed: 5: Input/output error` lines during
it are harmless when the next line reports the service started — confirm with
`hermes gateway status` and the per-bot connected lines.

## Updating Hermes (`hermes update`)

Gated: it restarts the gateway (all bots) and the desktop backend (the current desktop chat may
drop). Order:
1. Preflight in one batch: no running kanban tasks (`status` counts + `pgrep -fl "work kanban
   task"`), `git status --porcelain` in `~/.hermes/hermes-agent` empty, and `hermes update
   --check` / `--plan`. On the stable channel the target is a release TAG (`Selected release
   available: stable vX`), not `origin/main` — so test a wanted fix with `git merge-base
   --is-ancestor <sha> <tag>`; a fix that is only on main is NOT delivered by the update (say so,
   and check whether its diff applies on the tag: `git show <tag>:<file>` into a scratch dir +
   `git apply --check`). Read the user-facing notes with `gh release view <tag> -R
   NousResearch/hermes-agent` (the major release carries an "Upgrade notes" block; grep it for
   plugin, kanban, config, credential). For a large jump, statically check the user's own plugins
   and scripts against the tag: every `from agent/gateway/hermes_cli… import` in
   `profiles/*/plugins/<own>` exists in `git show <tag>:<path>`, every registered hook name appears
   in the tag's `hermes_cli/plugins.py`, and the `state.db`/`kanban.db` columns the ops scripts and
   hub read still appear in the tag's DDL files. Use `git show <tag>:<known path>` for these, never
   `git grep <tag>`: the install is a partial clone, so a tree-wide grep stalls on promisor
   fetches and prints "repo corruption" noise.
2. Back up plist + every profile's `config.yaml` and `SOUL.md` to `~/.hermes/backups/<ts>_update/`
   and record the before-state (wrapper/gateway CPU).
3. Run it as a tracked background job (`terminal(background=true, notify=true)`; `nohup`/`&`
   are rejected), output to the backup dir: `hermes update --yes > …/update.log 2>&1`. Tell the
   user the desktop chat may disconnect; if the turn is interrupted, read the log tail first.
   When the user runs it in Ghostty and says "실행했어", END YOUR TURN after one quick look:
   the restart drains until every chat turn finishes, and the desktop chat turn you are in counts
   (`still draining … waiting on 1 active work unit … chat turn agent:main:local:dm:<this session>`).
   With a worker still running, write the wait-then-update as a SCRIPT FILE in the backup dir
   (`run_update.sh`: wait for zero `status='running'` cards across `~/.hermes/kanban.db` + every
   board DB, read-only sqlite, 30 s loop, then `hermes update --yes > <backup>/update.log 2>&1;
   echo "exit=$?" >> …`), check it with `bash -n` and a `DRY_RUN=1` pass that only counts, and
   give the user the single line `bash <path>`. Never hand a multi-line paste block with `#`
   comment lines: interactive zsh does not treat `#` as a comment, so `# 1) …` dies with `zsh:
   parse error near ')'`. Say to run it in Ghostty, not the Hermes app terminal pane — that pane
   is a child of the gateway and dies when the update restarts it. The update restarts the
   gateway itself, so no separate restart command (answer "업데이트하고 재시작 필요없나" with
   that, plus: unchanged gateway PID afterwards = restart did not happen).
   When the user says not to wait ("그냥 강제로 재시작해도 되는데"), give `hermes update --yes
   --force > <backup>/update.log 2>&1; echo "exit=$?" | tee -a <backup>/update.log` instead and
   name the cost: running workers are cut (the dispatcher re-spawned them with new PIDs on the
   next tick — verify `worker_pid`/`last_heartbeat_at` per card afterwards) and in-flight
   Discord replies are lost.
   Polling the log in a loop holds the update hostage. Ask the user to say "끝났어", then verify.
   After the update, read the log for these: `config format updated (vNN → vMM)` (diff
   model/effort/cwd/delegation against the backed-up configs), `Syncing bundled skills … ~N
   user-modified` (user-modified skills are kept), a leftover autostash, and the "old Hermes
   backend" note about `ai.hermes.dashboard`. That note is informational: moving the dashboard
   to the gateway replaces the Web Dashboard pages with the Webapp, so do not migrate unasked.
4. Verify, as a table: `hermes --version`; gateway PID before (from the backed-up `before.txt`)
   vs `launchctl list | grep ai.hermes.gateway` now; `update.log` ends `exit=0` + fleet version check "up to
   date"; `gateway status` says the definition matches; per-bot `discord connected` lines after
   the restart; each bot's `model.default`, `agent.reasoning_effort`, `terminal.cwd`, delegation
   model unchanged; kanban task counts and cron list unchanged; your own helper scripts still run;
   the targeted problem re-measured (e.g. 60 s CPU-time delta).
   `diff` every profile's `config.yaml` against the backup and report the migration's own edits
   in plain words (a major jump removed `delegation.max_iterations` = unlimited, turned LSP off,
   and added bundled plugins such as `qqbot`/`weixin` as enabled in every profile); offer to turn
   unused ones off, don't do it unasked. Post-restart `capability_check … tools.override deny`
   lines appear for every plugin incl. bundled ones — confirm the user's plugins don't call
   `register_tool`/override before calling it a problem. For a credential fix, "0 failures right
   after the restart" is not proof — re-check after the next token refresh (Keychain mdat moves).
5. Count errors since the restart by timestamp, not by grepping `Traceback`: traceback lines carry
   no timestamp, so a naive filter pulls in weeks-old ones — `awk '$1" "$2>="<ts>"'` keeps every
   non-timestamp line too (letters sort after digits), inflating counts into the hundreds. Attribute each to the nearest
   preceding timestamped line before calling it new.
6. Update the ops issues table, memory, and any upstream issue (comment with before/after numbers,
   then close).
7. Count active skills before and after (`find ~/.hermes/skills -name SKILL.md -not -path
   '*/.archive/*' | wc -l`) — see below.

## Skills vanished ("플러그인이 빠졌다", a big "No longer available" list)

Usually the curator, not the user's last action. Prove the cause before blaming a recent step
(a keychain/credential change does not remove skills or Claude Code plugins):
1. `ls ~/.hermes/skills/.archive` + `stat -f '%Sm' -t '%m-%d %H:%M' .archive/*` grouped by time,
   and `grep 'curator: auto: .* archived' ~/.hermes/logs/gateway.log` — a batch with one
   timestamp is the 30-day-unused auto-archive. Archives are recoverable, never deleted.
2. Separately confirm Claude Code side if the user mentions plugins: `claude plugin list`. Its
   "Synced from claude.ai" block vanishes while logged out (e.g. after deleting the
   `Claude Code-credentials` keychain item) and returns after `/login` — not a loss. A synced
   plugin with the same name as a local one is ignored; silence it with
   `claude plugin disable <name>@synced`. `plugins/.trash/` holding only old versions of one
   plugin is update leftovers.
3. Restore a chosen subset, not everything (each restored skill costs index tokens every turn):
   `hermes curator restore <name>`. Before restoring, check whether a newer bundled skill
   replaced it (e.g. one office skill covering docx/xlsx/pptx) and skip the duplicates.
4. `restore` fails with `destination already exists` when a CATEGORY folder has the skill's
   name (`skills/github/` holding `github-*`); `mv .archive/<name>` to its original category
   path by hand (e.g. `software-development/<name>`) and confirm with `skills list`.
5. `hermes curator pin` refuses bundled/hub skills, yet the 30-day auto-archive still moves them
   (the CLI's "never touched" wording is wrong). For skills the user wants kept:
   `hermes curator restore <n> && hermes curator lock <n>` — locked skills are skipped by the
   automatic transitions (side effect: agents can no longer `skill_manage` them). Re-check
   `.archive/` a few days later. Pin only agent-created skills.
Shared-skill links (`~/.hermes/shared-skills`) point at default originals; if the curator archives
an original, the bots silently lose it — re-check `skills list | grep -c external` after an
archive batch.

## Editing prompts — always verify the restart landed

Back up before editing any SOUL.md or AGENTS.md: `cp <file> <file>.bak_$(date +%Y%m%d_%H%M)`,
and name the backup path in the report so the user can roll back.

SOUL.md / AGENTS.md are read when a session builds its system prompt, so an edit reaches every
NEW session without a gateway restart (multiplex, v0.23: a fresh `hermes -p <bot> chat -Q -q …`
and new Discord threads pick it up). Don't propose a restart for a prompt edit, and when the user
asks "재시작한 거 맞지?", answer with the gateway PID start time (`ps -o lstart`) showing it did
NOT restart and why none was needed. Existing chat sessions keep their already-built system
prompt (cache preservation), so old threads keep the old rules. With Discord `auto_thread` on (default), every fresh @mention in
the channel opens a new thread = a new session, so the instruction to the user is "start new work
with a fresh channel mention"; `/new` is only needed to reset inside an existing thread (pick the
right bot's `/new` in the slash menu when several bots share the channel). Kanban workers spawn a
fresh process per run and need neither.

```bash
hermes gateway restart                          # multiplexed: all bots
hermes -p <bot> gateway restart                 # one bot (multiplexed host re-serves just it)
```

The multiplex re-scan on a `config.yaml`/`.env` change only ADDS missing adapters — an
already-connected bot keeps its old Discord gates (log: `Re-scanned profile '<bot>' … (0
adapter(s) connected)`). After changing a connected bot's `discord.*` settings, run
`hermes -p <bot> gateway restart` and confirm a fresh `✓ discord connected (profile: <bot>)`.

Prefer per-bot restarts over `hermes gateway restart` whenever work may be in progress: the full
host shutdown runs `process_registry.kill_all`, which kills EVERY bot's tracked background job
(e.g. a thread's hours-long submission-status poll), while a per-profile restart leaves them
running. Preflight in one batch: non-done kanban tasks per board + `pgrep -fl "work kanban
task"`, per-bot message count in the last 10 min and the last message's role/source,
`gateway_state.json` `active_agents` (1 = your own desktop chat), and background jobs
(`profiles/*/processes.json` + `pgrep -fl` for long loops; `owner_task_id` maps a PID to its
thread). Restart idle bots first and the busy one last; after each, `kill -0 <job pid>` and the
ERROR count since the restart (timestamped lines only).
Adapter-level settings (mention gating, allow_bots) then apply to existing threads too; SOUL does
not (below).

Full restart requested from the desktop chat ("확인하고 재시작해줘"): the desktop chat runs inside the
gateway, so `hermes gateway restart` from this session is refused (SIGTERM would kill the command).
Do not route around the refusal (detached `nohup`, `launchctl kickstart`). Do this instead:
1. Preflight, one batch, and report it as a table:
   - `status in ('running','ready','review')` cards on every board (default `kanban.db` included) = 0. A `ready` card would be claimed mid-restart.
   - Human traffic: `gateway.log` `inbound message` lines from the last ~30 min excluding `platform=local` (that is this desktop chat) = 0, or per-bot `state.db` messages in the last 3 min = 0.
   - Cron jobs due in the next minutes. Classify each by `Mode:` in `cron list`. `no-agent` scripts are harmless (a cut run repeats next tick); only agent crons need a pause or a wait.
   - The change being activated is installed (hash check).
   - Answer "재시작해도 돼?" with that table and END THE TURN. This chat turn is the last active work unit, so staying in it holds the drain.
   - Don't create cards that would dispatch immediately (follow-ups) until after the restart. A full restart crashes running workers.
2. Give the user the one command for Ghostty and say the desktop chat and all bots drop briefly.
3. When they say it ran, verify from state: `gateway.log` shutdown line, `Starting Hermes
   Gateway`, one `✓ discord connected (profile: <bot>)` per bot, `kanban dispatcher` and `Cron
   scheduler will tick N profile(s)` lines; `hermes gateway status` PID; `hermes -p <bot> plugins
   list` shows the activated plugin `enabled`; for a plugin whose code changed while it stayed
   enabled, `plugins/<name>/__pycache__/*.pyc` mtime = the restart minute proves the new file was
   imported (`plugins list` shows enabled either way); ERROR count since the restart minute with each
   traceback line attributed to its preceding timestamp (0 expected); cron `last_status` ok for
   runs after the restart; dashboard/hub HTTP 200.
4. Record the restart minute and PID in `~/.hermes/evals/changes.yaml` (one row per mechanism) and
   in the handoff memo.

Applying a SOUL change to a thread that is already running: the session restores its stored
system prompt every turn, and gateway `/compress` deliberately keeps that seeded prompt — it does
NOT reload SOUL. Options to offer:
1. In the thread, "re-read `<SOUL path>` and follow rule X". Immediate, conversation-level, may
   fade in a long thread.
2. Have it write a handoff note, then `/new` or a new thread. Reliable and free.
3. `hermes -p <bot> sessions refresh-prompts --session <id>`, once per chosen session. It rebuilds
   that session's prompt from current sources on its NEXT turn and keeps the history. The cost is
   one uncached pass over the session's context. Without `--session` it flags every open session
   of the profile, so old 300k-token threads pay too. When the user wants "only project X's
   threads", pick the ids by each session's first user message (e.g. the handoff path it was
   told to read) and `chat_id`. A session that a kanban notification opened in the same Discord
   thread is a separate session id, so include it.
Recommend (2) for long-lived bloated threads and (3) for recent, active design threads.

`refresh-prompts` only SCHEDULES. Report it as "예약됨, 다음 메시지 때 반영", never "들어갔다",
and ask the user to send one message in each thread. Then verify per session:
- `state_meta` has only `prompt_refresh.epoch:<id>` keys, no profile-wide `prompt_refresh.epoch`.
- `profiles/<bot>/logs/agent.log` has `agent.prompt_refresh: Operator requested a system prompt
  refresh (epoch N)` for that session.
- `sessions.system_prompt_hash` changed and `model_config` has `prompt_refresh_epoch: N`. The
  `system_prompt` column can be NULL (only the hash is stored), so `instr(system_prompt, '<rule>')`
  reads 0 even when the rule is in.
- The first reply after the refresh carries the rule's required marker.

Adapter-level changes (`discord.*`, tokens, plugins) are different: they need a restart, and you
prove it by comparing the serving process's start time against the file mtime, not by "the command
printed OK". Same PID as before = not applied. `scripts/verify_fleet.sh` does this PID check for
every profile and handles both topologies (reads the host PID from `gateway_state.json`). It does
not prove a prompt edit reached an open session — use the checks above for that.

A restart that hangs in drain is usually not real work: check `ps -o %cpu=` first. 0.0% with
repeated `Watch pattern notification` lines in `logs/agent.log` means a chat thread keeps
injecting events — stop that thread rather than escalating to a kill.

## Switching one bot's model

Read this section BEFORE answering "바꿔줘". A model id change needs no restart (step 3), so
don't tell the user to restart or wait for idle workers just for it. A restart is only for
adapter-level changes.

1. Read the current block first: `grep -n -A3 '^model' ~/.hermes/profiles/<bot>/config.yaml`.
   Back up `config.yaml` plus every SOUL.md and project AGENTS.md you will touch into
   `~/.hermes/backups/<date>_<purpose>/`. After `config set`, `diff` the config against the backup
   with the model line swapped back; the only difference should be that line.
2. Set it through the CLI, never by hand-editing: `hermes -p <bot> config set model.default <model-id>`.
   Use a model id you can verify (current session's model, provider catalog) — an invalid id
   fails silently at request time, not at set time. Leave `reasoning_effort` alone unless asked.
3. Restart: none. Under the multiplexed gateway the profile re-scan (`Re-scanned profile '<bot>'
   after config/.env change (0 adapter(s) connected)` — 0 = no NEW adapter, the existing one
   stays up) is not what applies it; the turn path does. Every gateway turn re-reads the profile
   config from disk, and the session's cached agent is keyed on a signature that includes the
   model, so the next turn in ANY thread (new or already open) builds a fresh agent on the new
   model. Exception: a session with a persisted `/model` override keeps it. Under the multiplexed
   gateway those pins live in the host routing file `~/.hermes/sessions/sessions.json`
   (`agent:<bot>:discord:thread:<id>:…` → `model_override`); `profiles/<bot>/sessions/sessions.json`
   reads empty even while pins are live. Prove it from the first post-edit turn's `API call #N: model=<id>`
   line in `agent.log` or `sessions.model`; until a turn happens, say "다음 턴부터 반영, 실측은 그때".
   Restart only if that turn still shows the old id (`hermes -p <bot> gateway restart`, approval). Before any restart check the bot's running kanban
   work first with `hermes kanban --board <board> show <task_id>`
   (status + latest `[run N]` events) instead of assuming — tasks finish or get closed by the user
   between turns. A per-bot restart leaves kanban workers alone, but a full `hermes gateway
   restart` does not: workers are child processes of the dispatcher-owning gateway (`ps -o ppid`
   = gateway pid) and come back `crashed`. Restart the host only with zero `task_runs.status=
   'running'` across all boards. Model/effort edits reach kanban without any restart — each worker
   reads the profile config at spawn.
4. Prove the new model loaded from the log, not the restart message:
   `grep -E "Model context warmed|Connected as|discord connected" <log> | tail -3` → a timestamp
   after the restart. `<log>` is `~/.hermes/logs/gateway.log` when multiplexed, else
   `~/.hermes/profiles/<bot>/logs/gateway.log`.
5. Audit the other model-bearing keys in every profile (`delegation.model`, fallback) for stale
   ids while you are there. Verify a NEW id before setting it — the source catalog lags new
   releases, so "not in the catalog" is not a rejection. Do a one-call live probe through the
   bot's own credentials instead (the raw `.env` key may not be the auth path Hermes uses):
   `hermes -p <bot> chat -Q -m <model-id> --max-turns 1 -q "reply with one word"`, then confirm
   in `profiles/<bot>/logs/agent.log` a line `API call #1: model=<model-id> ... finish_reason=stop`
   (or `sessions.model` in state.db). The bot's own answer naming the model proves nothing — it
   echoes config. Dotted ids (`x-5.5`) are normalized to dashed (`x-5-5`); set the dashed form.
   Back up as `config.yaml.bak_<ts>_<purpose>` first.
6. Sweep the PROSE for the old model name. Grep all SOULs and the project AGENTS.md for both the
   marketing name ("Fable 5.1") and the id (`fable-5-1`). Check these places:
   - the bot's own first line ("running on …")
   - the router's fixed announce line (`🔀 최종점검 → <bot> (<model>)`)
   - other bots' SOULs that name it
   - the ops docs' current-state rows: system map table, structure diagram labels, the final-check
     doc's model row. Leave test records and history rows at the old value, with "(검증 기록은
     <old> 때 값)".
   - the Notion overview and map pages: back up, then `update_content`
   - memory and `changes.yaml` (kind `model`)
   - a new decision row
   A stale self-description makes the bot misreport its model in every report.
7. Open threads switch by themselves on their next turn (step 3), so `/new` is NOT required for
   the model. Mention the two real side effects instead: that first turn resends the whole
   history uncached (on a bloated thread, suggest a fresh thread for cost), and the thread keeps
   its stored SOUL text, so any model ids named in SOUL (per-task pin lists) stay old there.
   An old id pinned from such a thread still works while the old model is active.
   "모델 바꾸면 토큰이 중복으로 나가?" — no: the history is sent once; the prompt cache is
   per model, so the switch turn shows `cache_read` ≈ 0 and the whole prefix as `write` (billed
   as a cache write), and the next turn is back to ~100% reads. The extra cost exists only for
   threads whose cache was still alive (Discord TTL = `prompt_caching.cache_ttl`, `auto` = 1 h);
   an idle-expired thread pays the rewrite anyway. Measure it with a 4-turn resumed one-shot
   (`hermes chat -q … --oneshot -m <old> --provider anthropic -t "" -Q [--resume <id>]`, two
   turns old, two new) and read `in= cache= write=` from the session's `API call` lines; switch
   models in the resumed session with `-m`, since `--resume` alone keeps the stored model.

## A new model generation ("새 모델 나왔는데 확인해줘", whole-fleet switch)

Check first, change config only after the user picks a rollout.
1. Confirm the release from the vendor announcement + models overview page (ids, price, thinking
   modes), then from the live API: `GET /v1/models` with the eval key (variable name only, never
   print the key) → `lifecycle: active`, `max_tokens`, and `capabilities.thinking.types`. Compare
   with the previous generation: a type that flips to unsupported (`disabled`, `between_tools`)
   is the breaking change for Hermes.
2. Check the INSTALLED Hermes, not upstream: `agent/anthropic_adapter.py`
   `_MANDATORY_THINKING_CLAUDE_SUBSTRINGS` / `_BETWEEN_TOOLS_OFF_CLAUDE_SUBSTRINGS`. A new id
   missing there means thinking-off calls (title generation, length-continuation) send
   `disabled` and get a 400. Find the upstream support commit with `git fetch` + `git log
   HEAD..origin/main --oneline | grep -i <version>` and say whether it is installed.
3. Probe the failure for free: POST `/v1/messages` with `thinking: {type: disabled}` (and
   `between_tools`) on the new id → 400 costs nothing. Feed the exact message to
   `agent.error_classifier.classify_api_error` (Hermes venv, `env -u PYTHONPATH`). If it comes back
   `reasoning_mandatory`, turns recover with one retry and the update is optional; if not, the
   update (or the user's other choice) is a blocker.
4. Pricing: `agent.usage_pricing.get_pricing_entry(<id>, provider='anthropic')` — a
   `provider_models_api` source is fine even without a snapshot entry.
5. Live smoke test through Hermes: `hermes chat -q "..." --oneshot -m <id> --provider anthropic
   -t "" -Q` per id, then `sessions.model` in `state.db` for the printed session id.
6. Present the rollout choice with the facts that bear on it: timed comparisons whose window the
   switch would confound (name the report date), calibrated eval judges that must stay on the old
   ids (switching = re-calibration), vendor caveats (cost per task, benchmark dips). Then execute
   the user's choice with "Switching one bot's model" steps 1, 5, 6 for every profile at once.
   Also scan pending cards pinned to the old id: the kanban column is `model_override` (there is
   no `model` column) across `~/.hermes/kanban.db` and every board DB, `status not in
   ('done','archived')`.
7. Answer "디스코드 세션 다시 시작해야 돼?" from step 3 of the previous section: no restart, no
   `/new`; `/model` overrides 0; first real turn proves it.
8. Watch for per-thread refusals after the switch. A new generation can ship stricter safety
   classifiers (e.g. cryptanalysis): one thread then fails every turn with "safety filter
   refused" — even "안녕?" — because the classifier reads the whole stored history, while other
   threads are fine. Diagnose per session: `agent.log` lines `Model declined to respond` /
   `stop_reason refusal` with the session id and model, then count topic keywords in that
   session's `messages` with word-boundary regex in Python (SQL `LIKE '%RSA%'` matches inside
   other words and inflates counts several-fold). Fix only that thread: the user types
   `/model <previous-id> --session` in it. The pin is stored per thread and survives restarts;
   plain `/model` without `--global` is also session-scoped unless
   model.persist_switch_by_default` is true, but `--session` removes the doubt. A profile-wide
   `fallback_providers` entry (Hermes retries an HTTP-200 refusal once on it) is the official-style
   route for OCCASIONAL refusals, but each fallback turn rewrites the whole history into the
   fallback model's cache (cache is per model: ~20× a normal cached turn), so never use it for a
   thread that refuses every turn — pin that thread. Offer the fallback only with that cost stated;
   the user prefers leaving config alone and pinning by hand. Never help reword or disguise content
   to slip past a classifier; the legitimate routes are another model or another thread.
   Vendor facts: the `cryptanalysis` category hits quantum algorithms, number theory, complexity
   theory and crypto math on BOTH Opus 5.6 and Sonnet 5.6 (Sonnet/Opus 5.5 refuse less), and the
   Cyber Verification Program does not lift it — so pin topic cards per assignee (`claude-opus-5-5`
   for the reviewer, `claude-sonnet-5-5` for the coder). A refusal in an unrelated thread usually
   means the user pasted that topic's files there: read the session's last user message before
   blaming the thread. New threads and kanban cards on the same topic get
   refused too, so pin them from the start (card `model_override`, thread `/model … --session`).
   `/new` and `/resume` are conversation boundaries that CLEAR the thread's pin — tell the user to
   re-pin right after `/new`. Prove the fix from that session's next `API call #N: model=` lines.
   "이제 5.x 가능한데 바꿔도 돼?" / "인증받았어": test it, do not infer it. Zero refusals in the log since
   the pins went in proves nothing (the topic ran on the old model), and design cards that closed in
   seconds made no model call. Replay the inputs that were refused: take the user message before each
   `Model declined` line from `state.db` and send it with `hermes -p <bot> chat --oneshot -Q
   --max-turns 1 -m <new-id> --provider anthropic -t "" -q …`, at least twice per model, because the
   same input can pass once and be refused the next time. Use the bot's profile so its login is
   the one tested, then read `Model declined` in its `agent.log`. A message refused inside a thread
   but passing alone was refused for the thread's history, so the thread stays pinned. A
   `cyber_verification: {type: active}` field in `stop_details` shows the account is verified and
   still refused: tell the user the verification worked but covers a different filter. In the Claude
   app a blocked prompt is answered by the older model, so the user must check which model replied.
   Mention the one-shot sessions the probe leaves in the bot's history.
9. "SOUL/AGENTS 수정할 거 있나" for a new generation: read the vendor's per-model prompting guide
   and grep every SOUL + project AGENTS.md for (a) model ids/names in routing lists, (b) requests to
   write reasoning/thinking/scratchpad into the output (`reasoning_extraction` refusals), (c)
   terse-style rules ("drop grammar") the guide says to remove. Don't paste the guide's
   "fewer check-ins" text into this fleet — approval gates are deliberate. Usually only (a) needs
   an edit (e.g. a topic exception in the per-task model list); propose it, apply only on OK, and
   note that prompt edits reach new sessions only (a mid-conversation system-prompt change can
   fail the provider's prefix check).

## Stale OAuth token in auxiliary calls ("Compression aborted: 401 … has been revoked")

Signature: in one bot's `agent.log`, `Auxiliary compression: auth error`, `prompt cache warm
failed: … 401`, and `credential pool: failed credential identity matched no anthropic entry;
rotated to claude_code`. The failing token matches NO current pool entry: the borrowed Claude
Code login was refreshed (Keychain `Claude Code-credentials` mdat moves) and the old access token
was revoked. The main turn recovers by itself (`Credential 401 … rotated to pool entry` followed by
a normal `API call #1`), so the user sees answers; compression and the cache warmer keep failing,
and the affected thread's context grows each turn because compaction never lands.
- The stale token sits in the auxiliary client cache (`agent/auxiliary_client.py` module-level
  `_client_cache`), shared by every bot and session in the gateway process. Per-session actions
  (`/new`, `/compress`, a `--session` pin) cannot clear it; only restarting the gateway does.
  Answer "해당 세션만 재시작?" with that, and offer `/new` only as a stopgap for one bloated thread
  (with the re-pin warning from step 8 above).
- Restart from the user's terminal after zero running cards (same wait-loop as the update recipe).
  Before restarting, check whether the target Hermes release contains a credential-refresh fix
  (release notes: "token refresh", "Claude Code"); if so, combine it with `hermes update`.
- Verify after the restart: no new `revoked` lines since the restart minute, then run `/compress`
  in the bloated thread and confirm a compaction line instead of `Compression aborted`. Tell the
  user it can recur at the next token refresh if the build lacks the fix.

## Discord "I couldn't connect to the AI model service … /login" = borrowed Claude Code login expired

The bot profiles' anthropic pool #1 is `claude_code`, the Claude Code login borrowed from the
Keychain item `Claude Code-credentials` / `~/.claude/.credentials.json`. The default profile
(desktop chat) uses its own `.env` `ANTHROPIC_API_KEY`, so the desktop keeps working while every
bot fails. The bots' #2 `env:ANTHROPIC_API_KEY` row in `auth list` does NOT act as a fallback: the
pool logs `no available entries`.
- Signature: `profiles/*/logs/errors.log` contains `OAuth access token has expired`, then
  `Refresh token expired (invalid_grant) … terminally invalid`. Running kanban workers exit 78
  (`terminal provider error`) → crashed → gave_up → blocked.
- Fix: only the user can do it (browser OAuth). In Ghostty: `claude` → `/login` → Authorize.
  Don't take "로그인했어" on faith. Check `claude auth status` for `loggedIn: true`. A login that
  stopped halfway leaves the Keychain item with empty token fields (length 0, `expiresAt` 0).
- Verify: `hermes -p <bot> chat -Q --max-turns 1 -q "reply with one word: OK"` for each bot,
  then check `state.db` `sessions.model` and the reply. No `auth reset` and no gateway restart
  were needed.
- Recover: `hermes kanban --board <b> unblock <id>` for each card whose last `task_runs.error` is
  exit 78. Tell the user that failed Discord messages are not replayed; they must send them again.
- Seen after about 4 weeks of login age. Expect it again.

Restart output warnings about a *stale service definition* or *profiles running their own
gateway* are informational; report them and propose the fix (see Gateway topology), do not act
unasked — multiplexing changes the fleet topology.
