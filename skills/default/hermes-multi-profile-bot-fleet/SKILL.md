---
name: hermes-multi-profile-bot-fleet
description: Use for Hermes fleet ops - bots, models, cron, ops handoffs.
---

# Hermes Multi-Profile Bot Fleet

Operating several Hermes profiles as chat bots with split roles (implementer / reviewer /
quick-tasks), coordinated through a kanban board, plus the alerting and dashboard plumbing
around them.

**The governing rule of this whole skill: a bot's self-report is not evidence.** Ask a bot
"are you following rule X?" and it answers from its prompt, not from what it did. Every claim
in this file is verified against process state, logs, or the kanban DB instead.

기록 규칙: SKILL.md는 2만 자 이하로 유지한다. 새 절차·사례는 해당 references/ 파일에 쓰고, SKILL.md에는 항상 지킬 규칙과 references 목록만 둔다(D20).

## Always-follow rules

- Gates that always need the user's OK: gateway restart/migrate and `hermes update` (all bots
  reconnect), protected AGENTS.md writes, pushes, anything leaving the machine, bot-owned skill edits.
  A protected-file write (SOUL.md/AGENTS.md) raises an approval prompt in the app; if it times out the
  write is refused — tell the user in one line and stop. Re-issue the identical edit only when the user
  asks for the prompt again ("다시 창 뛄워줘"), never via another path (terminal/python) to dodge it.
  Approval for a recommendation covers that item only: a push that comes out of it is still asked
  separately, and hermes-hub pushes always get their own "push?" line.
- Back up before editing SOUL.md / AGENTS.md / `config.yaml` / skills, and name the backup path in the report.
  `.env` copies (Discord tokens, keys) go to backups ENCRYPTED only: `age -r "$(cat ~/.config/age/hermes-backup.pub)"
  -o <dst>.age <src>` + `chmod 600`, verify `age -d -i ~/.config/age/hermes-backup.key <dst>.age | cmp - <src>`;
  never leave a plaintext `env_*`/`.env.bak*` in `~/.hermes/backups`. Bots and `hermes update` keep writing
  new plaintext copies (inside backups, and `.bak-*` siblings next to each profile's env file), so re-run a
  `find` for env-named files without `.age` across the Hermes home right before claiming "plaintext 0",
  encrypt any new hit, and only then delete originals (literal paths, after the cmp check).
- hermes-ops has a pre-commit hook (`.git/hooks/pre-commit` → `scripts/leak_scan.sh`: gitleaks staged +
  the three `*_local.txt` literal lists + card-id/long-ID/key-shape regex). A blocked commit means fix
  the diff, never `--no-verify`. Claude login expiry is watched by cron `claude_login_watch.py`
  (`claude auth status` → `loginExpiresAt`; the credentials file's `expiresAt` is the hourly access token).
- Before saying "재시작 필요", classify the change:
  - Needs NO restart: SOUL/AGENTS text and `model.default`/`reasoning_effort` in config. New
    sessions and every kanban worker pick these up at spawn. A `model.default` change also reaches
    ALREADY-OPEN Discord threads on their next turn: the gateway reads the profile config every turn
    and the cached agent's key includes the model, so the agent is rebuilt (one uncached turn).
    Only a session with a persisted `/model` override keeps its old model — under the multiplexed
    gateway the pins live in the HOST routing file `~/.hermes/sessions/sessions.json`
    (`agent:<bot>:discord:thread:<id>:…` → `model_override`); the per-profile
    `profiles/<bot>/sessions/sessions.json` shows none even while pins are live. SOUL text does NOT follow into
    open threads. A card already queued as `todo` also runs on the new model once promoted. Prove
    it from the next turn's `API call #N: model=` line in `agent.log` or `sessions.model`.
    Telling the user "재시작 필요" for a model switch is the classic slip; re-read this bullet first.
  - Needs a restart: hand-copied plugin code (`plugins-src` → profile `plugins/`), `discord.*`
    adapter settings, tokens. A catalog plugin updated with `hermes [-p <bot>] plugins update <name>`
    is hot-reloaded into the running gateway ("Gateway reloaded plugins") — no restart. Every
    profile has its OWN copy, so run it once per profile (default + each bot), tgz-back up each
    `plugins/<name>` first, then prove it from the first post-update event (e.g. a new trace).
  - A restart demanded by mistake makes the user wait for idle workers and drop every bot for
    nothing. Details: `references/gateway-ops.md` → Switching one bot's model.
- Prove every claim from state (PIDs vs file mtimes, logs, `state.db`, kanban DB), never from a
  bot's answer or a command's "OK".
- Gate every ops-repo commit on the leak scan's exit status, never its count:
  `! git diff --cached | grep '^+' | grep -qFf <patfile> && git commit …` (`grep -c … && commit`
  commits on hits because `grep -c` exits 0 when it counts any). The local lists are LITERAL
  strings (`public_subs_local.txt` = `원문<TAB>치환`), so build `<patfile>` from their first field
  and match with `-F`; joining them into one `-E` regex mis-matches on metacharacters. Recipe:
  `references/ops-repo-publishing.md` → Updating the docs after an ops change.
- Activation runbook lessons (freeze re-check, card board, guard log locations, effort proof):
  `references/fleet-design-doc.md` → Activation day.
- Public ops-repo commit messages read as human-written: short Korean subject of what changed, no
  D-numbers/parenthesised lists/`·` chains, ≤2 plain body lines. Rewriting pushed ones:
  `references/ops-repo-publishing.md`. The same applies to published doc prose: when the user asks
  to make GitHub text "사람이 쓴 것처럼", rewrite style only and gate every file on
  `scripts/doc_invariants.py` (facts identical to HEAD) — recipe in the same reference.

### Layout

| Layer | Path | Reaches the bot |
|---|---|---|
| Bot identity / role | `~/.hermes/profiles/<bot>/SOUL.md` | next NEW session, no restart (verified on v0.23 multiplex: an edit at 22:06 was in a 23:21 Discord session's stored prompt with no restart between); to prove an edit landed, take the sessions that started after the SOUL mtime and count how many have a prompt containing the new text. On v0.23 `sessions.system_prompt` is NULL, so join `sessions.system_prompt_hash` → `system_prompts.prompt` (open the DB read-only). A session that started a few minutes before the mtime can still include the edit, because its prompt is built at the first turn. Open threads keep their stored prompt until `/new`, `/compress` in that thread (compaction always rebuilds the system prompt and drops earlier loaded skill bodies — offer it first when the user wants to keep the thread), or `hermes -p <bot> sessions refresh-prompts --session <id>`. That command rebuilds the chosen session's prompt once on its next turn and breaks its prefix cache (without `--session` it hits every open session, which is costly on 300k-token threads); recommend a new thread for bloated threads, per-session refresh for recent active ones, and verify it landed (`references/gateway-ops.md` → Applying a SOUL change to a thread that is already running) |
| Project rules | `<project>/AGENTS.md` | next session, no restart. Kanban workers (cwd = board `default_workdir`) get it in the system prompt. A chat turn gets it in the system prompt **only if the profile's `terminal.cwd` is the project dir**; unset, the gateway cwd is `$HOME` and AGENTS.md arrives lazily as `[Subdirectory context discovered: …]` inside the first tool result touching the project, so the first reply is written without it |
| One-off instruction | kanban task body | immediately |

Put standing role rules in SOUL.md, project conventions in AGENTS.md, and per-task loop
instructions in the task body. A rule placed one layer too high gets restated forever; one
layer too low is forgotten next task. For a project-dedicated bot, pin the project into its
system prompt: `hermes -p <bot> config set terminal.cwd "<project>"` for each bot (back up
`config.yaml` first). Side effect to tell the user: the bot's commands now start in the project
dir, not `$HOME`. Keep the "read `<project>/AGENTS.md` before any project work" line in SOUL.md
as a fallback for bots without a pinned cwd. Keep project
facts (seed lists, opponent sets, thresholds) in AGENTS.md only — a copy in one bot's SOUL.md
drifts from AGENTS.md and bots then disagree on the standard.

### Secrets never travel through chat

A secret pasted into a chat message is persisted in `state.db` in plaintext and replayed to the
provider on every later turn of that session, so one paste both leaks the value and can wedge
the whole thread behind a content filter. Refuse the paste even when the user offers it directly
and even when they point out they did it before — that earlier paste is typically the very thing
breaking the session now, so say so rather than treating it as precedent.

Intake procedure:

1. **Treat an already-pasted secret as compromised.** Have the user revoke/expire it at the
   provider first (Discord bot token: developer portal → Bot → Reset Token); moving it to a file
   does not un-leak a value sitting in a session DB. Do not write the pasted value anywhere, even
   when the user says "just use this" — finish the non-secret setup and leave the slot empty.
2. **The user writes the new value themselves**, in their terminal, straight to the file the tool
   reads — a downloaded credential file moved into place is best, since nothing is ever typed.
   When a bot asks the user to put an API key at a path, prepare the slot for them: `mkdir -p`
   (chmod 700), `touch` + chmod 600, then `open -e <file>` so they paste one line and save; also
   give the hidden-input alternative (`read -rs "?key: " K && printf '%s' "$K" > <file> && unset K`).
   Point them to the provider console's spend limit / prepaid-credit setting in the same reply.
3. **Verify without ever printing the value.** Check shape only, then prove it by exercising an
   authenticated command:

```python
s = open(path).read().strip()
print("len:", len(s), "prefix:", s[:5] + "...")   # never the whole value
```

A successful authenticated call is the only real proof; file existence and correct length say
nothing about whether the credential works. Report the shape check and the live call, not the
secret.

When handing the work to a fresh thread, write the new location into the handoff note along with
an explicit "do not print or log this value" instruction — otherwise the next session re-derives
the same unsafe habit.

### Role split that actually holds

The reviewer/architect profile drifts into writing code whenever the user phrases a request as
"just implement it". Counter it in that profile's SOUL.md with an explicit override clause: a
plain "implement this" is NOT permission; only an unambiguous phrase ("don't delegate, write it
yourself") overrides the split, and anything ambiguous gets a one-line clarifying question.

The bot pipeline ends at "criteria met/unmet, with numbers". Shipping, replacing the deployed
build, and closing a verification belong to the user (who may consult a separate model outside
the fleet). Write that authority boundary into AGENTS.md and the reviewer/implementer SOUL.md,
or a user decision to ship below a threshold later reads as a rule violation the bots try to
reopen. See `references/kanban-review-loop.md` → Decision authority.

When the user says the cheap model "couldn't do it", escalation to the expensive model is the
designed path — do not flag it as a role violation. Check what the cheap model was actually
asked to do before calling the routing wrong.

When the user says the designer bot "designs badly" or "corrects itself whenever asked", don't
assume context bloat or low effort; a fresh thread does not fix it. Its typical failure is stating
counts, versions, baselines and decision premises from memory, then checking only when challenged.
Fix it with a "verify while designing" SOUL section:
- check each fact with a tool before writing the step that depends on it;
- end every design or analysis reply with a fixed-header list (`**전제와 근거**`: premise —
  command/file:line/URL/card, or `[추정]` + why unchecked + how to check);
- never recommend on an `[추정]` premise;
- open the reply with `정정:` when correcting an earlier claim;
- "빨리"/"간단히" doesn't waive it; only an explicit phrase such as "근거 없이" or "검증 생략" does.
Use a list, not a table, because Discord doesn't render tables. Measure before and after with
`agent-change-impact-evaluation` → behavior metrics from chat transcripts.

### Operator vs bot work split

This session's operator (you, outside the fleet) owns Hermes ops: profiles, SOUL, shared
AGENTS.md, gateway, board settings, the fleet design doc. Project/domain work (committing bot
outputs, work-log entries, blocked task triage, path cleanup inside the project) goes to the
bots. When a review turns up project-side leftovers, don't do them yourself: write
`<project>/docs/봇_인계_<date>.md` with a numbered table (task / owner bot / notes), a
"changed environment" preamble (new paths, git rules, no push) and a "do not touch" list (Hermes
config, SOUL, shared AGENTS, ops doc), then give the user a one-line paste-ready Discord prompt
for a fresh thread. Before listing uncommitted files as bot leftovers, check whether a running
kanban task produced them (`kanban list` + task workspace) — they may vanish when it finishes.

### Reading Hermes DBs from the shell

The default board's DB is `~/.hermes/kanban.db`, NOT `kanban/boards/default/kanban.db` — every
script that globs `kanban/boards/*/kanban.db` silently skips the default board; add it explicitly
when a metric must be fleet-wide, or rely on the omission deliberately (and say so) when it must not.

Never point the `sqlite3` CLI at a path you have not checked exists — it creates a 0-byte DB file
on open, and every reader that globs `kanban/boards/*/kanban.db` (dashboard host reader, watch/wake
scripts) then crashes on `no such table: tasks`. Loop boards with `[ -f "$db" ] || continue` and
open as `sqlite3 "file:$db?mode=ro"`; in Python use `sqlite3.connect(f"file:{db}?mode=ro",
uri=True)` after `db.exists() and db.stat().st_size > 0` (`exists()` alone passes the 0-byte
file, and the reader then dies on `no such table`), and skip DBs without a `tasks` table. When a
no-agent cron starts failing every run, read its latest output file for `no such table` first.
When one board scanner breaks on a 0-byte DB, fix EVERY scanner in the same pass:
`grep -l 'task_events\|kanban.db' ~/.hermes/scripts/*.py ~/.hermes/profiles/*/scripts/*.py`.
They all copy the same board loop, so patching only the one that alerted leaves the others
to fail silently for days (a weekly job breaks only on its next run). Then `--dry-run` each one. If a dashboard or script
breaks right after an inspection pass, look for fresh 0-byte `kanban.db` files first
(`find ~/.hermes/kanban -name kanban.db -size 0`).

### Reporting to this user

When the user says "하나씩 체크하면서 진행" or "추천해주는대로 해줘", track the items with the todo
list, execute in the recommended order without re-asking per item, and still stop for the
standing gates (gateway restart, protected AGENTS.md edits, pushes/force-pushes, anything leaving
the machine). Re-rank the remaining items when data from an earlier item disproves its premise,
and say so. Mark each todo completed the moment it is verified — a stale checklist shown in the
UI makes the user ask "isn't this already done?". Answer "추천하는 방법은?" with one pick per open
decision plus the reason and the exact next action, not a re-listing of the options.
When the user weighs presentation/format options ("둘다 예시로 비교"), build one HTML mock with the
same real content rendered each way side by side (`::preview`, imitate the target surface, label
it "모의 렌더링"), plus the per-option output size/token numbers and the payload each option makes
the model write — they decide faster from that than from a prose table.
"추천대로 진행" when your last answer gave options without a pick: choose one, state it in one line
with the reason, then execute. Report a deferred effect as deferred: "예약됨 — <trigger> 때 반영" plus
the check you'll run afterwards (prompt refresh on the next turn, cron on its next run). "해 뒀어요"
reads as done, and the user then has to ask twice whether it really applied. A delivery system's "delivered" status is not evidence the user saw
the message — say where it landed and ask them to confirm (see `references/scheduled-alerts.md` →
Delivering an alert to the user's desktop).
Don't chain a user deliverable (push, cleanup batch) to a bot's long observation window (24 h disk
growth, multi-day warn): when the user finds the wait "너무 긴데?", offer "deliver now, let the
measurement keep running and add a line only if it fails" as the recommended option — the functional
checks are usually already approved and only the trend is pending.
Check a recommendation's feasibility in config/SOUL/source BEFORE presenting it; if a recommended
option turns out blocked after the user accepted it, say so in one line and switch to the next
working route.

Korean, direct, peer tone. Lead with the finding, then the evidence table. When the user asks
"measure again", re-measure fresh (new deltas, same method) and compare against the previous
numbers in the table — including correcting an earlier estimate that the new data disproves. State measured
numbers (PIDs, byte counts, HTTP codes) rather than "it should work now". Never report a
check as passed from `$?` after a pipe (`cmd | tail -5; echo rc=$?`) — that is the last
command's status, so a crashed `tsc`/test run reads as rc=0; run the check unpiped, or use
`set -o pipefail` / `${PIPESTATUS[0]}`, and read its own output for the pass line. Make scripted
edits to configs/sources with the patch tool or Python `replace` + `assert t.count(old)==1`, not
`sed -i ''`: a sed pattern that misses (Korean text, YAML quoting) exits 0 and the following
commit/deploy runs on an unchanged file. Append ops-doc rows that mention the gateway-restart
command with the patch tool, not `printf >>`: the in-gateway restart guard blocks any shell
command containing that text, so the whole append is refused. When you were wrong
earlier in the session, say so plainly in one line and correct it — do not quietly restate.
Scope a health claim fleet-wide before the first report (every error log, every board, the data
volume, `$` labelled as estimate); a "0" from one file or one board is the classic false positive.
Count log errors "since T" by carrying each line's timestamp forward to the untimestamped
traceback lines after it (Python loop); `awk '$1" "$2>="T"'` keeps every traceback line ever
logged because letters sort after digits, which fakes a burst of new errors.
Never report a fault from a WARNING's own wording ("will not be delivered", "lost", "failed")
before checking its effect in the same window: the matching success line for the same id
(`woke agent`, `reconnected`), the bot's reply in `state.db`, or the message in the actual Discord
thread. Warnings are often logged once per row per process while the real path works.

Keep a running list of questions you asked that the user skipped by moving to a new topic
(e.g. "pull activation forward?"), AND of deliverables you proposed in answer to a user request
("make a system-map page?") — write each into the handoff memo's to-do table the moment you
propose it. A proposal answered by silence is still the user's open request; they come back with
"그건 어떻게 된거야?". When resuming from a memo, re-read the user's own asks in it, not only the
to-do rows. When the user asks "결정할 건 없지?", answer with a date/trigger-
ordered table of every open decision incl. those skipped ones, each with the recommended default
and what happens if they say nothing; separate "not urgent" items. An unanswered ask is not a no.
For "해야될 것 순서대로" / "남은 진행상황" mid-procedure: one table `순서 | 누가(너/나) | 할 일 |
끝난 표시`, the user's rows bold with the exact command or Discord message, then a date table for
later work; say what must not happen meanwhile (no new cards inside a freeze).

The user's top priority is bot output performance and quality, not token cost. For "개선 방향" /
"더 끌어올리는 방법" questions, rank quality levers measured from the eval weekly report first and put
cost savings (skill-index trims, review cadence) after them — `references/operator-workflow.md` →
Quality improvement review. Lead with LIGHT levers (a few plain rule lines in a project AGENTS.md,
a report template) and keep enforcement (gate warn→enforce, new SOUL mandates) as optional extras:
the user rejects levers that add forcing machinery as "너무 강제성이 있어서 더 복잡해질거같아".
When the user declines a proposed rule or config change ("굳이 안바꿔도", "그냥 냅두고"), drop it
without re-arguing; state in one line the manual step it leaves them (e.g. pin cards by hand).

Text the user will paste must be ready to send: look up a real target (screen name, current string in the
source) and put it in a code block. Placeholders like `○○`/`△△` get pasted literally. Head every
how-to list with the app it happens in (Paseo / Discord / Hermes 앱 / Ghostty), because the same bot is
reachable from several, and check a button's location before naming it.

Name surfaces unambiguously: say "Hermes 앱(Hermes.app)" for the desktop chat app, "맥북" for the
machine, "게이트웨이" for the launchd process — a bare "데스크톱" makes the user ask whether you mean
the MacBook. When asking the user to quit/restart something, say what keeps running meanwhile.

When a delete/disable instruction could refer to more than one pending thing (a feature, a
recommendation in your last answer, a plan item), ask which in one line before acting —
removing the wrong one silently is worse than a one-line question.

Before running an ops script just to see its options, read its argv handling: a script without
argparse ignores `--help` and performs its full action (copy, delete, push prep).

- Wake a `scheduled` card (e.g. `WAIT=user_approval`) with `hermes kanban --board <b> unblock <id>`; `promote` only accepts todo/blocked and errors on scheduled.
- Always pass `--board <slug>` to `hermes kanban create` from ops sessions: without it the card lands on the board named in `~/.hermes/kanban/current` (it may be a competition board such as `platform-cli2`), mixing ops cards into project metrics. Ops/plugin cards belong on the default board.

## Step overview — which reference to open

| Task | Read |
|---|---|
| Gateway migrate/restart, `hermes update`, skills vanished after update/curator, making SOUL/AGENTS edits live, switching a bot's model, "새 모델(5.x) 나왔는데 확인해줘" / moving the whole fleet to a new model generation | `references/gateway-ops.md` → Switching one bot's model / A new model generation |
| SOUL vs AGENTS.md layering, switching/adding/moving projects, cross-session leakage | `references/projects-and-agents-md.md` |
| Adding a bot (new profile), resuming an old Discord session, a session failing every request | `references/bot-profiles-and-sessions.md` |
| Paseo ("에이전트랑 직접 대화하고 diff 보면서 고치기", line comments, phone via Tailscale, page preview), VS Code ACP | `references/bot-profiles-and-sessions.md` → Using the bots from Paseo / VS Code |
| Installing/sharing skills, writing a small skill for one bot, skill-usage markers and measurement, skill size limit / split, plugin usage | `references/skills-management.md` |
| Turning plugins on/off (web, app, per session), "공개 플러그인 목록", weekly plugin recommendation | `references/plugins.md` |
| Proving which rules a bot receives, one-shot behavior tests, approval-gate refusals | `references/verifying-bot-rules.md` |
| Model/effort routing, final-check bot, token spend, cron model tier, timed A/B trials | `references/model-routing-and-effort.md` |
| Resuming from a handoff memo ("00_현황.md 읽고 이어서"), moving to a new session ("새 세션으로 진행하기 위한 순서", "오래된 세션 옮겨야 돼?"), acting on blocked/delegated cards, pre-deciding open decisions ("미리 결정할 수 있는지"), keychain/permission popups caused by bot tooling, full health check, optimization check ("최적화 잘 됐는지"), "끝나면 알려줘", outside advice/articles | `references/operator-workflow.md` |
| Where alerts should go ("알림은 여기로", separate chat vs alert channel), adding/moving a cron alert | `references/scheduled-alerts.md` |
| Guard plugin warn → enforce judgment ("warn 판정") | `agent-change-impact-evaluation` skill → guard procedure; gate pitfalls and the false-positive fix round (label first, row-set replay, warn re-install) in `references/fleet-design-doc.md` |
| "웹페이지에 수정할 부분", "깃허브 최신화 돼 있어?", "수정한거 전체적으로 다시 확인" after ops changes (GitHub + Notion + hub pages + installed plugins) | `references/ops-repo-publishing.md` → Updating the docs after an ops change |
| "수치 맞는지 다시 확인", "설계서 다시 정리됐는지 총점검" after a docs push (count basis, stale status headers, decided-but-unbuilt items, fresh plaintext `.env`) | `references/operator-workflow.md` → Re-verifying published numbers and design docs |
| A guard/gate fix card blocked because a fixed expected count moved | `references/kanban-review-loop.md` → A tightened check "fails" a fixed expected count |
| Eval K-check parity test fails / K3 "증거↔실행 불일치" looks off after a gate fix | `references/fleet-design-doc.md` → Keeping post-hoc eval checks in step with the gate (decide which side is right with a control case, load gate functions, before/after flip audit, recompute current week only) |
| Discord bots reply "couldn't connect to the AI model service … /login", or every bot fails at once | `references/discord-bot-plumbing.md` → "The bot isn't answering" step 3 (shared OAuth login) |
| Discord "Compression aborted: 401 … OAuth access token has been revoked", "해당 세션만 재시작" | `references/gateway-ops.md` → Stale OAuth token in auxiliary calls |
| One thread refused on a new model ("safety filter refused", cryptanalysis classifier), "해당 스레드만 변경" | `references/gateway-ops.md` → A new model generation step 8 (per-thread pin) |
| claude-mem "죽어있다" (Mac or Claude Code cloud session), observer "Not logged in" | `references/claude-mem.md` (ask which environment first) |
| Hub (127.0.0.1:3300) pages blank / 500 / time out | `references/dashboard-service.md` → probe each hop (agent → api pod → port-forward), host load first |
| "성능·품질 끌어올리는 방법", "더 개선할 방향", "최대한 좋은 아웃풋", "프롬프트 엔지니어링·컨텍스트 관리 넣을 수 있을까" (quality first: read why cards were rejected before proposing) | `references/operator-workflow.md` → Quality improvement review; skill-index/cost items in `references/skills-management.md` → Skill performance review |
| "5.x로 바뀌면서 SOUL/AGENTS 수정할 거 있나", "5.6 답변이 자주 차단", "이제 5.6 가능한데 변경해도 될까" (replay the refused inputs) | `references/gateway-ops.md` → A new model generation steps 8–9 |
| "또 다른 이상 있는지 전체 점검", "쓸데없는 크론 삭제" | `references/operator-workflow.md` → Full health check / Cron cleanup |
| "전체적으로 로그 점검" | `references/operator-workflow.md` → Log audit; run `scripts/log_audit.py <YYYY-MM-DD>` first |
| "디스크 정리할만한거 있나", "docker model 안 쓰는거 지우자" | `disk-pressure-log-compression` skill → Phase 0 triage + Model Runner removal; Docker groups and sha-tagged image pruning in `references/gateway-resource-usage.md` |
| "이력도 확인해줘", did a public version leak project content, "전부 정리해줘" (approved history rewrite) | `references/ops-repo-publishing.md` → Checking published history / Rewriting it after approval |
| "개발이랑 일반 나뉘어져있는지" (channel split check) | `references/discord-bot-plumbing.md` → Domain channels |
| "깃허브 메인에 핵심 위주로 정리", "메인은 수정할 필요 없나" (메인 = README front page) | `references/ops-repo-publishing.md` → README around the core |
| "API 크레딧 활용할 방법", new/rotated eval key, eval cron spends $0 | `references/model-routing-and-effort.md` → Spending spare API credits (live key check, look for `D<n>-결과` before re-running, calibration gate) |
| J1/J2 judge calibration, enabling weekly `eval-judge-submit` | `eval-calib-run` skill (blind pre-labels → batch → truncation check → adjudication → status files → cron) |
| A no-agent cron script fails with `ImportError` from a compiled package | `references/model-routing-and-effort.md` → cron paragraph (`unset PYTHONPATH`) |
| "자주 쓰는 스킬", "누가 만든 스킬인지" | `references/skills-management.md` → 자주 쓰는 스킬 / 누가 만든 스킬인지 |
| "스킬 성능 개선 방향", "새 세션 말고 정리하는 방법" | `references/skills-management.md` → Skill performance review (carry ranking, nudge interval, skill diet, `/compress`) |
| "근거 있는건 전부 수정" after a status list | fix only items backed by measured evidence (logs, code, counts); leave `[추정]` items untouched and say why; dig to the code-level root cause before patching (a timeout bump is not a fix when a cache is being emptied) |
| Kanban review routing, Discord plumbing, alerts, dashboard, design doc, gateway CPU, ops repo, shell hooks | see References below |

## References

Every file below is one level deep; open only the one the task needs.

### Depth

- `references/kanban-review-loop.md` — making implementer→reviewer handoff actually route.
- `references/discord-bot-plumbing.md` — mentions, tokens, profile/account mapping, tagging a
  second bot in another bot's thread (allow_bots / thread_require_mention), domain channels
  ("split skills by coding/competition/design": keep role bots, what Hermes can scope per
  channel/project, `channel_skill_bindings` + `allowed_channels` setup and tests), rich cards
  (A2UI-like UI → fixed-template Components V2 plugin: options, plugin send path, limits,
  per-message card caps, security, pilot script + log verification, updating an installed plugin
  copy (rsync → restart → /new), rollback, kanban status feed cards from a read-only DB poll),
  send-only channels kept out of `allowed_channels`, snowflake-timestamp id sanity check, and "bot isn't
  answering" triage (adapter fatal/retry, inbound check, dead OAuth login, quiet hours, recurring
  disconnect correlation).
- `references/scheduled-alerts.md` — zero-token cron alerts, getting an alert actually seen
  (origin note is invisible → recommend a Discord channel; Mac banner only as unconfirmable
  extra; re-pointing a job to this chat, testing send-once alerts, overlapping alert sources),
  moving ops alerts to a dedicated send-only alert channel (ID check per bot token, sender
  inventory across scripts/hub env/every profile's deliver+failure_deliver, per-bot test sends),
  edge-triggered notification, the
  standard fleet automation set (kanban anomaly watch with evidence capture, daily
  `hermes backup`, weekly metrics post, effort change/apply watch, kanban auto-wake for
  `SCHEDULED_UNTIL=` parked cards) and how to test each before
  scheduling.
- `references/dashboard-service.md` — running the web dashboard, autostart, the env trap,
  watching fleet work live (Kanban tab, `kanban watch`/`tail`, tmux split), and building a
  project-centric view on Hermes data (plugin tab vs separate app; never mount WAL DBs into
  containers; design → private app repo → cluster-free Phase-0 checks; guiding the user to
  enable Docker Desktop Kubernetes; in-cluster Phase-0 probes; Phase-1 build order, rule-chain
  parity check, board→project mapping when `default_workdir` is null, non-root Secret
  permissions, launchd/background-shell traps; Phase-2 summary batch: message filters, dry-run
  first, token-estimate ratio, fact-check method, freshness (hourly runs, same-day merge,
  missing-field defaults, overlap guard, thread→project pinning); progress percentages — score/checklist via
  heartbeat `진행 k/N`/recent completion/time elapsed, and why plain completion rate is useless;
  skills page — inventory/source/per-profile drift/usage from `skill_view` calls, hash-gated
  Korean summaries, functional grouping (name rules over folder categories); skill search — client filter + host-side body search, Korean→English
  synonyms, word-boundary matching for short terms; keeping it project-agnostic; ops page from
  `gateway.error.log` + cron files; usage page spreading cumulative per-session cost by day;
  launchd urgent alerts outside the gateway, mention-masking trap; cost alerts from snapshot
  diffs; moving the summary batch from an API key to the Claude subscription via the official
  CLI in the container).
- `references/fleet-design-doc.md` — writing/revising the fleet architecture document, and
  evolving the design from kanban metrics (reject rate, crashes, unused task features),
  per-bot config audits, turning text rules into hook enforcement (what Hermes can and cannot
  gate; building guard plugins build-only in `plugins-src`, replay acceptance, gate pitfalls,
  shipping SOUL wording and gate together), skill routing (recommend → use → self-improve loop,
  comply-or-explain, risk-tiered auto-tuning), integrated verification before activating a bundle
  (throwaway `itest-*` profiles, layer list, running the human step from the operator session,
  scheduler-made live-guard DIFFs, resume scripts, pre-activation fix bundle + final check,
  activation runbook), and evaluating a change without re-running tasks
  (metrics, before/after judging of a past rule change from `task_events` payloads, trace scoring, micro-evals, separate eval API key, skill-trial blinding/answer-key
  checks, temp-HOME runtime gateways, identity-fingerprint isolation checks, ceiling problems,
  effort/model comparisons: field-data confounds vs same-card replay and its candidate-pool check).
- `references/gateway-resource-usage.md` — measuring gateway CPU/RAM right (CPU-time deltas,
  sleep bias), the macOS osascript-wrapper idle-CPU cost and how to remove it, whole-machine
  battery triage, "can this Mac run it 24/7" capacity check (swap, Docker VM size, disk), and
  safe Docker disk cleanup (A/B/C groups, DB dump before volume delete).
- `references/ops-repo-publishing.md` — keeping ops docs project-agnostic in their own repo,
  kanban hygiene (notify-subscription cleanup), pushing the repo + own skills to GitHub without
  leaking IDs, going public (withholding live-project content, squash, per-folder commit
  labels), mirroring the ops docs to the user's Notion page (charts + mermaid + examples,
  generator in `~/.hermes/ops-notion/`), the plain-language one-page system map ("쉽게 그림으로
  설명"), and filing upstream bug reports.
- `references/shell-hooks.md` — per-turn context injection with `pre_llm_call` shell hooks
  (payload fields, consent allowlist on unattended gateways, live reload, platform/attachment
  filtering, fail-open, keyword-scoring precision), the skill-recommendation hook as the worked
  example, how to verify it reached a real Discord turn, and the answer-side
  `transform_llm_output` plugin that strips fabricated `🧩` labels.
- `scripts/verify_fleet.sh` — one-shot check that prompt edits are live on every profile.
- `scripts/acp_probe.py` — drive a profile over ACP like the VS Code client (one tiny real turn),
  then verify model/plugins/hooks from logs (see `references/bot-profiles-and-sessions.md` → VS Code).
- `scripts/skill_split_check.py` — zero-loss/size/link gate for splitting an oversized skill
  (see Bot skills at the size limit).
- `scripts/check_eval_key.py` — verify a dedicated eval API key (never printed): prefix class,
  differs from the fleet key, model ids, one tiny call (see `references/fleet-design-doc.md` →
  Running eval LLM calls on a separate API key).
- `scripts/doc_invariants.py` — fact-preservation gate for prose rewrites of published docs (code
  spans, numbers, links, heading/table-row counts vs git HEAD); see `references/ops-repo-publishing.md`
  → Rewriting public docs so they read human-written.
- `scripts/log_audit.py` — read-only fleet log sweep since a date: WARNING/ERROR/Traceback per file,
  grouped by normalized message with first/last time (see `references/operator-workflow.md` → Log audit).

### Moved from SKILL.md (read when the task matches)

- `references/gateway-ops.md` — read before a gateway migration/restart, `hermes update`, after
  skills vanish (curator archive), when a SOUL/AGENTS edit must go live, or when switching a bot's model.
- `references/projects-and-agents-md.md` — read when moving rules between SOUL.md and AGENTS.md,
  switching or moving projects (parent folder + subfolders, AGENTS.md chain), or asked whether
  sessions can mix.
- `references/bot-profiles-and-sessions.md` — read when adding a bot to the fleet, resuming an old
  Discord session, or when one long-lived session fails every request (content_filter).
- `references/skills-management.md` — read when installing a third-party skill, sharing skills
  across profiles, making/measuring skill usage (markers, trigger eval, Discord tests), splitting a
  skill at the 100k limit, or answering "do the bots use plugins?".
- `references/verifying-bot-rules.md` — read when proving which SOUL/AGENTS rules a bot actually
  receives, running one-shot behavior tests, or when AGENTS.md writes / worker commands hit approval gates.
- `references/model-routing-and-effort.md` — read when choosing model/effort per bot or task, routing
  final checks, cutting token spend, putting cron jobs on a bot profile, or running a timed A/B.
- `references/operator-workflow.md` — read when acting on blocked or delegated kanban cards, running a
  full health check, subscribing to card completion, or judging pasted advice / outside articles.
