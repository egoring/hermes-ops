# Discord bot plumbing

## Contents

- Mentions must be the angle-bracket form
- allowed_mentions needs `parse` alongside `users`
- `.env` may hold the same key several times — last wins
- Confirm profile↔account mapping
- Tagging a second bot inside another bot's thread
- Domain channels and channel-bound skills ("스킬을 나누고 싶다")
- "The bot isn't answering" — triage order
- Rich cards in Discord ("A2UI처럼", "카드 UI")
- "Bot is typing" is not proof of token spend
- Did a kanban notification reach the user?

## Mentions must be the angle-bracket form

Only `<@USER_ID>` renders as a real mention and fires a notification. `@username`, a bare id, or
a display name is plain text — the user sees words, gets nothing on their phone. Put the literal
token in the bot's SOUL.md and say why, or the bot writes the readable-looking form.

Find the numeric id: Discord Settings → Advanced → Developer Mode, then right-click the user →
Copy User ID. A user id is not a secret and may be written into prompts and scripts.

An id the user hands over may be a guild id rather than a user id — this has burned a whole
debugging session. Resolve it before wiring it in:

```bash
curl -s -H "Authorization: Bot $TOKEN" https://discord.com/api/v10/users/<ID>     # username => user
curl -s -H "Authorization: Bot $TOKEN" https://discord.com/api/v10/guilds/<ID>    # name => guild
```

The same confusion applies to channel vs guild ids in `discord.allowed_channels`; a wrong value
there drops every inbound message with an `Ignoring message in non-allowed channel` log line and
no user-visible error.

Without a token, sanity-check an id from its snowflake timestamp:
`datetime.fromtimestamp(((id >> 22) + 1420070400000) / 1000)`. A channel the user just created
dates to that minute; the guild id dates to server creation (much older). Record it as "likely a
channel", and prove it with the first real send.

A send-only channel (e.g. a kanban feed the bot posts to via a plugin) should stay OUT of
`allowed_channels`, so user posts there are dropped by design and the feed never turns into a
conversation. When the user reports "no reply" there, show the allowlist and zero `inbound
message` lines, and explain that this is expected — don't widen the allowlist mid-pilot.

## allowed_mentions needs `parse` alongside `users`

Posting with `{"allowed_mentions": {"users": [id]}}` is rejected with HTTP 403. Send both keys:

```python
"allowed_mentions": {"parse": [], "users": [USER_ID]}
```

`parse: []` denies @everyone/@here/roles while the explicit users list still pings the one person.
A 403 here is a payload-shape error, not a permissions problem — confirm by posting a plain
`{"content": "..."}` message first; if that returns 200 the bot's channel permissions are fine.

## `.env` may hold the same key several times — last wins

Repeated setup flows append rather than replace, so a profile `.env` can carry several
`DISCORD_BOT_TOKEN=` lines. Hermes uses the LAST definition. A helper script that reads the
first match will authenticate as a different bot than the gateway does, and messages arrive
under the wrong account name. Read the last occurrence:

```python
token = None
for line in open(env_file):
    if line.startswith("DISCORD_BOT_TOKEN="):
        token = line.split("=", 1)[1].strip()   # keep overwriting: last wins
```

Cross-wired duplicates are common: each profile's FIRST token line can be a sibling bot's token
(setup run in the wrong profile, then re-run). Clean up only after auditing:
1. Per profile, hash every `DISCORD_BOT_TOKEN` line (`sha256(...)[:8]`, never print values) and
   compare the LAST hash across profiles — overlap means two profiles log in as one account.
2. Resolve each distinct hash to its account with `GET /api/v10/users/@me` (`Authorization: Bot
   <token>`) and check it matches the profile's role.
3. Back up `.env` → `.env.bak_<ts>_dedupe` (chmod 600 — it still holds every token), keep only
   the last line, and re-hash: last-line hash before == after means the gateway keeps its
   connection (no reconnect, no restart). Confirm `gateway_state.json` still shows each
   `<profile>:discord` connected and one helper-script send succeeds.
When a new token lands, also hash-compare it against any token that was pasted in chat — equal
means the user did not reset it.

## Confirm profile↔account mapping

Do not infer the account from a grep of `.env` (duplicates) or from `Connected as` log lines:
under a multiplexed gateway those lines are old and carry no profile name, so a per-profile grep
returns the same account for every bot. Authoritative: the `/users/@me` lookup on the last-line
token above, plus `✓ discord connected (profile: <bot>)` in `~/.hermes/logs/gateway.log` and
`gateway_state.json` for liveness.

## Tagging a second bot inside another bot's thread

When the user asks "if I tag bot B in bot A's thread, will it answer?" — yes (the thread's
parent channel is allowed), and B starts its OWN session for that thread. Check two per-profile
gates in the adapter defaults before saying it just works:
- `discord.allow_bots` defaults to `none`: B's history backfill (last ≤50 messages) DROPS every
  other bot's message, so B sees only the user's lines — none of A's analysis or numbers. Set
  `allow_bots: mentions` on B to include them as context (it still only responds to bots that
  mention it).
- `discord.thread_require_mention` defaults to `false`: once B has participated in a thread it
  answers every later untagged message there too, so A and B both reply. Set it `true` on a bot
  meant to be called on demand (e.g. a final-check bot) and leave the conversational bot as is.
Both are adapter settings: apply with `hermes -p <bot> gateway restart` (a config re-scan does not
rebuild a connected adapter); they then hold in existing threads as well.

## Domain channels and channel-bound skills ("스킬을 나누고 싶다")

When the user wants coding/competition/design split, keep the bots split by ROLE and split the
domain by workspace/channel instead: domain bots lose the opus-design → sonnet-build → opus-review
cross-check (or need domains × roles bots) and pin one model to all of a domain's work. Measure
first — if the trigger eval shows ~0% false loads, mixing is not hurting answers and the gain is
organization only; say so.

What Hermes can scope (check the code of the installed version before promising more):

| Mechanism | Config | Effect | Limit |
|---|---|---|---|
| Project skills | `<git root>/.hermes/skills/` + `skills.trusted_project_dirs` | listed only when the session cwd's git root is trusted; override same-named profile skills | bots with `terminal.cwd` = that root see them in every Discord turn; nested repos are their own root |
| Channel auto-load | `discord.channel_skill_bindings: [{id: '<channel>', skills: [a, b]}]` | skill bodies prepended to the FIRST message of every new session in that channel (threads inherit via parent id) | pushes, never hides; costs the full SKILL.md tokens on every new session there |
| Platform hide | `skills.platform_disabled.<platform>` | hide per platform | no per-channel visibility |
| Per channel | `channel_overrides` (model, provider, system_prompt), `channel_prompts` | | no cwd, no skill list |

There is no per-channel skill visibility. Channel auto-load alone is the usual answer: bind 1–2
small, broadly useful skills (a few k chars, e.g. code-review + testing-strategy for a coding
channel), leave big project skills to on-demand loading.

Setup for a new domain channel:
1. User creates the channel and gives the id (right-click → Copy Channel ID).
2. Back up every bot `config.yaml`. In EACH bot add the id to `discord.allowed_channels`
   (comma-separated string) — otherwise the bot silently ignores the channel — and add the
   `channel_skill_bindings` entry. Re-parse with `yaml.safe_load` to confirm.
3. Confirm every bound skill resolves in every bot (`HERMES_HOME=<profile>` + venv
   `tools.skills_tool.skill_view(<name>)` → `success`); a missing one only logs
   `Auto-skill '<x>' not found`.
4. Make hooks/plugins tolerate the auto-load prefix (see `shell-hooks.md` → Channel auto-load).
5. Gates are adapter settings: a config re-scan does not rebuild connected adapters, so if the bot
   ignores the new channel, `hermes -p <bot> gateway restart` per bot (approval) and look for
   `Auto-loaded skill(s) [...]` in `gateway.log` on the first test message.
   If the bot answers in the channel but neither `Auto-loaded skill(s)` nor `Auto-skill '<x>' not
   found` appears, the loader never ran: either the event lost `auto_skill` or the gateway did not
   treat the session as new (`created_at == updated_at` check in `run_turn_prepare`). Don't guess
   from code — drop a temporary probe plugin into each bot (`pre_gateway_dispatch` logging
   `event.auto_skill` + `source.chat_id/parent_chat_id`, `pre_llm_call` logging whether
   `user_message` holds the `auto-loaded` marker; enable live, no restart), have the user send one
   message, read the probe log, then disable and delete the probe.
   Known cause on v0.23.0 (still on upstream main): `session_authority._reserve_route` calls
   `get_or_create_session` at admission, then turn prep calls it again and touches `updated_at`, so
   `_is_new_session` is never true and bindings never load. Workaround plugin (no core patch,
   live-enable, no restart): `pre_gateway_dispatch` → when `event.auto_skill` is set and
   `source.auto_thread_created` is true, call `gateway._hmwa_auto_load_skills(event, skills, "",
   key)` (same payload format as native), then set `event.auto_skill = None` so a future upstream
   fix cannot double-inject. It covers fresh-mention threads only (`/new` inside a thread gets
   nothing). Source kept in `~/.hermes/plugins-src/channel-skill-autoload/`.
6. "Bot didn't see my question" with no `inbound message` line: read the channel through the
   bot's token (`GET /channels/<id>/messages`, token never printed) and check each message's
   `mentions`. Discord's autocomplete offers each bot's managed ROLE under the same name; a role
   mention (`<@&role_id>`, empty `mentions`) never passes `require_mention` (the adapter has no
   role/mention_patterns support), and picking a sibling bot sends everything to it. Give the user
   paste-ready raw user mentions `<@bot_user_id>` per bot in test tables instead of names.
7. User tests: in the new channel one should-load question per bound skill, one question needing
   an extra unbound skill (auto-load must not block other loads), and the same question in the old
   channel (no auto-load there).

Checking that channels are still separated ("개발이랑 일반 나뉘어져있는지"): config alone is half the answer.
1. Per bot, print `allowed_channels` and `channel_skill_bindings` from `config.yaml`.
2. From each `profiles/<bot>/state.db` (read-only), take `source='discord'` sessions, map each to its
   channel by matching the channel id against `chat_id` and the ids in `origin_json` (`parent_chat_id` for
   threads), and test whether the FIRST user message contains the bound skill names (auto-load prepends
   the bodies there).
3. Report loaded/total per channel. Expected: all in the bound channel, none elsewhere. Say what is NOT
   split: bot roles and models are the same in every channel.

## "The bot isn't answering" — triage order

Work from the gateway outward. Each step rules a layer in or out:
1. `gateway_state.json` → each `<profile>:discord` `state`/`error_code`. Classify by code first:
   `discord_connect_error` with `Cannot connect to host discord.com:443 [No route to host]` is the
   **host network** (usually several bots at once; confirm with `curl https://discord.com/api/v10/gateway`
   and `ping 1.1.1.1`, check `netstat -rn -f inet6` for a default route via `utun*`) — nothing to
   fix in Hermes, adapters reconnect within ~5 min of recovery. `discord_websocket_health_stale`
   (`socket_closed`, `latency_exceeded`) is **gateway lag** (see Recurring disconnects). A `fatal`
   adapter retries on its own about every 5 min. The log shows
   `Secondary discord reconnect retry in 300s (profile: <bot>)`, and success is
   `✓ discord reconnected (profile: <bot>)`. Check the token with `GET /users/@me` and the
   `session_start_limit.remaining` from `GET /gateway/bot` before blaming it; with both fine,
   waiting for the next retry is the fix.
2. `grep "inbound message: platform=discord user=<name>"` in `gateway.log`. No line after the
   user's last answered message means it never reached Hermes. The usual causes are another
   thread, a channel post without a mention, or a send during a disconnect window. Ask them to
   resend in the same thread and watch for the line.
3. Inbound present but the reply is ~200 chars with `api_calls=0`, or the user pastes "I couldn't
   connect to the AI model service … Use /login": look for `No Anthropic credentials found` /
   `refresh token ... terminally invalid` / `invalid_grant` in `profiles/*/logs/agent.log` (not
   `gateway.log`, which stays clean). The
   shared OAuth login died, usually for every profile at once, so probe each bot with a one-shot
   `chat -Q`. The desktop/default profile may keep working on its own `.env` token, so "this chat
   works" proves nothing about the bots. `hermes -p <bot> auth list` shows the source: `claude_code` means the bots borrow
   Claude Code's login — confirm with `claude -p "ok"` (`OAuth session expired`), then the user
   runs `claude` → `/login` once in their own terminal (browser flow; you cannot do it) and that
   fixes every profile. Otherwise `hermes -p <bot> auth add anthropic` per profile.
   When the user says "로그인했어", check `claude auth status` (`loggedIn: true`) BEFORE probing the
   bots: the browser step is easy to leave unfinished, and a half-done flow leaves the keychain item
   present with empty `accessToken`/`refreshToken` and `expiresAt` 0 (inspect key names and string
   lengths only, never values). If still `false`, say so in one line and ask them to finish `/login`
   until "Login successful". Then verify per bot
   with a one-shot and a fresh `API call #1: model=` line in its `agent.log` — no gateway restart.
   After re-login the token may live only in the macOS keychain (`~/.claude/.credentials.json`
   absent); that is fine if the one-shots succeed. Offer the long-lived `claude setup-token` in
   the bots' `.env` as the alternative when expiries recur (bots and Claude Code share one
   refresh token). Kanban tasks that crashed during the outage need re-running: list them per board
   from `task_events` (`kind in ('crashed','gave_up')` since the first auth error, read-only) and
   report the count up front. Their last `task_runs.error` reads `terminal provider error (exit
   78)`, which is how to tell them from real blocks. They sit in `blocked` with a cause unrelated
   to the card, so unblock them (`--board <b>`) only after the bot one-shots pass, then confirm
   `running` a dispatcher tick later. Discord messages that got the error are not retried; tell
   the user to resend them in the same thread.
4. Replies are posted but the user saw nothing: quiet hours suppress @mentions, so there is no
   phone notification. Tell them to open the thread.

Recurring disconnects: count `Can't keep up … behind` and `[Discord] Disconnected` per day and per
profile before proposing a cause. Then put the warning timestamps next to the cron runs and kanban
events in the preceding minute. Report the correlation as a correlation. Prefer trimming
finished-target cron jobs over a full gateway restart, which reconnects every bot and needs
approval. Remedies in order of cost: (1) disable finished-target cron jobs and lengthen poll
intervals; (2) move monitor scripts out of the gateway to launchd + a notify script; (3)
`gateway.standalone: true` for the heaviest bot — it shields the SIBLINGS from that bot's load but
not the bot itself, adds a process (~600 MB), and kanban notify delivery across processes must be
verified first. Splitting one bot into two profiles does nothing under multiplex (same process,
one more connection).

## Rich cards in Discord ("A2UI처럼", "카드 UI")

Discord renders only its own component set, so A2UI/generative UI cannot be drawn as such; it can
only be converted to Discord Components V2. Before saying anything "needs a core patch", grep the
plugin API (`hermes_cli/plugins.py` `register_*`, `inject_message`) — most of it is reachable from
a plugin.

Options to compare (show the user a side-by-side mock, see SKILL.md → Reporting):

| Option | Cost | Looks | Note |
|---|---|---|---|
| (가) markdown rules in SOUL/skill | 0 code | plain message | Korean misaligns in code-block tables; model may ignore the rule |
| **(나) fixed templates** (review result, card done, board status, decision request, table PNG) | 1 plugin | V2 card | recommended: model fills data only (~120 tokens vs ~800), per-field caps prove 4,000 chars / 40 nodes at design time |
| (다) A2UI subset → V2 converter | 2+ cards | same as (나) | only worth it to share one JSON with the desktop renderer (`hermes-rich-ui` community plugin, desktop only) |

Plugin mechanics that hold (v0.23, discord.py 2.7.1):
- `ctx.register_platform_handler("discord", factory)` → `factory(native, adapter)` gets that
  profile's `commands.Bot`; under multiplex it is called per profile, so the closure is the right
  bot. Re-set it on every call (reconnects replace the Bot).
- The tool learns where to send from the turn's contextvars (`get_session_env("HERMES_SESSION_CHAT_ID"
  / "_THREAD_ID" / "_PROFILE" / "_KEY")`, thread first) — never take chat/thread ids or file paths
  as tool arguments. Reject when the session-key profile ≠ the plugin's install profile.
- Send with `asyncio.run_coroutine_threadsafe(coro, bot.loop).result(20)`; refuse when already on
  the gateway loop; on timeout return `pending` and never retry (a late success + retry = duplicate).
- Direct send skips the adapter's egress path, so the plugin must itself: run every string through
  `redact_for_egress`, set `AllowedMentions.none()`, escape markdown links/mentions, and check
  limits — discord.py does not stop >4,000 text chars or content/embeds mixed into a V2 message
  (Discord rejects the mix). Reject over-limit cards; never truncate.
- Tables/charts → PNG (PIL + a Korean system font). At max caps a 25×8 table exceeds 6,000 px wide;
  decide any width cap from a phone check in the pilot rather than up front (an 8-col × 10-char
  table read fine on a phone, so no cap was needed).
- Cap cards **per user message** (turn id = the Discord message id from the session context), never
  with a rolling time window: a model told "3 per 120 s" waits it out with `sleep 100` and stalls the
  conversation. Make the reject hint say "don't wait, answer in plain text". Turns with an empty
  message id (native slash commands, autonomous turns) share one per-session bucket with a long
  window — treating empty as "no limit" lets a goal loop spam cards. Keep a separate same-summary
  duplicate guard (time-based is fine there).
- Button clicks back into the session need `inject_message` + `allow_gateway_injection` and
  clicker verification the core does not do — ship v1 read-only and take choices via `clarify`.
- Do not use `transform_llm_output` for this (first writer wins against other output plugins).
- `plugins enable` attaches live (tool visible from the next session); `disable` leaves the
  platform handler until the next gateway restart — pilot just before a planned restart and the
  restart is the clean rollback. Pilot on the profile least touched by any pending activation.
- Any forced plugin rediscovery on that profile (`plugins enable/disable/install`, reload-plugins,
  tts/image/voice provider retries) re-imports the module, so the stored Bot becomes `None` while
  the already-wired factory is skipped — the tool fails closed (`adapter_unavailable`) until the
  next restart. Rule during a pilot: no enable/disable on that profile.
- Kanban status as cards: the notifier (`gateway/kanban_watchers_notifier.py`) has no hook or
  middleware a plugin can intercept, and the local (desktop) adapter's `send()` is a no-op. So
  desktop users see only the wake text: `Result` is cut to the first line at 200 chars, and a
  `blocked` wake carries NO reason (the formatter returns `(msg, None, None)`). The working design
  is additive: the card plugin polls `kanban.db` read-only on its Bot loop, keeps a per-board event
  cursor, and posts `kanban_event` cards to a dedicated send-only channel. Full text comes from
  `task_runs.summary` and `payload.reason`. Feed-only exception: truncate at ~2,500 chars with a
  marker instead of rejecting. Reactions on origin messages are moot while every card is created
  from the desktop (no Discord message to react to).
- Updating an installed copy: syncing files + `/new` does NOT load new code (`discover_and_load`
  without force returns early). Order: rsync into `profiles/<bot>/plugins/<name>/` → gateway restart
  → `/new` in the test thread. Fold it into an already-planned restart.

Pilot procedure that worked:
1. Backup the profile `config.yaml`; check no running kanban workers; `rsync` the source (without
   tests/samples) into the profile; `hermes -p <bot> plugins enable <name>`; `hermes -p <bot> tools
   disable <toolset> --platform cli` (keeps it out of cli/kanban). Read the gateway/profile logs in a
   SEPARATE terminal call — a command that both runs plugin/gateway CLI and names the >1 MiB
   `gateway.log` is refused by the lifecycle guard. Proof: `Wired native handlers from plugin` +
   the plugin's own connect line in `profiles/<bot>/logs/agent.log`, and `tools list --platform
   discord` enabled / `--platform cli` disabled.
2. Hand the user a numbered script: one fresh thread for all template cases, sent one at a time
   after each reply (a choice card ends only after the clarify is answered), one over-cap case
   (must reject → plain text), one wide table checked on a phone, and one message in a thread
   opened before enabling (tool must be absent). Pass bar: cards only in the test thread, no
   @ notifications, no new gateway ERROR.
3. Verify from `profiles/<bot>/logs/agent.log` + `errors.log`, not from screenshots: `inbound
   message … chat=<id>` per step, `tool <name> completed (<s>)`, `returned error` lines (expected
   rejects vs surprises such as rate limits), and terminal `sleep`-length calls between cards.
4. The pilot bot's background skill review may create its own skill encoding a workaround it hit
   ("on rate_limited, sleep 100"). After fixing the plugin, fix that bot-made skill too — after the
   restart that loads the fix, since until then the workaround still matches the running code.

## "Bot is typing" is not proof of token spend

The typing indicator can linger as a client-side artifact after a turn ends. Decide from the
logs and process state: a `Turn ended` line with no later `API call #` entries, plus `ps -o %cpu=`
at 0.0, means nothing is running. Conversely, `API call #N ... in=<big>` lines ARE spend, and
their input size shows how much history is being resent each turn — a long-lived thread that
resends a huge prefix every call is the signal to start a fresh thread.

## Did a kanban notification reach the user?

Decide from the delivery chain, never from a warning's wording. The gateway warning `kanban
notifier: subscription for <task> ... has no parent_chat_id anchor ... it will not be delivered` is
logged once per subscription row per gateway process (so it clusters at restart minutes) and was
seen on rows that WERE delivered. Check, in order:
1. `gateway.log`: `kanban notifier: woke agent for <task> on discord/<thread> ... events={...}` for
   the same task ids — the wake happened.
2. The thread itself, read through a bot token (`scripts/discord_thread_read.py <thread_id>
   [YYYY-MM-DD]`, token never printed): the notifier's status line (`✔ … done`, `👀 … ready for
   review`) followed within seconds by the bot's reply with a `<@user>` mention.
   `gateway.log` does not log per-message Discord sends, so a missing "response ready" line there
   proves nothing.
3. Only if 1–2 fail, look at the subscription rows (`kanban_notify_subs.delivery_metadata`); a
   row made by the CLI carries `guild_id` and lacks `parent_chat_id` unless `--parent-chat-id` was
   passed. A thread's parent channel is in the bot's `sessions.origin_json` (`parent_chat_id`).
