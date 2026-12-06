# Projects, AGENTS.md layering and project switches

Moved verbatim from SKILL.md. Read when moving rules between SOUL.md and AGENTS.md, starting/switching/moving a project, or when asked whether work from different sessions can mix.

## Keeping SOUL.md project-agnostic / switching projects

SOUL.md holds role rules only (role split, override clause, severity levels, loop cap, decision authority, mention token). Anything naming a project, path, seed set, opponent list, tool file, or AGENTS.md section number belongs in that project's AGENTS.md. SOUL says only "read AGENTS.md in the working directory; project rules override habits; completion criteria are numbers against the project's own validation method".

Moving rules out of SOUL — order matters:
1. Back up SOUL.md ×3 and AGENTS.md with one timestamp suffix.
2. Add the missing rules to AGENTS.md **first**, then strip SOUL.md. Reversing the order leaves a window where a freshly spawned kanban/review session has neither copy.
3. Grep all SOUL.md files for project words to confirm nothing is left.
4. Run one-shot tests: reviewer "summarize role + review rules + this project's validation" must cite both layers; helper reading a named log must use the project loader.

Editing SOUL/AGENTS while a kanban task runs is safe. Sessions build their system prompt at start, so a running task finishes on the old rules. Only sessions spawned after the edit, such as the review run, see the new ones.

Project switch recommendation:
- Sequential projects: reuse the bots. Create a new project folder with its own AGENTS.md, set `hermes -p <bot> config set terminal.cwd "<new project>"` for each bot, and make a new kanban board.
- Concurrent projects: clone a new bot set with `hermes profile create <name> --clone`, give it new Discord apps and tokens, and a separate channel. One profile has one `terminal.cwd`, so one bot serving two projects mixes their rules.
- Alternative for concurrent work without new bots: set `terminal.cwd` to a common parent. AGENTS.md then only arrives when the first tool call touches the project, so the thread must name the project.
- Per-channel settings (`platforms.discord.channel_overrides[<channel>]`) cover only model, provider and `system_prompt`, not cwd. A channel-per-project setup can only point at its folder through that channel's `system_prompt` ("this channel is <folder>; read its AGENTS.md first").
- Also clear project facts from bot memory when switching; memory is injected regardless of cwd.

### Can work from different sessions mix?

Chat history never crosses sessions and kanban workers see only their board. Leakage comes from
state shared across ALL of a bot's sessions — check each when the user asks:
- **Bot memory** (`profiles/<bot>/memories/MEMORY.md`) is injected into every session; a line
  about project A reaches project B's thread. Keep project facts in that project's AGENTS.md.
- **Background skill review** edits the bot's skills after sessions (`grep "Background review
  complete" profiles/*/logs/agent.log` → `result=skill`), so one project's specifics land in
  skills other projects load.
- **Shared cwd**: with `terminal.cwd` = parent, a thread can open another project's files and pull
  in its AGENTS.md (search that session's `messages.tool_calls` for the other folder name).
- **One thread, several jobs/bots**: bots take over each other's work.
Mitigation to recommend: one project per thread (name it in the first message), project facts in
AGENTS.md not memory, every kanban task `--workspace dir:<project>`.

The real cross-project risk on one machine is usually **CPU contention, not context**: check
`uptime` load vs `sysctl -n hw.ncpu` and `pgrep -fl "work kanban task"` across boards. Workers
from two projects running at once skew timing-sensitive measurements (per-step timeouts, h2h
wall time, benchmark seconds) in the other project. Recommend not overlapping heavy
measurement runs across boards, and require reports to record loadavg so a slow result can be
attributed. When moving a memory line into a project AGENTS.md, note that open threads keep
the old memory until a new session starts.

### One parent folder, one subfolder per project (e.g. per client or product)

This avoids new bots. AGENTS.md discovery walks from the git root down to the cwd and loads every AGENTS.md on that path. Without a git root it loads only the cwd's file. **A project subfolder with its own `.git` (cloned repo, `git init` for its own remote) becomes its own root, so the parent's shared AGENTS.md silently stops loading there.** Check every project folder with `agent.prompt_builder._agents_md_directory_chain(Path(<project>))` (Hermes venv) — each must list the parent. For a nested repo, keep its git and make the project AGENTS.md open with "read `../AGENTS.md` (shared rules) first; this file wins on conflict". If that nested repo is public, add `AGENTS.md` to its `.git/info/exclude` (local, untracked) so bot-ops rules never get pushed with it. A bot asked "do the shared rules apply to every project folder?" answers from its prompt and says yes. Run the chain check and correct it with the output. Also check each board's `default_workdir` (`board.json`): a board created without `--default-workdir` has `null`, and its tasks fall back to whatever workspace the creator passed. Target layout: parent `AGENTS.md` = shared rules (reporting, review severity/loop cap, roles, decision authority), `<project>/AGENTS.md` = project-only rules (validation set, domain rules, current deployed build, failed ideas), `git init` at the parent with `logs/` and `.venv` in `.gitignore`, bot `terminal.cwd` = parent, and one kanban board per project whose workdir is the project subfolder.

Timing: don't move a project while kanban verification runs on it. If a second project must start before the first is wound down, create `<parent>/<new>/AGENTS.md` (shared sections copied in) plus a new board and skip `git init` for now — a project-specific parent AGENTS.md would leak into every subfolder. Once the user says the live project is winding down, do the full move.

Full move (rename + symlink — no path rewriting, no venv rebuild):
1. Preflight: `hermes kanban --board <b> list` (nothing running), `ps` for processes under the project path, `du -sh` of top-level items, count files hard-coding the absolute path (`grep -rIlF "<old path>" --exclude-dir={logs,.venv}`), check `.venv/pyvenv.cfg`, bot memories, cron jobs, board `default_workdir`. Hundreds of hard-coded paths is the normal finding — that is why the symlink is used.
2. Back up bot `config.yaml`s, `kanban/boards/<b>/board.json`, AGENTS.md and any memory file you will edit into one `~/.hermes/backups/<ts>/`.
3. If the target parent name already exists, show its contents and age and move it to `~/.Trash/<name>_<ts>` rather than `rm` (recoverable). `ls ~/.Trash` is TCC-blocked; verify with `stat` on the exact path.
4. `mkdir <parent>; mv "<old>" <parent>/<project>; ln -s <parent>/<project> "<old>"`. Same-volume `mv` is an instant rename even for GBs of logs; the symlink keeps every hard-coded path and the venv working. Verify: venv import + one real data read through the project loader.
5. Split AGENTS.md: parent = shared rules (reporting, roles, review, decision authority, behavior tests); project = original domain sections kept verbatim + short "supplement" sections for project-specific review/report/override details, with a header naming the board, work-log doc and interpreter. Draft both in scratch, then prove coverage in Python: every non-blank line of the original must appear in one of the two drafts or be deliberately rewritten into a shared section — list the misses and account for each before writing.
6. `git init` at the parent with `.gitignore` (logs/, **/.venv/, _tmp_*, *.pkl, *.gz, .DS_Store, *.bak_*) — required for the chain load. Commit only when the user asks, and size the candidate set first: `git status --porcelain -uall | wc -l` plus a byte sum of the listed files. Experiment folders (`analysis/`) typically hold hundreds of MB of regenerable result data (json/jsonl/html/csv/txt/log) — add `**/analysis/**/*.<ext>` rules so only scripts and md are tracked, then re-sum. Set `git config core.quotepath off` so non-ASCII paths print readably. Local only: never add a remote unless asked (submission code must stay private).
7. Point Hermes at it: `hermes -p <bot> config set terminal.cwd <parent>` ×3; board `default_workdir` → `<parent>/<project>` (`hermes kanban boards set-default-workdir`); rewrite the old path in bot memories and your own memory.
8. Prove the load chain offline: from `<parent>/<project>`, `agent.prompt_builder._agents_md_directory_chain(Path(cwd))` must return both files and `_load_agents_md(Path(cwd))` must contain a phrase from each.
9. Behavior tests, then ask before `hermes gateway restart` (all bots reconnect) so chat bots pick up the new cwd.

What each surface gets after the move: kanban workers (cwd = board workdir = project) get parent + project AGENTS.md from turn one — boards pass `default_workdir` only to `dir`/`worktree` task kinds, not scratch. **Task creation defaults to `scratch`** (CLI and the bots' `kanban_create` tool alike), so a task created without a workspace runs in a temp dir with no project AGENTS.md. Always pass `--workspace dir:<absolute project path>` (bare `dir` is rejected) or `workspace_kind="dir"` + `workspace_path`, check `workspace_kind/workspace_path` in the DB right after creating, and write the rule into the shared AGENTS.md and the task-creating bot's SOUL. A task created wrong: `block` then `archive` it before a worker claims it, and recreate. A chat bot with cwd = parent gets only the shared file up front; project rules arrive when a tool first touches the project folder. So a no-tools "summarize this project's validation set" test correctly answers "not loaded" — rerun it with file tools allowed; a pass is citing the project numbers after reading.

New project AGENTS.md checklist:
- The header line points at the shared file.
- Board name and work-log path are listed.
- The rules page is saved verbatim to `docs/rules_원문_<date>.txt` and the AGENTS summary cites
  its clause numbers.
- Every rule that is not yet verified is written as `<미확인>`, together with "don't start work
  that depends on it until the source is quoted". Fill it in once the user supplies the text.
- When the project's deliverables are themselves prompts (agent configs, `SKILL.md`,
  `system.md`), add a line saying those files are artifacts to edit, not instructions to the bot.
  Also forbid naming a deliverable file `AGENTS.md`, because subdirectory discovery would load it
  as bot rules.
- Confirm it reaches only that folder with `_agents_md_candidates` on it and on a sibling
  project.

Each new project needs its own AGENTS.md, but only the project-specific part is new. A bot can draft it from the rules page using the existing file's structure. The user sets the numeric pass thresholds (seed count, cut-off) themselves, since every later verdict hangs on them.

Keep the "current deployed build / main line" lines in AGENTS.md current. A stale baseline there makes every h2h compare against the wrong file. When the user names a new deployed version, check the file exists (`ls submissions/`), update the validation-set line and the structure/lineage lines together, and keep the old baseline as an extra opponent rather than dropping it.
