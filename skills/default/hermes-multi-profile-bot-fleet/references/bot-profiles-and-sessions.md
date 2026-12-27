# Bot profiles and Discord sessions

Moved verbatim from SKILL.md. Read when adding a bot (new profile), resuming an old Discord session, or when one session fails every request.

## Adding a bot to the fleet (new profile)

1. Ask once, in one `clarify`: Discord bot + kanban, or kanban-only (no token needed); profile name.
2. Clone the closest role without channels: `hermes profile create <bot> --clone-from <similar-bot>
   --description "..."`. Without `--clone-channels` the source's bot token is NOT copied (`.env`
   holds only comments) — check `grep -oE "^[A-Z_]+=" .env`. The multiplexed gateway picks the
   profile up live ("add its bot token and it connects"); no restart.
3. The clone carries the source's SOUL.md, MEMORY.md AND USER.md. All three must be rewritten before
   first use: a one-shot "summarize your role" on the fresh clone answers as the SOURCE bot. Rewrite
   SOUL for the new role (keep the mention-token and skill-marker blocks); in both memory files keep
   only role-neutral entries (split on `\n§\n`, drop or rewrite entries naming the source role —
   USER.md typically says "user wants <source-bot> to do X", which mis-scopes the new bot).
4. `hermes -p <bot> config set model.default <id>` (live-probe the id, see Switching one bot's
   model), `agent.reasoning_effort <v> --force`, then the Discord block copied from a sibling:
   `discord.require_mention true`, `discord.allowed_channels <channel>`, `DISCORD_ALLOWED_USERS`,
   `DISCORD_COMMAND_SYNC_POLICY off` (the last two land in `.env` via `config set`).
5. Token: the user creates the app (Bot → Reset Token, enable Message Content Intent, invite with
   `bot` scope) and writes it themselves — `hermes -p <bot> gateway setup` or a line in the profile
   `.env`. Never accept it in chat (see Secrets never travel through chat); a pasted token must be
   reset in the developer portal before use. Give the user a hidden-input one-liner for their own
   terminal: `read -rs "?토큰: " T && echo "DISCORD_BOT_TOKEN=$T" >> ~/.hermes/profiles/<bot>/.env
   && unset T`. The gateway re-scans a profile on `.env` change; confirm with
   `✓ discord connected (profile: <bot>)` in `gateway.log`, then run the token audit in
   `references/discord-bot-plumbing.md` (no overlap with siblings, differs from any pasted token,
   `/users/@me` names the new app).
6. Verify with a one-shot role test (`hermes -p <bot> chat -Q -t file --max-turns 2 -q "역할과
   금지사항 요약"`) and the `model=<id>` line in its `agent.log`, then add the bot to the shared
   AGENTS.md role table and to any SOUL that routes work to it.
7. Consistency sweep across the WHOLE fleet, not just the SOULs you edited: every sibling SOUL
   (implementer, helper) needs a hand-off line for the new bot's trigger ("최종점검 → <bot>"), or a
   request that lands on them is handled the old way. Grep all SOULs, both memory files of every
   profile, and the shared + per-project AGENTS.md for the superseded wording. Then ask EVERY bot
   the same one-shot question in a fresh session ("if the user asks you for <trigger>, what exactly
   do you do?") and tabulate the answers — each must route or act per the new design.

A "final check" bot on a stronger, different model (independent re-derivation of the key numbers,
no code, no task creation, never `request-review`, ends with a decision report: per-criterion
met/unmet/unverified with numbers, defects by severity, unverified items, risks, advisory pick) is
the alternative to raising effort on the reviewer: different model = different blind spots.
Check the model is in `agent/usage_pricing.py` first — if not, cost tracking reports it as unknown;
tell the user to read the bill from the provider console. Keep decision authority with the user
in its SOUL explicitly.

## Using the bots from VS Code (ACP)

VS Code extension `formulahendry.acp-client` (v0.2.0) runs `hermes [-p <bot>] acp`; agents are
listed under `acp.agents` in `~/Library/Application Support/Code/User/settings.json` (binary
`~/.hermes/hermes-agent/.hermes/bin/hermes`). Verify without the UI by driving the JSON-RPC
yourself with `scripts/acp_probe.py <profile> '<tiny prompt>'` (`initialize` -> `session/new` ->
`session/prompt`, permission requests answered `allow_once`), then read the logs — first check
`sessions` for `source` rows to see whether the user ever used it. Measured behaviour (v0.23.0):
- Profile model, SOUL, skills and plugins load; effort comes from `resolve_reasoning_config` on the
  profile config. role-guard fires and logs to `~/.hermes/logs/role_guard.jsonl` with
  `source: acp` (count it in guard judgments).
- The skill-recommend hook skips it (`skip platform=acp`) until `acp` is added to
  `ALLOWED_PLATFORMS`; no kanban tools (use `hermes kanban --board <b> create` in the terminal);
  no channel autoload or card notifications.
- Sessions are stored with `source='local'`, not `acp`, so they mix into per-bot stats.
- Claude Code (separate extension) uses none of this: only `~/.claude/CLAUDE.md`, its own skills
  and MCP servers, `effortLevel` in `~/.claude/settings.json`. Read that file before comparing the
  two — the user's real Claude Code effort is the condition any comparison must use.

When the user asks for "Hermes designs, Claude Code implements", answer with the enforcement
chain, not "give it the design doc": the reviewer writes the design as a FILE in the repo
(`docs/handoff/current.md`: goal, non-goals, files to touch / never touch, README-vs-code
checklist, acceptance commands) → project `CLAUDE.md` `@`-imports it so every session loads it →
plan-first comparison against the design (cheap filter, not evidence) → Claude Code hooks enforce
(PreToolUse blocks protected paths, Stop runs the acceptance commands and refuses to finish) →
the reviewer reviews `git diff` + acceptance output. Without the hooks it is only a request. A
hybrid keeps kanban tracking: the coder card runs headless `claude -p` from the terminal. With no
live project to pilot on, reuse the hidden-test task set as an A/B (card only vs card + kit);
build and run details: skill `hidden-test-eval-taskset` → `references/claude-code-headless-arm.md`.

## Using the bots from Paseo (chat + diff + line comments)

Paseo (`brew install --cask paseo`, config `~/.paseo/config.json`) runs a bot as a custom ACP provider:
`agents.providers.<bot> = {extends: "acp", label, command: ["<hermes binary>", "-p", "<bot>", "acp"],
paseoTools: {enabled: false}}`, then `paseo reload`. Write the config before the first launch with
`daemon.listen 127.0.0.1:6767` and `daemon.relay.enabled false`. Set `features.dictation.enabled` and
`features.voiceMode.enabled` to false, or it downloads ~480 MB of speech models.
- Profile model, SOUL and skills load. `/review` is not available over ACP: open a second session in the
  same workspace (`--model anthropic:<opus id>`) and ask for opinions only.
- Sending a new message while an edit approval is pending counts as a DENIAL of that edit.
- A new worktree has no git-ignored files (local AGENTS.md, `.env`, venvs). List them in
  `.worktreeinclude`, or the bot works without the project rules. For a repo without a remote, branch
  from `refs/heads/main`.
- Phone access over Tailscale: the user logs in to the Mac app and runs `paseo daemon set-password` first,
  then `paseo daemon config set daemon.listen "127.0.0.1:6767,<tailscale-ip>:6767"` (live, no restart).
  Check that the LAN address is closed and that a missing or wrong password is refused. The demo's
  userspace tailscaled (own socket) is a separate node: never restart it, but its `tailscale nc` proves
  reachability from another device. `paseo access` in the docs does not exist in 0.22.4.
- Verify end to end in a scratch repo: `paseo run/wait/permit/logs`, then `git diff` in the worktree.
- To look at the UI (button positions, menus) while the user is working in Paseo, start a SECOND daemon:
  own `config.json` in a scratch home (other port, relay/voice off, `features.webUi.enabled true`),
  `paseo daemon start --home <dir>`, open it in the browser tool, then `paseo daemon stop --home <dir>`
  and delete the scratch home. Restarting or re-configuring the user's own daemon can cut their session.

Where things are in the desktop UI (Korean labels, 0.22.x):

| Action | Where |
|---|---|
| Line comment | 변경 사항 → file → hover the line → green `+` → 댓글 → 피드백 보내기 → pick the conversation |
| Commit | 커밋 button, top right of the conversation pane; it writes the message itself |
| Archive | arrow next to that button → last item 워크스페이스 보관 (`⇧⌘⌫`); NOT in the `⋯` menu by the title |
| Merge | the same button turns into 로컬에서 병합 after a commit; warn the user off it during practice |
| Review opinion | new tab in the SAME workspace → 새 에이전트 → Opus; not a model switch in the editing conversation, which keeps its history and leaves later edits on Opus |

Archiving removes the worktree folder but keeps its branch and commits. After a practice run, compare the
branch with main, offer to delete it, and give the commit hash so it can be restored.

First-run walkthrough for the user: table of `순서 | 할 일 | 이렇게 되면 성공`, starting with a
"summarize AGENTS.md, don't edit" turn (proves the local rules were copied), then one-word text edit →
approve → line comment → review → commit → archive, without merging. Check each step they report against
`git diff` / `git log` in the worktree and `paseo ls -a`.

Seeing the page while editing: Paseo has a browser tab with an element picker (요소에 주석 달기) that sends
the picked element plus a note to the agent. A new worktree has no `node_modules` and no running servers,
so first check the dev script, the ports in the env file, and which of web/API/DB are actually up. Per
Paseo's docs, a root `paseo.json` (keep it local via `.git/info/exclude`) holds `worktree.setup`
(install) and `scripts` with `type: service` for web and API; bind them to `$PASEO_PORT` and point web at
`$PASEO_SERVICE_API_URL`. Verified on a Next + FastAPI repo: `$PASEO_SERVICE_<NAME>_PORT/_URL` are set
whichever service starts first, and archiving stops running services. Pitfalls: the API's CORS origin, the web's
public API origin and the CSP origins must all use the assigned ports, not the env file's fixed ones; reuse the
source checkout's Python venv but put the worktree's packages first in `PYTHONPATH`, because editable installs
point at the source checkout. Prove it with a throwaway worktree: data and images load, an edit shows without a
reload, then archive and delete the branch. UI path: 스크립트 → run each → URL 복사 → 새 브라우저 tab →
요소에 주석 달기 → 첨부. Tell the user the disk cost per workspace and that a shared dev DB keeps
anything saved from the page. Agent-driven browser tools are a separate opt-in
(`daemon.tools.groups.browser`) and also need `paseoTools` enabled for that provider.

## Keeping sessions small (session hygiene)

Long-lived threads are the fleet's biggest silent cost and an accuracy risk: measured 11-26, three
reviewer Discord threads ran 2,800–5,200 calls at ~300k context tokens per call, and the operator's
own 3-week desktop chat (~200k/call) produced several post-compaction mistakes. Do not rely on
`session_reset` (idle/at_hour): on v0.23 routing never consumes it (upstream #136012, PR #144179).

- One topic = one session (`/new <name>`, new Discord thread). On ending, write a handoff file
  (state with evidence paths / open decisions / next steps / verified numbers with sources /
  unverified assumptions); the next session reads that file first. Operator handoff =
  `~/hermes-ops/docs/00_현황.md` (local-only); bot threads = `<project>/docs/세션인계_<date>.md`.
- Zero-token watch: `~/.hermes/scripts/session_bloat_watch.py` (cron on default, daily 09:10,
  `--dry-run`) flags open interactive sessions with avg ≥200k tokens/call (≥50 calls) or ≥1,000
  calls, once per session. Query: `sessions where ended_at is null`, last activity from
  `max(messages.timestamp)`, tokens = input + cache_read + cache_write over `api_call_count`.
- ACP sessions are stored with `source=local`, not `acp` — filter by id/title when separating them.

## Resuming an old Discord session

Sessions are never deleted by restarts or migration; they stay in `profiles/<bot>/state.db`. A fresh channel mention opens a new thread, which is a new session, so continuity only comes from going back into the ORIGINAL thread and running that bot's `/resume`. Resume is scoped to the thread's session key.

List candidates:

```bash
sqlite3 ~/.hermes/profiles/<bot>/state.db "select id, substr(coalesce(title,''),1,30), message_count, session_key, thread_id
  from sessions where source='discord' order by started_at desc limit 5"
```

(Columns are `session_key`, `chat_id`, `thread_id` and `origin_json`; there is no `origin` column.)

- A session whose key is in the new `agent:<bot>:…` namespace appears in the `/resume` numbered list.
- A session from before multiplex migration has an `agent:main:…` key. It is hidden from the list, so give the user `/resume <session_id>` to run in that same thread.
- A long resumed history is resent every turn and may still carry old rules. Suggest `/compress` after resuming. When the rules changed, suggest a new thread plus "summarize the previous session and continue" instead.

## A long-lived session can start failing every request

`finish_reason=content_filter` with `refusal=(no text)` is the provider refusing server-side,
not a local misconfiguration. Grep `logs/errors.log` for `content_filter` and check the session
id: when every occurrence shares ONE id, the trigger is something already sitting in that
conversation's history, so it is resent on every turn and "try again" fails identically forever.

**Read that session's own user messages before guessing at the trigger** — the usual cause is a
credential the user pasted into the chat, which then matches a secret-detection filter on every
subsequent call:

```bash
sqlite3 ~/.hermes/profiles/<bot>/state.db \
  "SELECT role, substr(replace(content,char(10),' '),1,180) FROM messages
   WHERE session_id='<id>' AND role='user' ORDER BY rowid DESC LIMIT 6;"
```

Fix by starting a fresh session (`/new` or a new thread) rather than rewording. A weeks-old
thread is also carrying its whole history into every call, so the reset cuts token cost at the
same time. Switching to another model in the fleet is the fallback when the history must be kept.
When the cause was a pasted secret, a fresh session is not enough — see below.
