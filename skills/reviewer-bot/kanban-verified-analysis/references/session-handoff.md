# Writing a session handoff (document + next-session prompt)

Read when the user closes a thread and asks for a handoff document ("인계 문서 써줘") or a prompt for a new session. The next session trusts this file more than its own memory, so every number in it must be re-verified at write time.

## Procedure
1. **Sweep for state before writing a word.**
   - Board: open cards on every board (`for b in ~/.hermes/kanban/boards/*; do sqlite3 $b/kanban.db "select count(*) from tasks where status not in ('done','archived')"; done`), the project board's recent cards, and live runs/worker pids.
   - Repo: `git log --oneline -8`, `git status --porcelain`, `git diff --stat`. Uncommitted edits you made earlier must be listed, not silently left.
   - Remote: re-list submissions (the remote platform CLI) and cron jobs (`hermes cron list`: next run, last run status).
   - Scratch: `ls -lt <profile scratch>/<work dir>` for files newer than your last delivered report. An errored or interrupted turn can leave a finished analysis that the user never received; it belongs in the handoff as "not yet reported".
2. **Re-verify each headline number from its source** (result json, `shasum -a 256` on rebuilt artifacts, DB query, CLI listing). Put the source at the end of the line. Mark anything you could not re-check `[미확인]`, including other sessions' summaries you only read.
3. **Write the sections the user named, in their order.** Default set: current state / finished stages with doc paths, card ids, commits and verdicts / open cards / user decisions (short original quotes for overrides) / next steps in priority order / cautions. Lists, not tables.
4. **Make artifact preservation step 1 when anything lives in auto-pruned scratch.** Compute the prune deadline from the newest mtime (+24 h idle) and write it as a clock time. Say which small docs to copy into the project and which large outputs stay (sha + recipe suffice).
5. **Respect "don't touch other files"**: write only the handoff file; do not commit or tidy. Record the pending commit as a next step instead.
6. **Side projects the user names** ("X 정리 쪽 남은 일") get their own last section: read that project's last cleanup card summary, then re-check the current state (a delete that was blocked may since have been done by hand), and list only what still needs a user decision.
7. Note stale lines in rule files (e.g. an AGENTS line naming superseded final candidates) as "ask the user", never edit them in a handoff.
8. Read the file back (`wc -l`, `grep -n '^## '`) before reporting it saved.

## After the handoff, the old thread may keep running beside the new session
- When the user keeps using this thread after you handed off, assume the new session is already working the same repo. Before any commit, card or edit, re-run `git log --oneline -4`, `git status --porcelain` and the board's newest cards. Items the handoff listed as "next" may already be done (docs copied, commit made), and a new card may be running.
- Do not redo finished handoff items. Scope any new card so its write set is disjoint from the running card's (name the other card's files as off-limits in the body), because two sessions editing one file lose edits.

## When you are the new session receiving a handoff
- Treat every line as a claim with a timestamp. Before you repeat it or ask the user to decide on it, re-check it at the source: submissions list, `kanban runs`, a fresh LB download, `git status --porcelain` and `git log` in the repo the item names.
- Check carried-over chores first. An item copied through several handoffs ("N uncommitted lines") may have been finished by a commit nobody recorded; report it as done with the commit hash instead of asking for a decision.
- Re-derive rank and medal-cut statements from the LB of the hour, not from the document. On a moving plateau the cut and the tie count can change between the handoff and your first reply.
- Challenge the previous session's opinions as well as its numbers ("low priority", "closed"). Lead with `정정:` when one no longer holds.
- Kanban notifications stay subscribed to the old thread. Subscribe this thread (`notify-subscribe … --delivery-mode wake`) to the running cards you are asked to review.
- When a card you must review already has a review worker, read its verdict and compare it with your own check. Only comment.

## Plain-language progress summaries
- When the user asks for an easy, "high-school level" recap of the work so far, also save it as `docs/<쉬운_정리>_<MMDD>.md` in the project, commit only that file, and attach it (`MEDIA:`). A chat-only recap gets asked for later as "where is that document?".
- When you save the recap, fold in every correction made since it was first sent, so the file never repeats a claim you already retracted.

## Next-session prompt
- Order: who you are → files to read first, in order, with "do not start before reading" → 4–6 line state summary pointing at the handoff doc as the source of truth → numbered first actions (urgent preservation first, then unreported results, then items waiting on the user) → standing rules (role split, submit/push/GPU/delete only on explicit word, report format, verify-before-write).
- Deliver it in a code block in chat; do not write it to a file unless asked.
