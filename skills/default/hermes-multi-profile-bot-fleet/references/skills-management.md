# Skills across the fleet: install, share, measure, split

Moved verbatim from SKILL.md. Read when installing/sharing skills, measuring or fixing skill usage by bots, splitting a skill at the size limit, or answering "do the bots use plugins?".

## Contents

- Installing a third-party skill into both runtimes
- Writing a small skill for one bot
- Sharing skills across profiles
- Making skill usage visible in answers
- Bot skills at the size limit
- "자주 쓰는 스킬" / "누가 만든 스킬인지"
- Skill performance review (cost ranking, fixes, applying to open threads with `/compress`)
- "Do the bots use plugins?"

## Installing a third-party skill into both runtimes

Hermes and Claude Code read different directories (`~/.hermes/skills/` vs `~/.claude/skills/`);
installing to one leaves the other without it. Hermes additionally enforces a **60-char cap on
the frontmatter `description`** — upstream skills written for Claude often carry a paragraph
there and are rejected outright. Trim the copy's description to a short trigger sentence and
move the original text into the body as a comment, so the activation criteria are not lost.

After installing into Hermes, confirm it registered with `skills_list` rather than trusting the
file copy — a frontmatter the loader rejects leaves the files on disk but the skill absent.

Bringing Claude Code plugin content into Hermes ("claude code 안에 있는거 넣어줘"):
1. Inventory every plugin — local (`installed_plugins.json` → `installPath`) AND account-synced
   (`~/.claude/plugins/synced/<bucket>/<plugin>`) — counting skills, commands, agents, hooks,
   MCP servers. Only `skills/*/SKILL.md` transfers; commands/agents/hooks are Claude Code formats,
   and hook-driven plugins (memory, context compressors) don't run in Hermes. Most MCP servers
   need SaaS accounts — skip unless asked.
2. Propose a subset tied to the user's work (typically engineering + data skills), dropping
   ones that duplicate an existing Hermes skill; never import everything (~200 skills = index
   tokens every turn). Ask once with the list.
3. Check name clashes across default, every bot folder, and shared-skills before copying.
4. Copy (not link — plugin updates rewrite the cache) to `~/.hermes/skills/claude-plugins/<name>`,
   rewrite `description` to ≤60 chars with a "Use when …" trigger, keep the original as an HTML
   comment, and add a one-line note where the body uses `~~category` connector placeholders
   ("use the matching Hermes skill/CLI"). Claude-only frontmatter keys (`user-invocable`,
   `allowed-tools`) are ignored by Hermes — leave them.
5. `hermes curator pin <name>` each (unmanaged local skills accept it), link the bot-relevant
   subset into `shared-skills`, then verify per bot as in Sharing skills across profiles.
Tell the user the copies don't follow plugin updates.

## Writing a small skill for one bot

Prefer this over sharing a large general skill: a 30k-char body stays in the bot's context all session.
0. Search the bot's existing skills INCLUDING `references/` in English and Korean (`grep -rliE
   "external.agent|외부 ?에이전트" profiles/<bot>/skills`). A bot may already keep a detailed procedure as a
   reference of a larger skill; then link to it or merge instead of writing a second one.
1. Mine that bot's real work for the class (request count, files produced, its own `정정:` lines) and
   build the rules around the failure that repeats, not around textbook technique.
2. Draft under 3,000 chars in `~/.hermes/drafts/<name>/SKILL.md`, attach it with `MEDIA:`, and install
   only after the user's OK (bot-owned skills are gated).
3. Copy to `profiles/<bot>/skills/<category>/<name>/`, confirm with `hermes -p <bot> skills list`.
4. Test loading with one-shots (`-t skills --max-turns 6`): two real phrasings must load it, one
   off-topic question must not; read `skill_view` calls from `state.db`. The recommend hook ignores
   generic words such as "프롬프트", so its silence is not a failure. Propose a SOUL table row only if
   the one-shots miss.
5. Log it in `evals/changes.yaml` (kind `skill`). Say that already-open threads were not tested.

## Sharing skills across profiles

A skill installed in the default profile is invisible to bot profiles. Don't copy it per
profile (copies drift, and the curator edits each separately) and don't point bots at the whole
`~/.hermes/skills` (unrelated skills such as jailbreak/creative/device ones enter every bot's
prompt, ~1k extra tokens of skill index per turn). Share a curated subset:

1. List default-only skills (from the dashboard reader or a per-profile `SKILL.md` name diff) and
   propose a subset by function (dev/github, data/ML, docs, kanban ops) for the user to confirm.
2. `mkdir ~/.hermes/shared-skills` and symlink each chosen skill dir, keeping its category path:
   `ln -s ~/.hermes/skills/<cat>/<name> ~/.hermes/shared-skills/<cat>/<name>`. Add a README
   (purpose, add/remove commands, precedence).
3. Back up each bot `config.yaml`, confirm it has no `skills:` key, then append
   `skills:\n  external_dirs:\n    - ~/.hermes/shared-skills`. The loader follows symlinked dirs.
4. Verify per bot: `COLUMNS=250 hermes -p <bot> skills list | grep -c external` (without
   `COLUMNS` the table truncates long names and a name diff reports false misses). Skills with
   `environments: [kanban]` in frontmatter only appear inside kanban runs — check them with
   `HERMES_KANBAN_TASK=t_test` set before calling them missing. Then one-shot a bot to
   `skill_view` a shared skill and confirm the tool result `success: true`.

Tell the user: the bot's own skill of the same name wins; links mean a bot's auto-edit of a
shared skill rewrites the default original; open threads keep their old skill list (new
threads see it); any dashboard "installed" column built from profile folders needs a shared
marker (see `references/dashboard-service.md` → Skills page).

## Making skill usage visible in answers

When the user wants to know which skills actually fire, add the requirement to the instruction
layer (`SOUL.md` per profile, `~/.claude/CLAUDE.md` for Claude Code) rather than wiring tool
hooks — every runtime honors it and there is no plumbing to maintain. Require a one-line marker
at the top of the answer naming the loaded skills, and state explicitly that **nothing is printed
when no skill was used**; without that clause every reply grows a "none" line and the signal is
lost in noise.

Recommending skills per question ("질문마다 스킬 추천") is the opposite direction and does need
plumbing: a `pre_llm_call` shell hook picks candidates and its injected text tells the model to
load a fitting one before answering (`💡 추천 스킬:` only for related-but-unneeded ones). Recipe,
consent registration for headless gateways, human-turn scoping (kanban notices, first turn vs
mid-thread), precision rules and the eval/replay script in `references/shell-hooks.md`.

Judge such a hook on real Discord traffic, not hand-picked questions — replaying a week of logged
turns is what exposed its noise. The injected context is ephemeral (not stored in `messages`),
so measure effect as "candidate skill was `skill_view`ed in that turn", not by searching stored
text.

"Bots skip installed skills" — diagnose in this order before changing anything:
0. Split the surface first: kanban runs vs chat turns. The recommend hook runs on kanban only for
   the profiles in `~/.hermes/skill-routing/routing.json` `kanban_profiles` and skips the others
   (`skip platform=kanban` in `~/.hermes/logs/skill_recommend.log`), so for those a low kanban
   load rate means "no recommendation ever reached the worker", not model judgment. For routed
   profiles measure the effect from `skill-routing/ledger/{rec,use}.jsonl`: per card with
   candidates, share that loaded a recommended skill in arm `on` vs the `off` holdout. That proves
   loading, not better output — say so. Also check the implementer has the skills that actually get used —
   reviewers' loads are mostly project skills, which implementer profiles often lack — and that the
   SOUL load-first table has a row for the bot's main task type (an implementer table without an
   "implementation" row matches almost none of its cards). Remedy design: `references/fleet-design-doc.md`
   → Skill routing.
0b. Check the recommend hook's index source is reachable before judging recommendations:
   `curl -s -m 3 -o /dev/null -w '%{http_code}' "$SKILL_INDEX_URL"` (default
   `http://127.0.0.1:3300/api/skills-index`, served through the dashboard's launchd port-forward).
   The hook fails open to its cache, so a truly dead index silently freezes new skills/synonyms
   out of recommendations with no error anywhere. Before calling it dead, retry with `-m 15` on
   `/api/health` too, check the port-forward pid still LISTENs (`lsof -nP -p <pid> -iTCP`) and
   that `~/.hermes/cache/skill_index.json` mtime is recent (the hook refreshes it every ~15 min) —
   a single short-timeout `000` is often transient, and reporting an outage from it is a false
   alarm.
1. Measure per human turn: was a relevant skill loaded in that turn OR earlier in the session.
   Most "skipped" turns are follow-ups with no relevant skill, and a skill loaded once stays in
   context, so a raw per-turn load rate (often ~6%) badly understates use.
2. Does that bot actually have the skill (`COLUMNS=250 hermes -p <bot> skills list`)? Design/
   methodology skills often live only in default — share them.
3. Is its category demoted to `[names only]`? That happens only under
   `agent.coding_context: focus`; under the default `auto` it is not the cause.
4. Model judgment: generic methodology skills (testing-strategy, analyze, architecture,
   code-review) get skipped as "already known" despite the MUST-load prompt, while project/
   procedure skills load fine. Fix with a SOUL section `## 스킬 먼저 로드`: a task-type → skill
   table, only two allowed skips (not in your list; already loaded and still in context), "don't
   just show 💡 — load it", and "this does not change role rules". Pair it with hook text saying
   "load first". An always-present index beats relying on the model's description-based choice.
Verify interactively (pty path below) with the previously missed question types plus a
near-miss negative (an off-topic question must load nothing, 0 tool calls). For a number that
holds up, run a trigger eval: ~20 prompts (half should-load incl. paraphrases that never name the
domain, half near-misses sharing its words), each 3×, target ≥80% loaded / ≤20% false loads —
three single runs are anecdote. Harness that works (`~/.hermes/hooks/skill_trigger_eval.py`):
`script -q /dev/null timeout 100 hermes -p <bot> chat -t skills -q "<q>"` per run, parse
`📚 Skill <name>` from the ANSI-stripped output, thread pool of ≤5 (bots share the provider login
with live Discord traffic). `-t skills` only: no file/terminal side effects, and the load decision
happens in the first seconds, so don't wait for the full answer. Run it as a background job with
notify (~40 min for 2 bots × 20 × 3). These local runs land in the bot's `state.db` as
`source='local'` sessions — every usage metric (monitor scripts, dashboards) must filter
`sessions.source='discord'` or the eval inflates it. When the eval is done, hide those sessions
from listings/dashboards (soft archive, recoverable): `hermes -p <bot> sessions archive --source
local --after "<eval start>" --before "<eval end>" --dry-run` → check every listed title is a
test prompt → rerun with `--yes`; sessions still marked open need `--include-open`. Any script
that pipes test messages through the recommend hook must set `SKILL_RECOMMEND_NOLOG=1` (see
`references/shell-hooks.md`), or its runs land in the hook log as real `platform=discord` turns.
Read each miss before concluding: a final-check or quick-task bot that declines an out-of-role
request and hands it off (showing only `💡`) is behaving correctly, so score bots on questions
inside their role. Also count `🧩` labels with no `skill_view` in that session — a fabricated label
defeats the marker; when a SOUL rule does not stop it, add the answer-side guard plugin
(`references/shell-hooks.md`) and offer moving that bot to a stronger model (the user's call: cost).

Discord is the claim the user cares about; CLI tests only prove the mechanism. Report the two
separately: "applied" (files, hook log `platform=discord`, `prompt-size --platform discord`) vs
"observed in a real Discord turn" (a `skill_view` in a `source='discord'` session that started
after the change, or the new SOUL phrase in that thread's stored prompt via the system_prompts
hash join below). Open threads only pick up SOUL edits if a compaction rebuilt their prompt
(`Compaction rebuilt a drifted system prompt` in the profile's `agent.log`) — check the stored
prompt rather than assuming either way. Bot-authored messages are ignored by default
(`allow_bots`), so a real Discord test needs the user to post: hand them a table (bot, paste-ready
message, expected `🧩` line, what it proves) and say each goes as a separate NEW channel message.
Write each mention as the bot's Discord APP name (e.g. `@hermes_sonnet5`), not the profile name —
the user picks from autocomplete, and app names can still carry an old model name after a model
switch (only the user can rename the app in the developer portal; suggest it). Before judging
results, confirm which profile received each test (`sessions.origin_json` → `profile`,
`parent_chat_id` for the channel); a misrouted mention looks like a feature failure.
Cover: every bot not yet observed in Discord (one should-load question each), a question that
forces a split skill to open a `references/` file, a "where would you record a new lesson in
<skill> — location only, don't write" probe for the SOUL write rule, one off-topic message, and
one mid-thread follow-up containing a trigger word (must load nothing). Keep test messages
side-effect free: a "write a README/초안" prompt makes some bots save a real file into their cwd —
add "본문으로만, 파일은 만들지 마" or "위치만, 쓰지 마", and after the run `find <bot cwd> -newermt
"<test start>" -type f -not -path '*/.git/*'`, moving leftovers to `~/.Trash`. Afterwards verify from
`state.db` (`skill_view` incl. `file_path`) and the hook log, not from the Discord text. New SOUL rules reach new
threads; long open threads keep their stored prompt until compaction.
(분할 후 주: 위의 "system_prompts hash join below" 절차는 `verifying-bot-rules.md`에 있다.)

The user wants this hook ON for every profile; it measurably turns a skipped skill into a loaded one
(same interactive question: no `skill_view` without it, `code-review` + `github-code-review`
loaded with it). When bots under-load skills, check the hook is registered before anything else.
After adding or importing skills, run the hook's `--explain` with a few domain questions for
the new skills — Korean queries often miss them until synonyms are added. The `🧩 스킬:` usage
marker stays. Removing any injection hook: delete the `hooks:` block
from every profile `config.yaml` (backup first), `hermes -p <p> hooks revoke "<command>"`, wait
~30 s, confirm the hook log stops. Threads whose history already holds injected blocks or the
model's reactions to them keep imitating them — find them with a `state.db` query on a
distinctive phrase of the block and recommend `/compress` in those threads only (`/new` if the
user prefers a clean start).

## Bot skills at the size limit

`skill_manage` refuses any skill file over 100,000 chars — SKILL.md AND each `references/` file
(same check on `write_file`). A bot that hits it trims the file to just under the cap, so every
later patch fails again — visible only as `Tool skill_manage returned error … limit: 100,000`
WARNINGs in that profile's `errors.log`. Hermes' linter already warns at ~24k (`skill_view` loads
the whole body and it stays in context all session). Sweep all bots and include reference files,
not just the skill that errored — several sit at the cap together. `find -size` and
`prompt-size`'s `skill_md_bytes` count bytes (Korean ≈3 bytes/char), so use them only as a
prefilter and decide on `wc -m`:
`find ~/.hermes/profiles/*/skills \( -name SKILL.md -o -path '*/references/*.md' \) -not -path '*/.archive/*' -size +80k -exec wc -m {} + | sort -rn`
A reference file already near the cap is split sideways: keep its name for the first part (old
pointers keep working), move whole `## ` sections to sibling topic files, add a note at its top
naming them, and list each sibling in SKILL.md's References with its own "read when".

Split (bot-owned skills need the user's OK):
1. Back up each dir: `COPYFILE_DISABLE=1 tar -C <category dir> -czf
   ~/.hermes/backups/<ts>_skill_split/<name>.tgz <name>` — without the env var macOS adds `._*`
   AppleDouble members that break any later diff or check.
2. Target shape: SKILL.md ≤20k (the user's record rule, written as one line at the top of the
   split skill) with always-on rules first (role boundaries, approval/submission
   gates, current-state facts — after compaction only the start may survive), a short step
   overview, then `## References` listing every file with a "read when …" condition. Detail moves
   verbatim into topical `references/` (extend an existing topic file before creating one), one
   level deep, `## Contents` atop reference files over 100 lines, frontmatter byte-identical.
   When the skill records a rule the project later relaxed (a ban with a newer exception track in
   AGENTS.md), the SKILL.md summary must restate the exception's conditions from AGENTS.md (scope,
   licence/approval gates, who decides) — "the recorded exception is X" alone reads as permission —
   and the old ban, kept verbatim for the checker, gets a one-line scope note above it.
3. Gate: `python3 scripts/skill_split_check.py <profile> <name> <backup dir>` must print PASS —
   every non-empty original line (old SKILL.md + old references) still present, size, frontmatter,
   every reference linked. Run it on the untouched skill first to prove it reports 0 missing.
   Two checker copies exist with different argv (`scripts/skill_split_check.py <profile> <name>
   <backup>` here; `~/.hermes/scripts/skill_split_check.py <name> --profile <p> --backup <dir>` in
   the runbook) — read each one's argv handling and run both. This copy reads the original
   `templates/` files but searches only SKILL.md + references for them, so a skill with
   `templates/` reports those lines missing even before the split: confirm with `cmp` on each
   template against the backup and re-run against a backup copy without `templates/`.
   A moved "see below/above" line keeps its original text; add a separate `(분할 후 주: …는
   `<file>`에 있다.)` line after the paragraph — editing the original line fails the checker.
4. Each skill needs a full read, so give one skill per subagent in parallel with the rules
   above, the checker command, and "the bot is live: re-check SKILL.md mtime before the final
   write and merge". Re-run the checker yourself on every result — children self-report.
5. Verify loading through Hermes itself, not just the files: with
   `HERMES_HOME=~/.hermes/profiles/<bot>` and the Hermes venv, call
   `tools.skills_tool.skill_view(name)` and `skill_view(name, file_path='references/<x>.md')` and
   check `success` + content length for every split skill.
6. Cause is bots appending incident narration to skills, so prevent the repeat with a SOUL
   section `## 스킬에 기록할 때` in every bot: lessons only (rule + one-clause why; no dates, card/
   PR numbers, narration); check `wc -m` before a patch and, past 20,000 chars, add nothing to the
   SKILL.md body — append to the matching `references/<topic>.md` via `skill_manage` with
   `file_path` (new topic file if none fits) and add one router line only if it is not listed;
   on the 100k error, move content to references instead of trimming to fit.

## "자주 쓰는 스킬" / "누가 만든 스킬인지"

1. Usage: read the hub's skills inventory from inside the api pod (port-forwarded web pages only
   return HTML): `kubectl --context docker-desktop -n hermes-hub exec deploy/api -- python -c
   "...urlopen('http://127.0.0.1:8000/v1/skills')..."` and sort by `usage_30d`; `used_by` gives the
   per-bot split, `ko.summary` a ready Korean one-liner. Split the answer into ops skills
   (kanban/fleet/disk/eval names) and general work skills — general ones (code-review, analyze)
   dominate raw counts and hide the ops ranking.
2. Provenance: the first `action=create` row per skill in every `skills/.curator_ledger.jsonl`
   (default + each profile). `actor=curator` = Hermes' background review saved it from that
   profile's conversation; `actor=agent` = created explicitly mid-conversation
   (`tools/skill_ledger.py::derive_actor`). No create row: `source=bundled` in the hub = shipped
   with Hermes; `claude-plugins/` copies (files dated 1980-01-01 from the package) = imported Claude
   plugin skills; Hermes-format frontmatter with no row = likely shipped, mark `[추정]`. Frontmatter
   `author:` is optional and rarely set — don't rely on it.
3. Report one table per group: skill | 30-day uses | main bots | creator | date | how, then flag
   overlapping skills (same job, different names) as a consolidation offer that needs the user's OK.
   Desktop-chat (default) counts can look low; say so as `[추정]` rather than explaining it away.

## Skill performance review ("스킬 성능 개선 방향")

Measure context cost, not load counts. A loaded skill stays in context and is re-read (cache read)
on every later call in that session, so rank by **carry = tool-result chars × assistant calls after
the load** (read-only `state.db`: join `skill_view` tool_calls ids to `role='tool'` result lengths).
Also count, per bot:
- Forced preloads that never appear as `skill_view`: kanban review runs force-load `sdlc-review`
  (`hermes_cli/kanban_db_dispatch.py`), visible as a user message starting `[IMPORTANT: The user
  launched this CLI session with the "sdlc-review" skill preloaded`. Compare the bot's copy with
  the bundled one in `hermes-agent/skills` — reviewer's grew 9k→18k chars via in-review patches.
- Background review cost: `Background review complete: ... calls= cache_read= result=` lines in
  `~/.hermes/logs/agent.log*` and `profiles/<p>/logs/agent.log*`; cadence is
  `skills.creation_nudge_interval` (default 10 tool iterations; unset in bot configs).
- `skill_manage` calls and `.curator_ledger.jsonl` actors per bot (edit churn).
- Repeat loads in a session: most follow a compaction (`messages._compressed_summary=1`), so
  they are legitimate — don't report them as waste.
Compare with `sessions` cache_read+input per assistant call (baseline) and convert chars→tokens
at ~2.75 chars/token, marked `[추정]` and as an upper bound (compaction drops carried text).
Coder-side skills were <1% of its context; the reviewer is where skills matter. Project skills
(e.g. a competition skill) stop costing when the project ends — weigh ROI by remaining weeks.
Fixes that worked (12-18): `skills.creation_nudge_interval: 20` in the reviewer config (CLI warns
"not a recognized key" but `agent_init.py` reads `skills.creation_nudge_interval`; verify with the
Hermes venv `yaml.safe_load`), and shrinking the force-preloaded `sdlc-review` back to ~9.6k plus
the biggest project skill to <20k via the split procedure (one subagent per skill, both checkers
PASS, `skill_view` check). When a reference keeps most of its body under `## Contents`, split by
bold-titled blocks and give each moved block its own `## ` heading in the sibling. The bot re-grows
a trimmed skill through in-review patches — re-measure SKILL.md size a week later.
Idle compaction (`compression.idle_compact_after_seconds`, default 0) only pays off for bots with
long-lived Discord threads (here only the reviewer): measure >1h resume gaps and the context carried
at each resume (reset the running total at `_compressed_summary` rows) before enabling. Gateway
logs `Background idle compaction: session=... result=...`. Follow-up comparison script:
`~/.hermes/scripts/perf_review.py --dry-run` (per-call context by source, resume context median,
idle-compaction results, reviewer bg-review per day matched by `[session_id]`, skill sizes).

Fixes, in order of effect per effort:
0. Skill-index noise: per bot, measure the `<available_skills>` block's share of the latest stored
   system prompt (`sessions.system_prompt_hash` → `system_prompts.prompt`, read-only) and the
   skills unused for 30 days (`skills/.usage.json` `last_used_at`; confirm with that bot's
   `state.db` `skill_view` count before calling one unused — usage.json can under-count). Personal/
   creative skills (notes, messaging, music, p5js…) in a work bot's index add wrong candidates on
   every turn; disable per bot with `hermes -p <bot> skills config` after the user approves the list.
   Skills with `environments: [kanban]` appear and disappear from a chat's skill list depending on
   the kanban context — that flapping is expected, not churn.
1. Background-review cadence: back up the bot's `config.yaml`, then
   `hermes -p <bot> config set skills.creation_nudge_interval 20`. The CLI warns "not a recognized
   config key" — harmless, `agent/agent_init.py` reads `skills.creation_nudge_interval`. Prove the
   value parsed under `skills:` with the Hermes venv (`~/.hermes/hermes-agent/venv/bin/python`,
   `yaml.safe_load`), since the CLI may append it after a comment line. Kanban runs pick it up at
   spawn; open chat sessions when their agent is rebuilt `[추정]`.
2. Shrink the force-preloaded `sdlc-review` back toward its bundled size (≤10k) and diet
   oversized project skills (SKILL.md ≤20k, big references split sideways) with the split
   procedure above — one skill per subagent, tgz backup first, both checkers PASS.
3. Merge overlapping bot skills only with the user's OK (they are bot-owned).
Measure the effect as the bot's cache_read+input per assistant call before/after over a week.

Applying it to threads that are already open: the user does not have to start a new thread.
`/compress` (alias `/compact`) in that thread summarizes history — dropping skill bodies and big
tool outputs loaded earlier — and ALWAYS rebuilds the system prompt (`agent/conversation_compression.py`),
so new SOUL/skill-index changes land too. `/compress here N` keeps the last N exchanges verbatim;
`/compress focus <topic>` steers the summary. Kanban runs are fresh sessions and need nothing.
Offer `/compress` before suggesting `/new`.

## "Do the bots use plugins?"

Discord bots run Hermes, so Claude Code plugins (`claude plugin list`) never apply to them —
say so first. For Hermes: `hermes -p <bot> plugins list` (Source column: `bundled` vs
user-installed), and actual use = counts of plugin-provided tool names (`browser_*`,
`web_search`/`web_extract`, `vision_analyze`, `image_*`, `memory`) in that bot's
`messages.tool_calls` over 30 days (read-only `state.db`). Report a per-bot table: total tool
calls vs plugin-backed calls.
