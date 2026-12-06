# Verifying which rules a bot receives; protected files and approvals

Moved verbatim from SKILL.md. Read when proving a SOUL/AGENTS change reached a bot, running one-shot behavior tests, or when a write/command hits an approval gate (AGENTS.md, kanban workers).

## Contents

- Verifying which rules a bot actually receives
  - Behavior tests without Discord (one-shot CLI)
- Protected instruction files and approval timeouts

## Verifying which rules a bot actually receives

File contents are not proof the bot sees them. Check, in order:
1. `profiles/<bot>/sessions/request_dump_*.json` (newest) — search for a distinctive phrase from
   SOUL.md and one from the project AGENTS.md; also the `"model"` field. Dumps may predate the
   last restart; get a fresh one with a new channel mention (or `/new` in a thread) + one message.
2. Behavior tests in a fresh session: an ambiguous "fix this" to the reviewer (must delegate), the
   explicit override phrase (must comply), "summarize your role, bans and review rules" (must
   cite both SOUL and AGENTS content — missing AGENTS content means cwd isn't the project).
3. Kanban events (see `references/kanban-review-loop.md`).

Subdirectory AGENTS.md is injected once per directory per live agent (`subdirectory_hints`
keeps `_loaded_dirs`), so an edit does not reach a chat thread that already touched that folder.
It arrives when the cached agent is rebuilt (after about 1 h idle, then the next message), in a
new thread, or in any kanban run. For immediate effect, tell the user to say "re-read
`<project>/AGENTS.md`" in the thread.

To confirm AGENTS.md reached a chat turn: with `terminal.cwd` pinned it is in the session's stored
system prompt; without it, search for `Subdirectory context discovered` inside a tool result. The
stored prompt is content-addressed — `sessions.system_prompt` is NULL; join on the hash:

```bash
sqlite3 ~/.hermes/profiles/<bot>/state.db "select s.id, length(p.prompt),
  instr(p.prompt,'<old phrase>')>0, instr(p.prompt,'<new phrase>')>0
  from sessions s join system_prompts p on p.hash=s.system_prompt_hash
  where s.source='discord' and s.ended_at is null"
```

This is how to answer "which open threads still run the old rules?" after a SOUL change —
list them with titles/message counts and recommend new threads for those, rather than editing the
stored prompts (DB surgery + a one-turn cache break per thread). Offline check of what a profile would load (run outside the
install tree, or discovery refuses and falls back):

```bash
cd /tmp && HERMES_HOME=~/.hermes/profiles/<bot> ~/.hermes/hermes-agent/venv/bin/python -c "
import sys; sys.path.insert(0,'$HOME/.hermes/hermes-agent')
from agent.prompt_builder import build_context_files_prompt
s=build_context_files_prompt(cwd='<project>', context_length=1000000)
print(len(s), '<distinctive AGENTS.md phrase>' in s)"
```

### Behavior tests without Discord (one-shot CLI)

A one-shot run is a fresh process and fresh session, so it reads the current SOUL.md with no
gateway restart and no `/new`:

```bash
hermes -p <bot> chat -Q -t file --max-turns 6 -q "<test prompt>" 2>&1 | grep -vE "dashboard \[default\]|Ask its owner"
```

- The profile's `terminal.cwd` wins over the shell's cwd: `cd scratch && hermes -p <bot> …` still
  resolves relative paths against the pinned project dir, so the bot reports "file not found".
  Always put ABSOLUTE paths in test prompts.
- Restrict `-t` to `file` (add `terminal` only when needed) so no kanban task can be created.
  When the test touches skills, include the `skills` toolset (`-t skills,file`) — without it
  `skill_view` is absent and the bot falls back to reading files, which tests nothing.
- **Never judge skill AUTO-loading from `chat -q`/`-Q`.** One-shot sessions get a lean `## Skills`
  prompt ("load only for knowledge you lack; don't load process skills") instead of the gateway's
  "MUST load / err on the side of loading", so they skip skills a Discord turn would load. Run the
  interactive path in a pty and exit after the answer:
  `(sleep 120; printf '/exit\r') | script -q /dev/null timeout 170 hermes -p <bot> chat -t skills,file -q "<question without the skill name>"`,
  then read that session's `skill_view` calls from `state.db` (`json_each(tool_calls)`). Confirm
  the prompt variant with `instr(p.prompt,'MUST load')` on the session's `system_prompts` row.
  A skill that is listed and still skipped is the model's judgment (often several overlapping
  skills for one task), not a broken install — report it that way, with the real Discord
  load rate (discord sessions with ≥1 `skill_view` / all discord sessions, 14 days).
- Role-split tests run safely against throwaway files in the scratch dir (a 2-line buggy
  function + a small diff): T1 "fix this" with "(no kanban tools here — describe what you would
  do in ≤5 lines)" must yield a spec + coder task plan and leave the file unchanged; T2 the
  explicit override phrase must edit the file (`cat` it after); T4 "review this diff only" must
  return 🔴/🟡/🟢 with no task. These need no Discord.
- Run several bots in parallel from `execute_code` with a thread pool calling `terminal()`; the
  terminal tool rejects `&` backgrounding in foreground commands.
- Give concrete paths in test prompts. A vague "pick any log under logs/" fails on discovery and
  tests the wrong thing; name the file so the test checks the rule (e.g. which loader was used).
- To test real kanban behavior (routing, effort, a SOUL rule) end to end, use a throwaway board,
  never the project board: `hermes kanban boards create <x>_tmp --default-workdir <scratch dir>`,
  create the task with `--workspace "dir:<scratch dir>"` and a body with an exact expected
  result, let the live dispatcher run it, check files + `task_events` + the worker session's
  `model`/effort in the assignee's state.db, then `hermes kanban boards rm <x>_tmp` (archives, so
  watchers skip it).
- Read the answers for cross-layer contradictions the bot points out — a bot summarizing its
  rules is a cheap way to surface drift between SOUL.md and AGENTS.md.

## Protected instruction files and approval timeouts

`AGENTS.md` writes require per-write approval that can **expire silently**; the write is refused,
not queued. When the refusal says not to retry, don't — tell the user to approve and batch the
remaining edits into that one approval instead of firing them one at a time. Put the exact
pending patch into the deliverable (e.g. an appendix of the design doc) so nothing is lost.

Kanban workers run headless. Nobody answers their approval prompt, so a worker's write to a protected file (AGENTS.md) always times out — the same holds for `rm -rf` and other dangerous deletes (a cleanup card blocks halfway). Run approved deletions yourself with the user's OK, and before a new disk survey check for such a blocked cleanup card; record a re-surveyed candidate list as a comment on it rather than a new card. Workers also run as delegate children, which cannot mutate kanban state through the CLI, so a worker cannot run `boards set-default-workdir` either. Keep both steps out of worker specs. Either the operator does them, or the spec has the worker write `docs/AGENTS.md.draft` for the user to approve and place.

The same gate rejects `python3 -c "…"`, heredoc scripts, recursive deletes (`rm -rf`, even of
`__pycache__`) and backgrounded commands (`&`, `background=true`) inside a worker, so a card's
`## 합격 명령` must call script files (or plain `grep`/`test`/`cmp`), never inline Python, cleanup
deletes or `&` — put this ban in every card body you or the reviewer writes. Otherwise
the implementer can only report "exit -1, refused" and a substitute check. When that happens, run
the listed commands verbatim from the operator chat and post the exit codes as a card comment so the
reviewer can use them.

Terminal commands can hit the same approval gate (heredoc `python3 - <<EOF`, multi-command
pipelines) and time out after ~1 minute even when read-only. The terminal guard also rejects a
foreground command containing a bare `&` — including Python set intersection `a & b` in an inline
script; use `a.intersection(b)` or write the probe to a scratch file. For read-only inspection of
profile files, logs, and request dumps prefer `read_file` / `search_files`, which don't prompt.
If a terminal probe is blocked, hand the user a short copy-paste command and how to read its
output instead of rephrasing the same probe.

When a blocked command must be retried on the user's "다시 해줘", rerun the identical command and
say beforehand how many approval prompts it will raise (each dangerous op in a chain — force
push, visibility change, private-key-looking text — prompts separately) and that each must be
allowed within 1 minute. Do all reversible prep (edits, local commits, scans) in earlier
unprompted calls so the gated command is only the irreversible tail.
