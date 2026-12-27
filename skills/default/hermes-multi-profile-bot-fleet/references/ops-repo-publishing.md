# Ops docs repo: project-agnostic docs, kanban hygiene, publishing

## Contents

- Keep fleet docs out of any project
- Metrics worth tracking (from kanban.db)
- Notify-subscription cleanup
- Publishing to GitHub without leaking identity
- Going public (private → public)
- Mirroring the ops docs to a Notion page
- Plain-language system map ("쉽게 그림으로 설명")
- README around the core ("핵심 위주로 메인에 정리")
- Filing upstream bug reports from ops findings
- Including skills and SOUL.md
- Checking published history ("이력도 확인해줘")
- Updating the docs after an ops change

## Keep fleet docs out of any project

Fleet operation (bots, gateway, rule layers, pipeline, runbook) is not project content. A doc
living in a project repo drifts into that project's vocabulary (paths, versions, thresholds) and
is invisible from the next project. Put it in its own repo (e.g. `~/hermes-ops`) and leave a
one-line "moved to …" stub at the old path (history stays in git).

Layout that worked (one topic per file, current state separate from history):

| File | Content |
|---|---|
| `docs/01_운영구조.md` | bots, runtime, per-profile config, rule layers + "what goes in which layer" table, pipeline, verification, behavior tests |
| `docs/02_프로젝트_연결.md` | attach a new project (folder + AGENTS.md + board), `terminal.cwd` options (switch per project / common parent / per channel), project AGENTS.md template |
| `docs/03_runbook.md` | weekly check, model swap, after `hermes update`, rule edits, task anomalies, notify cleanup, rollback locations |
| `docs/04_운영지표.md` | metric definitions, baseline, dated record table |
| `docs/05_결정기록.md` | D1… decisions with reason + rejected alternative; reversals add a new row |
| `docs/06_이슈.md` | open issues only; resolved ones as a one-line summary |
| `docs/변경이력.md` | dated changes + backup paths — **local only** (user preference; `.gitignore` it) |
| `projects/<name>.md` | the only place project facts (paths, board, current build pointer) appear |
| `scripts/kanban_metrics.py` | read-only board metrics (open DB with `file:…?mode=ro`) |
| `scripts/sync_skills.py` | snapshot own skills + SOUL.md into the repo with redaction + PII check |

When generalizing, grep the result for project words and replace examples with neutral ones;
never copy a version number into ops docs — point at the project AGENTS.md instead.

## Metrics worth tracking (from kanban.db)

Reject rate (tasks with ≥1 `changes_requested` / tasks with `review_requested`), rounds at cap,
`crashed`, `reclaimed` split by payload `stale_lock` (lost work) vs manual, `protocol_violation`,
`blocked`/`block_loop_detected` whose reason asks for user approval (should be 0 once decision
authority is in SOUL), share of tasks with `model_override`, per-profile median run minutes, open
tasks by age, and a weekly table via `strftime('%Y-%W', created_at,'unixepoch','localtime')`.
Record a baseline row before changing rules so the effect is measurable.

## Notify-subscription cleanup

Gateway warnings `has no parent_chat_id anchor` are logged once per subscription row per gateway
process, for finished AND open tasks: rows a bot made with the CLI `notify-subscribe` (metadata has
`guild_id`, no `parent_chat_id`) all carry it, while rows made by `kanban_create` in a thread have
the anchor. The warning does not mean the user lost the notice — grep the same task ids for
`woke agent` and read the thread before calling it a fault. Cleanup is hygiene only: back up
`hermes kanban --board <b> notify-list --json`, then for every sub whose task is `done`/`archived`
run `notify-unsubscribe <task> --platform <p> --chat-id <c> [--thread-id <t>]`; keep subscriptions
on open tasks. Re-run `notify-list` to confirm.

## Publishing to GitHub without leaking identity

1. Scan before any push, both repos you might publish: secret patterns (Anthropic/GitHub/AWS
   keys, Discord bot token shape, private keys, platform API keys), sensitive files (`.env`,
   credential JSON such as `auth.json`), long numeric IDs (Discord user/channel), `/Users/<name>`,
   account names, big files (>5 MB), third-party code copies. Scan history too:
   `git log -p --all | grep -E …`. Report a per-repo table and a verdict (private ok / public ok
   after X / never public).
2. Code of a live project: private while it runs (its strategy leaks otherwise); third-party
   code needs a license check before going public.
3. Replace IDs in docs with placeholders (`<CHANNEL_ID>`, `<USER_ID>`) — originals stay in the
   live config/SOUL, so the fleet is unaffected.
4. `gh repo create <name> --private --source=. --remote=origin --push`; verify with
   `gh repo view … --json visibility,url` and `git ls-remote origin` matching local HEAD.
5. If anything identifying already landed in a commit, squash: `git checkout --orphan fresh &&
   git add -A && git commit … && git branch -D main && git branch -m main`, then re-grep
   `git log -p --all` (expect only the author email line) and `git push --force` — force push
   rewrites remote history, so ask first. Old commits linger on GitHub only by hash.

New scripts: use `#!/usr/bin/env python3` and re-exec into `~/.hermes/hermes-agent/venv` at
runtime; an absolute shebang leaks `/Users/<name>`. (Commit gating on the checker's exit code:
see "Including skills and SOUL.md".)

## Going public (private → public)

Run a full audit first and report it as a table (secrets, identity, active-project content,
broken refs, scripts run, README/LICENSE). Then:

1. **Active project content is the real leak, not keys.** Grep tracked files for
   project words, version tags, strategy vocabulary (seeds, opponents, win rate, pool, prices).
   Withhold files dense with live-project cases *in the sync script* (a `WITHHOLD` map that
   replaces the file with a "published after the project ends" stub, plus exact phrase → neutral
   phrase substitutions). The live skill in `~/.hermes` stays untouched, and the rule survives
   every future sync; release later by deleting the entry. Load the substitution pairs from a
   git-ignored local file (`public_subs_local.txt`, `original<TAB>replacement`, `\n` escaped) —
   a literal list in the tracked script publishes the very phrases it hides. Grep the pushed
   script for them afterwards.
2. **Real project connection info stays local.** `.gitignore` `projects/*.md` with
   `!projects/example.md`, publish only a blank template (connection table: folder, parent/project
   AGENTS.md, board + `default_workdir`, `terminal.cwd` option, env, work log; behavior-test
   table), `git rm --cached` the real files, and say "local only, template = example.md" in README
   and `02`. In every tracked doc, replace real project paths/board names with neutral examples
   (`~/work`, `~/work/webapp`, board `<보드>`/"메인 보드") — runbook commands, diagram labels,
   metric-table board names, decision-record wording and script usage lines included. Keep
   measured numbers; only the identifying names change.
3. Make the checker scan **every file git would publish** — `git ls-files -co --exclude-standard`
   (tracked + untracked-not-ignored) minus the local deny/redact/subs lists — not just the copied
   folders (docs and scripts leak too) and not a raw `rglob` (it scans git-ignored local files
   such as `projects/<real>.md` and `reports/`, so adding a project word to the deny list makes
   the gate fail on files that never ship).
   **Add each active project's name to the deny list the day the project starts**, not after a
   leak: the bots keep extending the snapshotted skills with new examples ("re-upload a <Platform>
   Dataset", "`<platform-cli> kernels list`"), and a word missing from the deny list passes the
   gate. A separate ad-hoc grep run after `sync` is NOT a gate — only the checker's exit code
   blocks the commit. When a leak does land: add neutral substitutions to `public_subs_local.txt`
   (longest phrase first, bare word last), add the word to `pii_local.txt`, re-sync, back up with
   `git bundle create <file> --all`, `git reset --soft <parent>` and recommit, then
   `git push --force-with-lease=main:<leaked-sha>` and verify from an anonymous clone with
   `git log --all -i -S <word>` (expect nothing). Match
   private keys by header (`-----BEGIN [A-Z ]*PRIVATE KEY-----`), never the words "private key"
   under `re.I`, or prose about keys trips it. Don't deny-list the public GitHub handle — it is
   already in the repo URL and belongs in LICENSE.
4. README for strangers: follow "README around the core" below (operating flow first, no
   disclaimer filler). Add a LICENSE (MIT unless the user says otherwise).
5. Author identity is the user's choice — offer the noreply address
   (`gh api user --jq '"\(.id)+\(.login)@users.noreply.github.com"'`) but switch to the real
   email when asked (it links commits to the profile's contribution graph; mention it is
   publicly visible via `.patch`). Set it repo-local only and rewrite with
   `git rebase --root --exec "git commit --amend --no-edit --reset-author"`. After the force
   push, `git fetch --prune` before re-grepping — the stale remote-tracking ref still shows the
   old email.
6. **Squash to one commit before flipping visibility**: withheld originals and replaced
   phrases still sit in earlier private commits. Re-grep `git log -p --all` for the withheld
   phrases, then `git push --force`, then `gh repo edit <repo> --visibility public
   --accept-visibility-change-consequences --add-topic …`, and verify with `gh repo view
   --json visibility,licenseInfo,repositoryTopics`. Tell the user this is irreversible once
   forked.
7. **Per-folder descriptions in the GitHub file list** = the message of the last commit touching
   each path. A single squashed commit shows one message on every folder. Instead of one squash,
   rebuild as one commit per top-level folder: `git checkout --orphan x && git rm -r -f -q --cached .`
   (`-f` is required — without it the index clear aborts when any file has staged changes, and
   the chained per-folder commits then run with no HEAD)
   then `git add <dir> && git commit -m "<what this folder is>"` per folder (root files last),
   confirm `git diff --stat <old> HEAD` is empty, swap branches, force push, and verify each with
   `gh api "repos/<o>/<r>/commits?path=<dir>&per_page=1" --jq '.[0].commit.message'`. Tell the
   user future commits overwrite a folder's label, so commit per folder to keep them meaningful.
   For routine edits, reuse the folder's existing message (`git add docs && git commit -m "<docs
   label>"`) so the label survives without another force push; no history rewrite needed.
8. **"Remove project X entirely" means history too.** Grep content AND file names ever tracked
   (`git log --all --name-only --format= | sort -u | grep -i <x>`) — a file removed by a normal
   commit (e.g. an untracked-now `projects/<x>.md`) still sits in history. Neutralize remaining
   mentions in skill snapshots via the local substitution list (not by editing the live skill),
   then rebuild the per-folder commits and force push.
9. **Verify from an anonymous clone, not the working tree**: `git clone https://github.com/<o>/<r>
   <scratch>`, then in the clone count commits/files, grep `git log -p --all` for project words,
   IDs, secrets, withheld phrases, check no local-only file is tracked, compile the scripts, and
   `diff -rq --exclude=.git <clone> <repo>` — the only differences must be the known local-only
   files (changelog, `projects/<real>.md`, deny/redact/subs lists) and `__pycache__`. Report it
   as a table when the user asks "제대로 된 거 맞지?". Grep for the project's DOMAIN
   vocabulary too, not only its name: board names, game or domain nouns inside examples in
   skills (e.g. a role word from the game), and domain terms in metric tables. Each new doc edit
   can reintroduce a real board name, so re-run this after every change that touches docs.

## Mirroring the ops docs to a Notion page

The user keeps a Notion page ("hermes ops") as the readable overview of the fleet and wants it
updated together with GitHub at the end of a change set. What they expect there: detailed,
with diagrams (structure, pipeline, hook sequence, rollout, gantt), charts from real metrics, and
a concrete example per section (a sample card, an allow/approve/block table, a W-number read).
- Generator lives in `~/.hermes/ops-notion/` (`content.md`, `captions.json`, `make_charts.py`,
  `notion_write.py`) — never leave it only in the scratch dir, which is pruned after 24 h idle.
- Charts: regenerate from `kanban_metrics.py --by first-run --json` and
  `--weekly --by-project --json`; numbers from the local-only design docs are fine here (the
  workspace is private) but keep Discord IDs, keys and chat ids out. State in the reply when a
  re-run shifted a number versus an earlier report.
- Publish (full rebuild): `notion_write.py <page_id> content.md captions.json` replaces the page body and swaps
  `[[IMG:<png>]]` marker paragraphs for uploaded images; diagrams are ```` ```mermaid ```` blocks.
  Verify by API read-back (block counts, code languages = mermaid, captions, no leftover markers);
  the agent browser has no Notion login, so ask the user to eyeball rendering.
- Publish (routine "stale values" fix, preferred once the page has a child page such as the system
  map): back up the live `GET /pages/<id>/markdown` to `notion_live_<date>_pre.md`, build
  `(old_str, new_str)` pairs from THAT live text (escapes like `1\~6`, `<table><tr><td>`), assert each
  occurs once, send them in one `update_content` call (see the `notion` skill), read back (image and
  child_page counts unchanged, old values gone), then apply the same edits to local `content.md`
  so a later full rebuild does not revert them. Leave historical values (experiment arms, past
  decisions) as they are; fix only current-state claims (header date, models/effort, channels, guard
  status, gantt, new decision rows).
- Publishing replaces the whole page and re-uploads every image, so all `[[IMG:]]` PNGs must exist
  locally first — run `make_charts.py` (its metric inputs are JSON files in `$TMPDIR`; if those are
  gone, regenerate them with `kanban_metrics.py`). Copy `content.md`/`make_charts.py` to dated
  backups before editing.
- Interim update (user asks mid-project): append/replace sections for the new work, keep older
  metric charts and say in the header callout which date they were measured; re-measure at the
  final update.
- Edit `content.md` in Python with `assert s.count(old)==1` per replacement; keep HTML tags
  (`<b>`) out of mermaid labels; check new charts for Korean glyphs and overlapping labels with
  `vision_analyze` before publishing. Read back with GET `/pages/<id>/markdown`: `[[IMG:` count 0,
  heading list, mermaid count.

## Plain-language system map ("쉽게 그림으로 설명")

When the user finds the fleet "too complex" and asks for an easy explanation on GitHub/Notion,
the deliverable is ONE page, `docs/00_시스템지도.md`, linked as the first row of README's
"먼저 볼 것" table ("처음이면 이것부터").
1. Read every value from live state, not from older docs (which lag): each profile's
   `config.yaml` (model, effort, enabled plugins), cron counts, and the decisions doc for each
   channel/feature's status. A decided-but-unbuilt feature (e.g. a feed channel) is labelled
   "준비 중" with its decision id; say where results really arrive today.
2. Shape: a one-line summary, a mermaid flowchart (user → chat channels → one gateway with the
   bots → kanban card loop; cron → alert channel → user), a sequence diagram of one card's life
   (create → work → review request → reject ≤2 / approve → optional fable final check → result;
"ship/restart = user"; fable drawn outside the loop), then
   small tables: bot | model | does | does not; guard | bot | mistake it stops | status;
   where alerts land; which doc to open for what. Emoji per node, short Korean labels.
3. Render before committing: extract each mermaid block to `.mmd` and run
   `npx -y @mermaid-js/mermaid-cli@11 -i d.mmd -o d.png -w 1400 -b white`, then inspect the PNG
   with vision. Few edges beat many: merge a request/response pair into one `A <-->|"① …<br/>④ …"| B`
   edge (two one-way edges between the same nodes print overlapping labels), keep side systems
   (dashboard, unbuilt channels) in the tables instead of the diagram, and use `flowchart TB`.
4. Gate with the staged-diff pattern scan (project words are often in the deny list — write
   "대회 프로젝트" instead), commit locally, show the PNGs in chat via `MEDIA:`, then ask for the
   push and whether to put the same page first in the Notion mirror (and refresh its stale values).
5. Notion copy: create it as a child page of the overview page (`POST /pages` with
   `parent.page_id`, emoji icon, markdown where each mermaid block is replaced by `[[IMG:map_N.png]]`,
   then `place_images` from `notion_write.py` with the rendered PNGs copied into `ops-notion/`).
   A child page lands at the END of the parent, so add a mention link as the first line inside the
   parent's top callout ("🗺️ 처음이면 <mention-page …>시스템 지도</mention-page>부터") via `update_content`.
   Record the child page id in the memo. From then on, avoid full-page replaces of the parent,
   because they may drop the child page.

## README around the core ("핵심 위주로 메인에 정리")

The user's meaning of "메인에 핵심만 요약해서 깔끔하게": the front page summarizes **how the
operation runs** (stages, who does what, principles) in short rows. It is neither a doc index
with maintainer procedures nor a bare teaser. Both failure modes were rejected:
too sparse ("핵심 4 bullets + 결과 숫자 표 + 4-row doc table" read as "메인에 아무 내용이 없다")
and too detailed (D-row refs, effort levels, a 6-row lessons table, disclaimers).

Accepted shape (~70 lines; detail lives in table cells, not in `###` subsections with bullets —
a 111-line version with seven subsections was sent back as "좀 깔끔하게만"), in order:
1. Title, one-line Korean intro, one English summary line. Nothing else above the first section.
2. `## 역할` (user later asked for it "상세하게"; current accepted shape): TWO tables with one row per bot —
   봇 | 구분 | 모델(추론) | 맡는 때 | 하지 않는 일, then 봇 | 하는 일 | 넘길 때 | 지키는 장치 — with facts taken from each
   live SOUL (escalation lines, role-guard limits, helper's exact-path commit rule) and guard modes from
   `cache/guards/*.mode`. Cells are short noun phrases that fit one line at 1280 px ("설계, 리뷰, 어려운 버그",
   "role-guard (막기)"), never sentences: a sentence-cell version was sent back with "정리만 잘되면".
   Screenshot the pushed page at 1280 px and shorten any cell that wraps. Current shape (user chose it
   for "더 직관적으로"): a 2×2 HTML `<table>` of bot cards, each `<td>` = `<b>emoji name</b><br><sub>model |
   position</sub>` + four lines ✅ 하는 일 / 🚫 하지 않는 일 / ↪️ 넘길 때 / 🛡️ 장치, a `<sub>` legend below. GitHub CSS
   sets tables to `width: max-content`, so `width="100%"`/`<td width>` do nothing; widen with a spacer
   `<img width="380" height="1" alt="">` as the last line of each cell (2×380 + padding fits the 846 px
   column without a scrollbar). Preview before pushing: `gh api -X POST /markdown -f mode=gfm -F text=@README.md`,
   wrap in github-markdown-css, open as file:// at 1280 px. Do not transpose it (items as rows, bots as columns): GitHub gives the label
   column ~50 px and Korean labels wrap one syllable per line. Then a short sentence block. Older shape:
   구분 (왕복 / 독립 점검 / 보조) | 봇 (모델) | 맡는 일 | 하지 않는 일, then ONE sentence
   (the final checker is a different model so it shares no design assumptions; neither approval nor
   its pass is a decision; only the user decides). No "…은 왕복 밖에 둔다" sentence — removed as filler.
   Name every bot by ROLE on the front page: the final checker is `🔎 auditor (Fable 5.2)`, with
   "(봇 이름 `fable-bot`)" once in the sentence so it links to the docs. The other bots are role
   names, so a model name there reads as an unexplained outlier. Rename only the README display —
   profile, Discord name, SOUL and `docs/` keep `fable-bot` (renaming them touches board
   assignment, notifications, cron and guard config for a cosmetic gain).
3. `## 운영 흐름`: the diagram (user request → `subgraph` "kanban 왕복" reviewer 설계 → coder 구현 →
   reviewer 리뷰 with a back edge "반려 최대 2회" → **auditor 최종점검 outside the box** → 사용자 결정,
   plus a dotted "점검 생략" edge), then ONE 5-row table 단계 | 담당 | 하는 일 | 규칙 (설계, 구현,
   리뷰, 최종점검, 결정), then one short paragraph for the 🔴/🟡/🟢 grades and which small requests
   skip cards. Follow it with `## 개발과 일반`: one sentence (bot roles and card flow are the same), then a
   3-column table 구분 | 개발 | 일반 with rows 맡기는 일, 시키는 곳, 작은 수정, 자동으로 붙는 스킬, 반려 상한,
   실험 기록, 사용자가 정하는 것. Take the values from the channel config, the shared competition AGENTS.md
   and the dev project's AGENTS.md. A single generic flow hides differences the user cares about.
4. `## 알림`: 2-row table (card results → the Discord thread that ordered the card; cron watch and
   cost reports → #알림, token-free).
5. `## 운영 원칙`: 3 one-line bullets (check code over rule prose, warn-then-enforce, short skill bodies).
6. `## 문서`: 4–5 linked rows (`[`docs/00_…`](docs/00_…)`), incl. `07_최종점검`. Then License.
- Reject cap is **2 rounds** by default (reviewer/coder SOUL `max 2 rounds`, `[round N/2]`), and a project
  AGENTS.md overrides it (the competition-common AGENTS.md says 3), so publish both: 개발 2회, 대회 3회. Read the
  live SOUL AND the project AGENTS.md files before writing or confirming the cap — `docs/` and earlier
  READMEs drifted, and a check against SOUL alone passes a page that is wrong for competitions.

Rules:
- **Never draw fable as a peer inside the loop or the gateway box.** Operationally it is an
  independent final check assigned after approval; it writes no code, requests no review, decides
  nothing.
- Cut filler: no "not a drop-in template" disclaimer, no snapshot-copy warning (it lives in
  runbook R13), no "괄호의 D 번호는…" notes, no prose repeating what the diagram shows.
- Take flow facts (stage owners, fable's boundaries) from `docs/01_운영구조.md` §5 and
  `docs/07_최종점검.md`, but the reject cap from the live SOUL — docs and older READMEs drifted.
- Numbers on the front page only if already in published docs; when citing work not yet recorded,
  add the D-row to `05` first (decision | reason with numbers | rejected alternatives). Before
  quoting a D-row, grep for its follow-up (`D<n>-결과`, a later superseding row) — an "inconclusive,
  re-run planned" row may have a published result that reverses it.
- Move maintainer-only procedure (sync commands, local list files) to a runbook R-section; fix
  stale counts while moving. Check published links against `git ls-files` — links to git-ignored
  design docs are dead on GitHub.
- If "핵심" is still ambiguous, lead with the operating flow and name the other reading (e.g. the
  timeline of how the ops evolved) as a [추정] line, instead of cutting sections again.

Diagram on GitHub: a wide `flowchart LR` with six nodes in a row is scaled down to fit the
column (seen at ~640×180 px, labels unreadable) even though mermaid-cli renders it fine. Plain
`flowchart TB` with the loop's nodes wired individually stacks them into one tall column. The
shape that reads well: `flowchart TB` outer, `subgraph LOOP["📋 kanban 왕복"]` with
`direction LR` inside (설계 → 구현 → 리뷰, back edge 반려), and edges attached to the SUBGRAPH
(`U --> LOOP`, `LOOP -->|승인| F`, `LOOP -.->|점검 생략| D`) — that keeps the loop as one row
and the check/decision below it (~640×530 px). Break two-word labels with `<br/>`
(`"🔎 auditor<br/>최종점검"`), or GitHub wraps mid-word ("최종점/검"). Check the pushed page
itself: open the repo in `browser_exec`, scroll to the heading (`scrollIntoView({block:'start',
behavior:'instant'})`, repeated after a short wait because late-loading content resets the position),
screenshot, confirm the target section is in the picture, and read the iframe
size via `document.querySelector('article.markdown-body iframe').offsetWidth/offsetHeight`. The
repo page can serve the previous render for a few seconds after push; reload the
`/blob/main/README.md` view if the old diagram shows.

"메인은 수정할 필요 없나?" asks two things: are the values right, and does the page still show what the
latest work or question was about. Check both before answering "없다". Matching models, links and caps
says nothing about a missing distinction, and the user then has to point it out.

"최종점검해줘" on the README/docs = a read-only check you do yourself (fable-bot is for
submit/deploy decisions), reported as 항목 | 결과 | 근거 plus a short 고칠 것 list (ask before fixing):
linked files exist; bot models match each profile `config.yaml`; flow rules match the live SOUL /
`01` §5 / `07`; `git grep` the public docs for stale current-state values; `gitleaks git` over full
history + `sync_skills.py --check`; style counts (`**`, `·`, `→`); GitHub rendering of tables and
the diagram via the browser.

"전체적으로도 한번 봐줘" on the repo = the same read-only pass over every tracked `.md` (script it
in `execute_code` over `git ls-files`), reported as 고칠 것 (위치 | 문제 | 고치는 방법) + 이상 없음
table, then ask before fixing. Beyond the README checks, look for:
- Relative markdown links that don't resolve, AND backtick mentions of local-only docs
  (`09_`…`13_`, `00_현황`, `변경이력`) used as a source — readers can't open them; add "(로컬 전용)"
  and point at the public D-row instead.
- Runbook steps built around a workaround for an upstream bug: `gh issue view <n> -R
  NousResearch/hermes-agent --json state,stateReason,comments` for every issue the docs cite, and
  re-check the live value the step tests (e.g. `grep -c osascript <gateway plist>`). Once the fix
  shipped, a "must be 0 / restore the old backup" step would revert the fix — flag it first, as ⚠️.
- Cross-bot claims gone stale after a model swap ("same family as helper-bot"), while the value
  itself (e.g. the hub summarizer model in its source/deploy yaml) may still be right — verify
  both against live config before calling it wrong.
- Historical rows (superseded D-rows, dated verification records naming an older model) are not
  stale; leave them.

Procedure per rewrite: `read_file` the whole README first (write_file refuses an overwrite it
hasn't fully seen) → write → render the mermaid (recipe in the system-map section) and inspect
with vision → staged-diff gate → commit with a plain Korean subject → push (the user approved
README iterations as one task; ask once at the start since the repo is PUBLIC) → verify with
`gh api repos/<o>/<r>/readme --jq .size` and `git log -1 origin/main` → show the PNG via `MEDIA:`.

## Filing upstream bug reports from ops findings

Keep drafts in `issue_drafts/` with: Hermes version + upstream commit (`hermes --version`),
OS, measured numbers, the code path read (file::function + the few lines), a suggested fix,
and Related links.

Before filing (or answering "does an update fix it?"), do both checks:
1. **Is it fixed upstream?** `git -C ~/.hermes/hermes-agent fetch -q --tags origin main`, then
   compare the exact function/template across the installed HEAD, the newest tag and
   `origin/main` (`git show <ref>:<path> | grep -n …`, `git log --oneline HEAD..origin/main -- <path>`).
   A changed file is not a fix — read what the commits touched.
2. **Is it already reported?** `gh search issues/prs` can return an empty list while matches
   exist, so never conclude "no duplicate" from it. Use `gh issue list` and `gh pr list` with
   `--repo NousResearch/hermes-agent --state all --search "<terms>"`, 3–4 keyword variants
   (symptom words, the function/i18n key names, "truncated"/"reason"), and open the hits'
   diffs (`gh pr diff <n>`) to see whether they cover our surface (e.g. a fix framed for one
   platform may patch the shared code path).
If an open PR covers it, don't file: record "track issue/PR #…" in the decision doc, and at most
offer a confirming comment that adds the platform/evidence the existing report lacks (public →
user's call). Cite related ones when you do file. Strip local `<!-- … -->` memo comments into a scratch
body file, then `gh issue create --title "[Bug]: …" --body-file …`, confirm with `gh issue view`,
and replace the draft's memo with the issue URL. Filing is the user's call.

Follow-up: comment notifications arrive by email ("you authored the thread"). Check with
`gh issue view <n> --comments` and `gh pr view <n> --json state,mergedAt`. When maintainers say
it is fixed on main, verify locally (`git merge-base --is-ancestor <sha> HEAD` → not yet →
update → re-measure). Then post one comment with before/after numbers, versions and thanks
that names the people who triaged, and close it as completed. To add something to your own
comment later, edit it (`gh api -X PATCH repos/<o>/<r>/issues/comments/<id> -F body=@file`)
instead of posting a second one, so nobody gets notified again.

## Including skills and SOUL.md

Include only self-authored ops skills — from `~/.hermes/skills/` AND each profile's
`profiles/<bot>/skills/` (filter out names in `.bundled_manifest` and hub-installed ones). Leave
out project-specific skills (they carry strategy) and bundled/hub skills (they update and a
copy goes stale).

The live copy is always `~/.hermes`: the agent keeps patching skills, so the repo holds a
snapshot produced by a sync script, never a symlink target. The script copies skills + SOUL.md,
redacts SOUL at copy time (`<@\d{17,20}>` → `<@USER_ID>`, other long IDs → `<ID>`, local
`original<TAB>replacement` list for usernames), then scans every copied file and exits 1 on any
hit. Gate every commit/push on the checker's real exit code (`python3 scripts/sync_skills.py
--check && git commit … && git push`); piping it through `| tail -1` first swallows exit 1 and
the push goes out with the hit. Keep personal deny-words and the redaction list in git-ignored local files — putting
account names into the tracked script as a deny-list publishes them. Warn in the README never to
copy the repo's SOUL back into a profile (placeholders break the mention). Test the checker by
dropping a file with a known deny-word and confirming exit 1.

Sync-script rules:
- Read every ADDED snapshot file in full AND every changed line of MODIFIED ones (`git diff -U0 -- skills
  souls scripts/hermes`) before committing. Bots append live project work to existing references too, and
  the gate only knows listed words, so strategy, measured results and closed approaches pass with 0 hits.
  Dense file: add it to `WITHHOLD`. A few phrases: add substitutions to `public_subs_local.txt`, re-sync,
  then grep the staged diff for the terms.
- Bots keep editing live skills while you work, so each re-sync can pull in text you have not read. After
  the last sync, compare it with the version you read (stage the read version, then `git diff -U0`) and
  commit only when the delta is exactly your own substitutions.
- `WITHHOLD` hides only the current tree. Older published versions stay in history, and the pointer line
  in that skill's SKILL.md still describes the content. Say so in the same report and offer the history
  check below.
- A combined shell command that names `leak_scan.sh` can be refused by the in-gateway restart guard. Run
  the other checks separately and let the pre-commit hook run the leak scan; read its pass line in the
  commit output.
- Validate every source path BEFORE deleting the snapshot dir. A script that `rmtree`s first and
  exits on the first missing source leaves the snapshot half-deleted and never reaches the PII
  check. A source that vanished is usually a skill the curator moved to `.archive/` — drop it
  from the list (and the README table) rather than pointing at the archive.
- Don't probe a repo script with `--help` to learn its flags: scripts that only test for one
  flag (`if "--check" not in argv: copy()`) treat any other argument as a full run. Read its
  argv handling first. A bare run is a WRITE, not a check. It re-snapshots, and every skill the
  bots edited since the last push shows up as a diff. When you only want to verify, run
  `--check` and never fall back to a bare run. If you did a bare run, either commit the result
  after the gate or restore it with `git checkout -- skills souls scripts/hermes`.
- Apply the same generalization (`redact_local.txt`, `public_subs_local.txt`, ID redaction) to
  EVERY copied text file: skills `.md`/`.py`, SOULs, scripts. The checker scans only deny-words,
  so a phrase listed as "generalize" but copied into a skill unredacted passes the gate and ships.
- Periodically scan the whole published tree, not just diffs:
  `git grep -IFf $T HEAD -- . ':!scripts/*_local.txt'` (literal patterns) plus regex passes for
  IDs, keys and `/Users/<name>`. Then classify each hit by printing masked context (pattern
  index + length, never the text). Expected false positives are the checker's own regexes
  (`/Users/[A-Za-z…]`), placeholders (`/Users/<user>`), and Windows wildcards (`/Users/*/AppData`).
- Snapshot ops scripts (cron watchers, hooks, their notify module) the same way as skills, into
  e.g. `scripts/hermes/`, passing them through the same ID redaction — notify modules hard-code
  user/channel IDs.
- When the gate flags a fake example ID or a deny-listed project word inside a live skill or a
  new doc line, reword the source (e.g. "19 repeated `1` digits", a generic noun) instead of
  allow-listing it.

## Checking published history ("이력도 확인해줘")

Read-only audit first; rewriting history is a separate approval.
1. List the file's published versions (`git log --format='%h %ad %s' --date=short -- <file>`, size per
   version) and read the last public version in full. Do not describe its risk from the first screen: the
   specific parts sit in later sections, and an early "only a few examples" then has to be corrected.
2. Scan every blob of every commit (`git rev-list --all` → `git ls-tree -r` → `git cat-file -p`, cached by
   blob) with three pattern groups: project names, domain vocabulary, results/technique words. Record the
   first and last commit per path and whether the hit is still public now.
3. Build the name list from live state: every board slug, project folder and project-specific skill name,
   including finished ones. A hand-typed list misses names, and "0건" is then false. Report which names
   the scan covered.
4. Print the context of each hit before counting it. Short words match inside ordinary text (`one-shot`,
   a Korean number + particle), so rerun with stricter patterns.
5. Measure what a rewrite touches: commits from the first bad version to HEAD, branches, tags, PRs, forks,
   old hashes cited in docs, and `gh api repos/<o>/<r>/traffic/clones` (your own verification clones are
   in that count). Read the project's deadline from its AGENTS.md to judge whether the leak still matters.
6. Report: which file and versions, what a knowledgeable reader could infer, one recommendation, what
   changes, and the limits (existing clones cannot be recalled; old commits stay reachable by hash until
   GitHub support purges them). Then ask for the force push explicitly.

### Rewriting it after approval (few files, history kept)

Prefer this over a squash when only some files leak: commit count, authors, dates and messages survive.
1. `git bundle create <backup>/before.bundle --all`, check `git bundle verify`'s exit code, `chmod 600`. The
   bundle holds the removed text, so tell the user never to publish it.
2. Work in a separate clone (`git clone --no-hardlinks`), never in `~/hermes-ops`: its git-ignored local docs
   and lists must not be touched. Use `-c core.quotepath=off`, or Korean paths come back escaped and never match.
3. Before writing the substitutions, search all history for every board/project name (step 3 above). A name
   found later sits in older commits and enlarges the rewrite the user approved; report the real count.
4. Script it with plumbing, oldest commit first (`rev-list --reverse --topo-order`): `read-tree` into a private
   `GIT_INDEX_FILE`, swap the withheld path's blob for the current stub, apply exact-phrase replacements to the
   other listed paths, `write-tree`, then rebuild the raw commit object changing only its `tree` and `parent`
   lines. Save the old→new hash map next to the backup, because local memos cite old hashes.
5. Delete the previous clone before a re-run and check the script's exit code before reading any result: a
   failed run leaves the old clone in place, and the checks then describe unmodified history.
6. Verify in the clone: paths that differ across all old→new pairs = the planned files only;
   `git log --format='%an|%ae|%aI|%cI|%B'` identical; names and domain words 0 in every commit; `git fsck` clean.
7. Push with `--force-with-lease=main:<old full sha>`. In `~/hermes-ops`, confirm a clean tree, then
   `git fetch && git reset --hard origin/main`.
8. Put the same phrases in `public_subs_local.txt` and all project names in `pii_local.txt`, or the next sync
   brings them back (live skills are unchanged). Prove the gate: a temporary file with one name must exit 1.
   Use full names, not short stems that match ordinary English words.
9. Re-scan an anonymous clone, then request an old commit URL. While it still returns 200, say so and give a
   paste-ready GitHub support request, marked optional (support may decline data that is not a credential).
10. In the report, say that only this repo changed and that other project names were text inside it. A bare list
    of names reads as if those projects were edited too.

## Updating the docs after an ops change

"웹페이지에 수정할 부분" / "깃허브 최신화 돼 있어?" means every published surface, not one:
- **GitHub**: each repo's ahead/behind count. An older local-only commit (e.g. a decision row committed days ago) may never have been pushed.
- **Notion**: the overview page and its child map page. Back up the live markdown, then grep it for current-state words: the header date line, guard modes, versions, gantt rows still `:active` after their dates, rows planned for a date that passed while the item was deferred, and the last decision row.
- **Hub web app**: `curl` each route, strip the HTML to text, and look for wrong rows (e.g. a dot-folder such as `profiles/.deleted` shown as a bot).

Present one table per surface (위치 | 지금 적힌 것 | 고칠 내용) before editing. Reschedule deferred gantt rows with `after <id>` dependencies instead of new dates. Ask for a push of a second repo separately when it wasn't in the approved scope.

"수정한거 전체적으로 다시 확인해줘" = re-verify every surface from live state in one or two batches, then
report one row per surface (대상 | 결과) plus a separate "새로 나온 것" table:
- Repos: `git fetch` + `status -sb` (ahead 0) for every repo pushed today, then `sync_skills.py
  --check` and the whole-tree scan above.
- Notion: GET both pages. Assert each new string is present and each retired string is gone.
  Check that gantt task ids are unique and that every `after <id>` refers to an existing id.
  Image and child_page counts must be unchanged.
- Hub: every route returns HTTP 200, the fixed row is gone, and the hub test suite passes.
- Installed plugins: sha256 of the installed file, compared with the pre-install backup (must
  differ); the mode files in `cache/guards/`; the guard log since the restart, with verdicts and
  modes counted.
- Gateway: PID, plus ERROR count since the restart minute. Also the status of every card
  touched today, and the newest metric output.
- Design-doc status lines, stale fleet counts, count basis of guard tables, decided-but-unbuilt
  items, plaintext `.env` sweep: see `operator-workflow.md` → Re-verifying published numbers and
  design docs.
- Cards and metrics move between turns. Re-read them in this pass instead of repeating the last
  report; a card may have blocked or finished meanwhile.

When asked "anything to update on GitHub?", check every repo touched in the session (`git status
--porcelain`, `git rev-list --left-right --count @{u}...HEAD`, no-remote repos noted as local
only), and grep the ops repo for the new feature names to see what is undocumented. Map each
change to its doc: structure/config → `01` (new numbered subsection + file map), procedures and
cron/hook checks → `03` runbook (R-section), new baselines → `04`, the choice and its rejected
alternatives → `05` D-row, local `변경이력`. Present that table, then sync → gate (exit 0) →
docs → gate again → commit + push. Check `gh repo view --json visibility` before writing and say
in the report when the repo is PUBLIC, since every new doc line ships.
When a planned component goes live (a cron registered, a gate passed), grep the published docs for
its "not yet" wording before writing the D-row (`git ls-files '*.md' | xargs grep -nE '활성화 전|등록은 0|
미보정|준비 중'`). A section header that still says "not active" contradicts the new D-row on the same
page. Keep code living outside any repo (e.g. `~/.hermes/evals/`) out of the push; name its backup
path in the report instead, because that path is its only rollback.

Bot SOUL.md edits: back up first; the write raises a desktop approval prompt that can time out
("silence is not consent" block) — don't retry on your own; retry only when the user asks to re-show
the prompt. No gateway restart: `agent/prompt_builder.py` `load_soul_md` reads SOUL from disk each time
a new session/worker builds its prompt (no cache); running sessions keep the old text. Then run
`scripts/sync_skills.py` so `souls/` follows, and commit through the leak hook.

Rewriting AI-sounding public docs ("AI티나는 글 사람이 쓴 것처럼"): measure tells per file first (`**` pairs, `·`,
`→`, long parentheticals, emoji), then split files across subagents with fixed style rules (bold only for
warnings/verdicts, `·` chains and prose arrows → verbs, split long brackets, keep 🧩/🔴🟡 when they are the
subject) and one hard gate: a fact-invariant checker against `git HEAD` (code spans, fenced blocks, number
multiset, links, heading count, table-row count must match; restore the file if it can't pass). Re-run the
checker yourself, word-diff a few rows, then commit through the leak hook — rewritten lines re-add
pre-existing card ids as "new" lines, so the hook may block; replace the id with a generic noun.

Commit messages for this public repo must read as human-written (user asked to rewrite the
AI-sounding ones): a short Korean subject (~40 chars, what changed, no D-numbers, no
parenthesised lists or `·` chains), plus at most 1–2 plain body lines with one real number if
useful. To fix already-pushed messages: bundle backup, `git filter-branch --msg-filter` keyed
on `$GIT_COMMIT` (keeps tree and author dates — check `HEAD^{tree}` unchanged), ask, then
`git push --force-with-lease=main:<old-sha>` and drop `refs/original`.

### Rewriting public docs so they read human-written ("AI 티나는 글 사람이 쓴 것처럼")

The user wants published prose to read like a Korean engineer wrote it, with facts untouched.
1. Commit any pending content edits first, so git HEAD is the fact baseline for the gate.
2. Measure the tells per tracked prose file (skip `skills/`, `souls/`, `scripts/` — snapshots are
   regenerated from live by the sync script, so rewriting them is undone next sync): `**` pairs,
   `·` count, `→` count, parentheticals ≥40 chars, emoji.
3. Style rules (keep the doc's 한다체): bold only for a real warning or the one key fact; `·`
   chains of 3+ become commas/와·과 or a short list (a single A·B pair is fine); `→` as sentence
   glue becomes a verb (arrows showing a measured value change in a table may stay); long
   parenthetical fact piles become their own short sentence; emoji in prose go, except when the
   emoji is the thing described (🧩 label, 🔴/🟡/🟢 severities); cut filler. Never touch code blocks,
   inline code, heading count, table rows, section numbers or `§`/D/R labels.
4. Parallelize: one subagent per large doc (small docs grouped), each told the rules, to edit in
   place without committing, and to loop `python3 <skill>/scripts/doc_invariants.py <repo> <files>`
   until every file prints OK (it compares code spans, numbers, links, headings and table rows
   against HEAD), else `git checkout -- <file>` and report why.
5. Re-run the invariants script yourself on all files, skim `git diff --stat` plus a few hunks per
   file for meaning changes the counts can't see, then the usual gate (hook + whole-tree scan),
   one commit with a plain Korean subject, push.
6. Already-pushed commit messages: see the paragraph above (rewrite only on request; force push).

Run the pre-push pattern scan (card ids `t_[0-9a-f]{8}`, `/Users/`, 17–20-digit IDs, key shapes,
every project/board name incl. ones never published before) on the **staged** diff
(`git diff --cached | grep '^+'`) after adding new files — a plain `git diff` misses untracked
docs, which are exactly the new design docs. Report hits per file before committing anything,
and make the scan the commit's gate: `! git diff --cached | grep -qE '<patterns>' && git commit …`.
The local deny/subs lists hold literal phrases, not regexes — gate on them with a pattern file:

```bash
T=$TMPDIR/pubpats.txt   # literal patterns: first field of each local list, escaped-\n tail dropped
{ cut -f1 scripts/public_subs_local.txt; grep -hv '^\s*#' scripts/pii_local.txt scripts/redact_local.txt | cut -f1; } \
  | grep -v '^\s*$' | sed 's/\\n.*//' > $T
git add <files>
! git diff --cached | grep '^+' | grep -qFf $T && git commit -q -m "<짧은 한국어>" && echo COMMITTED; rm -f $T
```

For already-made unpushed commits, scan `git diff origin/main..HEAD` the same way, plus a regex
pass for `/Users/`, key shapes and 17–20-digit IDs. Print only counts, never the matched lines
(they are the phrases being hidden). When the gate hits and you need to know which entry, loop
the patterns and print only metadata per hit (`len=${#pat}`, source file, first 2 chars). Then
reword the new line with a generic noun (e.g. "remote job status query" for a platform CLI
command, `\w+ kernels \w+` in a regex) rather than editing the list.
`grep -c … && git commit` commits anyway (`grep -c` exits 0 whenever it counts a hit). If a hit
reaches an unpushed commit, fix the line, `git commit --amend --no-edit`, and rescan `git show HEAD`.
A design/evidence doc whose numbers are tied to real cards and boards (dozens of card ids and
project names) is not worth redacting line by line: keep it local-only via `.gitignore` (same as
the changelog), publish its decisions through the decisions doc. A live-data check script that
hard-codes board names can ship once it discovers boards instead (`sorted(boards_dir.glob("*/kanban.db"))`,
skipping 0-byte DBs; `_archived/*` sits one level deeper and drops out) — rerun it and confirm
the board set and numbers are unchanged; otherwise `.gitignore` it. Replace the few remaining names in tracked docs with neutral
wording ("single project"), rerun the scan on the staged set (expect 0), and offer this
local-only route as the recommended option before redacting. Key-prefix prose ("tokens start
with `sk-ant-oat`") is not a leak — scan for prefix + ≥8 key characters, not the bare prefix.
