# Spec checks before handing a design card to the coder

A spec written from memory instead of from the code costs a full review round trip per
defect. Run these checks first.

## Contents

- Search the repo for an existing implementation
- Check the semantics of a geometric change
- Read the code before an operational instruction
- Search and lookup features: gate on what users actually type
- Copying a public notebook
- Latency, throughput and resource gates (live systems, dashboards, services)
- When the defect is in the spec
- Deploy and migration prep: gate on a run from an empty stack
- Database backup and other daily jobs: decide these in the card
- Premise details: borrowed components and reused label mappings
- Throwaway feasibility probe
- Rejected approaches and multi-view augmentations
- Cards that spend paid API credit
- Regression gates whose input cannot exist on the box
- Design-doc numbers and versioned snapshots
- Quoting pipeline durations

## Search the repo for an existing implementation
Before specifying an augmentation, loader trick or blend step, grep the repo for the
same idea (`grep -rn "flip\|mirror" src/`). An earlier phase may already hold the correct
version (e.g. a full L/R mirror that reverses the sagittal channels, not a W-flip of the
cor/ax slots alone). Point the spec at that file as the reference.

## Check the semantics of a geometric change
A partial transform that leaves one view of a multi-view study unchanged produces
inconsistent inputs, not an augmentation, and a failed arm then reads as "the idea does
not work". Spell out each view's transform and the position/encoding updates
(e.g. pos -> 1-pos) in the spec.

## Read the code before an operational instruction
Resume, restart, kill or swap instructions to a running chain depend on what the code
saves and re-seeds. Read the state-save and seeding lines before writing "resume from
epoch N" (see project-competition-lifecycle compute notes on resumed seed replicates).
The same holds for every endpoint, route or script path a criterion names: grep the router
(`@router.get("/healthz"` under a `/v1` prefix) and `curl` it once before writing it into the
card — a wrong path turns a passing smoke into a block.
Before writing "restart X" or "do not restart X", check how X actually runs now:
`lsof -t -iTCP:<port> -sTCP:LISTEN`, then `ps -o pid,ppid,lstart,command` for that pid AND its
parent, plus `ls` on the start script path. Writing a port's mode from memory ("`next dev`, reloads
itself" for a `next start` build) meant the approved change never reached that port and the
worker had to measure on a side port. Copy the exact launch command into the card; `npm exec`
needs `--` before the tool's own flags (`npm exec -- next start -H 127.0.0.1 -p 3000`), or npm
consumes `-H`/`-p`.

## Search and lookup features: gate on what users actually type
- Before calling a search change done (or briefing a final check), probe the live API with the
  obvious queries a visitor types: each category name and its common synonyms, each brand in
  local and Latin spelling, the common misspelling, and **brand + kind combined** ("<brand>
  <kind>", with and without the space). Gates that list only single tokens pass while the
  combined form — the most common real query — returns 0 rows or another brand.
- Put a holdout set in the card (10 or so queries written before the run, "do not change after
  results") next to the reported failure set, plus a regression set (model numbers, aliases,
  name queries) that must not move; the reviewer can then diff base vs head over all of them.
- Keep synonym and spelling tables as editable data (seed + settings/table), not code.
- Probe **name + document word** too ("<brand> <product> catalogue", "<model> manual", "<product> drawing"), on the product search and the document search separately: one can answer while the other returns 0. The low-risk fix is a second pass only when the first returns 0 (drop the document words, then the brand word), because every query that already had results keeps its order. Require the shown count and link to use the words actually searched, or the count differs from the page it opens.

## Copying a public notebook
Pin the scored version (page `Best Score ... V<n>`), not whatever `kernels pull` returns,
and diff the whole blend cell, not one visible constant.

## Latency, throughput and resource gates (live systems, dashboards, services)
Spec these from the system's own constants and noise, or the report comes back with
FAILs that are spec/measurement artifacts and need a review round to untangle.
- **Derive count gates from the throttle constants.** With a min refresh interval of 2 s, a
  5–6 s burst yields ~3 throttled refreshes plus one trailing coalesced refresh = 4; a "≤3"
  gate fails a correct implementation. Write the expected count as
  `ceil(burst_len / min_interval) + 1` and pin the burst length (the CLI producing it may be
  slower than the stated window).
- **"Spurious action" gates need a causal log, not timestamp proximity.** Comparing a page's
  refresh time to an event time recorded by a separate subscriber with a strict `event <= refresh`
  window miscounts when the two clocks differ by ~0.5 s. Have the client log the triggering
  event next to the action (`event-hit` → `refresh`) and judge "action without a preceding
  relevant trigger"; if timestamps must be compared, allow a stated tolerance (±50 ms) both ways.
- **Load-time regression gates: interleaved A/B, n ≥ 30, same path.** A sequential before/after
  of n=10 medians gave +18% (3.7 ms) that an alternating old/new run of n=30 showed to be noise
  (−2.7%). Run old and new images side by side and alternate requests; state the gate on that.
- **Resource gates must name the load and separate the component.** "CPU ≤ 1%" with 5 tabs
  refreshing on every event measures request handling, not the watcher. Specify: component
  alone (instrumented or profiled), idle, and under a stated load (tab count, events/min), each
  with its own bound. Record other workers/boards active during the window — another card's
  heartbeats can dominate the event stream.
- **Add a failure-injection recovery gate for every live consumer.** Happy-path latency gates
  pass a client that freezes forever after one failed fetch. Spec: a fake upstream that returns
  k× 5xx then 200; the visible client must return to a live/polling state within a stated time
  (e.g. ≤60 s) with retries ≥5 s apart and 0 requests while hidden; plus a producer-side test
  where a read fails once and the change still surfaces on the next tick with no new write.
  Require the repro to fail on the old code and pass on the new.
- **Measurement that needs synthetic kanban activity cannot run inside a worker**
  (see worker-limits-and-test-boards.md); put the reviewer-run step in the first body.

## UI-change cards on a project with a live dev/demo stack
A merged change does not appear on the running `next start` / demo build until that build is rebuilt and restarted. Users read the demo URL, so they report "nothing changed" after a run of approved cards. For cards that change visible pages:
- End the card with **"반영까지"**: rebuild from main HEAD, then restart only the process serving that port (record its pid before and after, and leave api, Docker and other ports alone). Warm the cache, re-run the demo `up.sh`, and add a completion criterion measured on the public URL with build hash = HEAD.
- Measure only after warming every page in the check set once (run the repo's own warm script, e.g. `deploy/warm.sh <web> <api>`). The first request after a hand-run rebuild/restart can serve the previous build's cached data (a full-set sweep read 29/658 on the first pass, 658/658 after).
- Before recommending a new runbook step ("add a warm-up to deploy"), grep the deploy scripts for it (`grep -n warm deploy/*.sh`). A recommendation for a step the deploy script already ran had to be retracted with `정정:`; the gap was only in hand-run restarts outside the script.
- When several worktree cards merge in parallel, keep them off the shared port. Add one refresh card after the merges instead.
- To answer "has the page changed?", compare the server start time (`ps -o lstart`) and `BUILD_ID` mtime against the merge times. Probe the live URL for one marker string per card, then split the answer into "live", "merged but not live" and "still in progress".

## Deploy and migration prep: gate on a run from an empty stack
Health checks on a freshly started stack plus a validation tool run against the already-loaded dev DB both pass while the real first step is impossible: no command could create the first admin under `FA_ENV=prod` (the only account command was dev-only), so the documented load, which logs in as an admin, could not start. For any card that prepares a deploy, migration or rehearsal:
- Add a criterion that starts from an **empty** stack (new compose project, empty volumes, prod env) and runs the documented sequence through the first step that needs credentials or seed data, with per-stage exit codes and row counts = seed. Read the loader's stage list before naming a stage range: "up to the stage before file uploads" was 0 stages because stage 0 *was* the file upload, and the corrected range then proved only the API stages.
- **For every stage, write down how it reaches each backend (admin API vs direct DB/object-store connection) and check that path exists in the target compose** (`grep -A3 ports` on prod + override, docs for tunnels). Stages that shell out to a server CLI from the operator's machine need DB/S3 addresses that a prod compose never publishes, so the rehearsal stops at step one while API-only stages pass. Preferred path: run those stages inside the deployed image — `docker compose <prefix> run --rm --no-deps -T -v <inputs>:/load:ro <api> <venv python> -m app.cli …` (no ports opened, code = deployed image, credentials stay in the compose env, same command for staging and prod). Spec two details with it: pass the compose subprocess an env stripped of the app's `FA_*`-style variables except the image tag, because compose interpolation (`${FA_DATABASE_URL}`) lets the operator's shell override `--env-file` and silently points the load at another DB; and test it by setting sentinel values in the shell. Rejected: publishing postgres/minio ports (opens the prod DB, host code drifts from the image); `exec` into the running api (multi-GB inputs must be copied in).
- **Give any loader that agents will run for > 10 min a host run lock** (`fcntl.flock` on a file in the output dir, `--apply` only, second run exits non-zero naming the holder) and tell the card to launch it once with `nohup … > log &` and poll the log. Agents hit their terminal timeout and relaunch in the background, and a loader without unique constraints then writes duplicate rows. A file lock covers one host only; say so in the runbook. Hand the lock fd to every server-CLI child (`subprocess.run(..., pass_fds=(fd,))`): otherwise killing the parent frees the lock while the child is still writing, and a second run overlaps it. Make tests that call the loader's `main()` with `--apply` use a tmp `--out-dir`, or the suite grabs (and fails on) the real lock while an operator run holds it.
- **Before a card reuses a test stack, check which image each service runs now and where its credentials live.** A final check's rollback sequence can leave the stack on an older image that lacks the command the card needs, and credential files kept in the 24-h-pruned scratch dir vanish, locking you out of that DB. Name the image tag in the card and keep rehearsal credentials in a git-ignored 0600 path outside scratch.
- Grep the CLI/docs for how every credential the runbook consumes (`*_ADMIN_*`, API keys) is first created in that env; a missing bootstrap is a 🔴 before rehearsal, not a rehearsal finding.
- Bootstrap pattern that passed design: a one-shot command that works in every env only while zero admin rows exist (disabled included), writes credentials only to a new 0600 file (refuse if it exists) or to stdout for a host-side redirect via `docker compose exec -T` (not container logs), writes one audit row, and offers a human mode (forced password change + TOTP enrolment at first login) and an automation mode (TOTP pre-enrolled). Rejected: allowing the dev-account command in staging (dev accounts leak into prod), env-var auto-creation at boot (password lives in config).

## Database backup and other daily jobs: decide these in the card
A design line such as "dump nightly, encrypt, keep 30 days" leaves the failure paths to the coder. Fix them in the spec:
- **Dump client major version = server major version.** A newer `pg_dump -Fc` can write a format the server's own `pg_restore` cannot read, and distro default packages are often newer. Gate on a restore with the server image's `pg_restore`, comparing row counts and content hashes, not on "the dump file exists".
- **Encryption tool version ≥ the version the key holder will install.** Newer key generators can emit key types that an older packaged binary rejects, so every run fails after a person makes the real key.
- Pipe dump → encrypt → upload and check both exit codes. No plaintext on disk, no password in arguments or logs, a private bucket whose name must differ from the public one, and an anonymous download that returns 403/404.
- **Read the scheduler's retry rule first.** A loop that retries a failed daily job on the next tick runs the dump every second. Specify the retry interval, the attempts per day, one alert per day, and what happens when the worker restarts after today's run.
- Delete old copies only after the new one is verified, keep a minimum count, and match only the job's own key pattern.
- A missing key or alert address must be loud in production. Tell the user plainly that the job does nothing until those are set.
- Backups keep personal data after the live rows are erased. Put the retention period against the privacy notice as a question for the owner.

## Display rules (labels, grouping, layout CSS): simulate on the full data before the card
A rendering rule written from one or two examples is the most common source of spec-caused review rounds: each naming/grouping rule passed its example and failed on another brand, and a "참고" CSS snippet broke table scroll and touch size. Worked example and the shape that finally passed: website-content-inventory `references/public-ui-copy-and-usability.md` ("자료" cell section).
- Before issuing, run the rule in Python over a full API snapshot and print the outcome distribution (suffixed names, opaque tokens, generic names, duplicates per cell, cells per brand the rule leaves unchanged), and look at the densest cell.
- The same applies to **sentence templates that join stored fields**: print the finished sentence for every row before issuing. A field often already contains the name the template prepends ("X: X compact clutches…"), which reads as a duplicate on every page.
- **Print what the rule leaves out, grouped by pattern with counts, not only what it changes.** A rule built from the examples in front of you misses the neighbouring shapes: "show the unit when the value is only digits and signs" skipped `9.0（11.0)` and `777 x 10⁻⁷`, and attached a unit that was really part of the item name. Reading the leftover groups before issuing puts them in one card instead of a second one that delays the deploy.
- Gate on the user-visible goal over all cells (e.g. opaque file codes in visible names = 0), not one regex that another brand's codes slip past.
- CSS given as reference is still spec: gate its layout side effects in the same card (A/B vs old CSS on the same data).
- When the user's goal is intuitive/clear, an unreadable but rule-compliant result is a spec defect: approve the faithful execution and open the corrected-rule card in the same turn.

## Quote sources whole in cards
Quote a source sentence (footnote, notice, table cell) in full, never up to the part you need. A footnote quoted up to 「…相当」 dropped 「になります。」, so the mechanical check passed against the truncated string and failed against the original; the next card had to add a glossary line and re-check the row.

## When the defect is in the spec
Say so in the request-changes reason ("defect in the spec reviewer wrote; coder
implemented it as specified") and still count the round. If the fix lands before the
affected arm trains, record it as a pre-registration amendment, not a post-hoc change.

## Premise details: borrowed components and reused label mappings

Part of "pre-verify the premise before assigning" (SKILL.md, Writing cards).

  Before a card names a third-party download as the source of specific files ("take X from
  the release zip"), fetch it and list it (`unzip -l`, `tar tzf`, `npm pack <pkg>@<ver>`) and
  pin the archive sha256 plus the exact inner paths in the card. Release zips, npm packages
  and repo trees of the same version often ship different file sets (a font's dynamic
  subset existed only in the npm package), and a card pointing at a missing path costs the
  worker a block.

  For a component borrowed from someone else's code, the premise includes which branch
  actually runs with the mounted assets (manifest fields, Dataset version), not what
  its variable names suggest (recipe: the deadline-reader notes in the
  project-competition-lifecycle skill's public-notebooks reference). When the worker
  finds such a premise wrong, own it as a spec error in your review comment and approve
  the faithful execution.
  For a spec that reuses a label mapping on a new release of the same source ("only swap
  the column prefix", e.g. a later study visit), print each mapped column's distinct
  values in both releases before writing the card. A release can store a coarser value
  domain: integer grades with no 2.1/2.2 subgrades sent every grade 2 to the lower soft
  value, so the same lesion got 1.0 in one release and 0.6 in the other, and the
  experiment changed two variables at once. Put the fix in the card: a conditional mean
  computed in code from the finer release (asserted, not hard-coded), negative or
  unknown codes → NaN, and a check on the shared subjects that the soft means match and
  the binarised positive rate is unchanged. A shifted mean is a value-domain question
  before it is a cohort question; do not explain it by cohort or reader composition
  until both domains have been compared.

## Throwaway feasibility probe

- **Run the card's stage-0 positive control yourself before issuing it when it takes minutes.** Evaluate the starting artifact with the exact construction the card prescribes, and print every metric the gates use, not only the one the control names. A control the coder can run in 30 s exposed two spec defects at once: a tolerance set without measuring the precision ladder, and a gate metric that the stage's model leaves undefined. Each cost a block-and-unblock round. Fix a tolerance only after printing the convergence ladder that justifies it.

- **For a small, well-defined rule, run a throwaway feasibility probe in your own scratch first**
  (a wrapper around the live artifact, never a repo edit) and set the card's thresholds below the
  probe's result on a DIFFERENT seeded seed list, reporting zero intersection. The probe also
  catches constants taken from memory (domain constants were wrong until checked against the
  source module). Name the probe file in the card as the reference implementation, and forbid
  importing it from the deliverable.

## Rejected approaches and multi-view augmentations

- **List already-rejected approaches by name** with a pointer to where they were rejected,
  so the worker doesn't re-propose them. Do the same search for your own design before
  writing it: grep the phase docs, data dirs AND `src/` for the same component (labeller, mapping,
  loss, augmentation/transform). A design that silently repeats a failed phase costs a full
  checker round, and the checker will flag it as 🔴. When an earlier implementation exists,
  cite it in the card as the reference instead of re-deriving the definition from memory.
  For a geometric augmentation on a multi-view input (several planes/series of one study
  fused by one model), define it so every view describes the same transformed object: a
  left/right mirror flips the in-plane width axis of the planes that show L/R, AND reverses
  slice order (channel order + position = 1 − pos) of the plane whose slice axis is L/R.
  Flipping only some views feeds the model contradictory views, so a FAIL would wrongly
  reject the augmentation itself. Anatomical label names (medial/lateral) do not swap under
  a mirror.

## Cards that spend paid API credit

- **A card that spends the user's paid API credit** (LLM labelling, hosted inference) gets a
  usage-based pilot gate with an extrapolated full-run cost cap, a cumulative cap checked before
  every batch, a pinned model id (stop if missing, never substitute), and a key-hygiene clause:
  the user stores the key in a 600 file himself; you check only mode, line count and prefix,
  never print it; the worker greps outputs and logs for the key prefix = 0 at the end.
  Recipe details: project-competition-lifecycle, plateau-levers reference, label section.
  Make the first API step a **single synchronous request with byte-identical params** (HTTP 200,
  `stop_reason` not `max_tokens`, the forced output block present, every field in-enum) before any
  batch. Params the API rejects fail every item of a batch: two 50-item pilots were lost this way,
  each costing a batch wait plus a review round (errored items are not billed). Let the worker drop a
  parameter the API names as unsupported/deprecated (max 2, documented and committed before any
  result) instead of blocking each time; repeated blocks send the card to triage. Known Anthropic
  quirks (10/2026): Opus 5.5 rejects `tool_choice` type `tool`/`any` (use `auto` + schema) and
  rejects `temperature`; a key not scoped to a workspace gets HTTP 400 without an
  `anthropic-workspace-id` header, so have the user create a workspace key with a spend cap.

## Regression gates whose input cannot exist on the box

- **Before writing a regression gate, confirm that its input can legally exist on the machine that runs it.** "Rebuild 5 competition studies with the new builder and compare to the old cache" cannot run on a box where the project rules forbid raw competition data. Gate instead on the builder's source md5 matching the commit that built the old cache, a build-twice determinism check, and recorded library versions.

## Design-doc numbers and versioned snapshots

- **Recompute every completion-criterion denominator from the current pipeline outputs before the measuring phase starts** (counts like "hosted files 2,018", "APEX 114 models", "all 514 pages linked"). Design-time survey numbers drift once extraction runs; a criterion measured against a stale denominator reads as a miss or gets fixed after results, which moves the comparison. Keep an audit script that diffs doc numbers against outputs and close its "다름" rows (or relabel them as survey-time values) before declaring data "accurate".
- **After bumping a design doc's version, never refresh the previous snapshot by copying the current file over it** (`cp DESIGN.md DESIGN_v1.4.md` once the header reads v1.5 erased the frozen v1.4). Check the snapshot's header line first; if overwritten, restore with `git checkout -- <snapshot>` and confirm its first line.

## Quoting pipeline durations

- **Quote pipeline durations from the previous run's artifacts, not from impression.** Before
  telling the user how long a design→build→gates→review cycle takes, list the prior card's output
  dir by mtime (`ls -lT -tr`) and split wall time into first build, rejection rounds, and the final
  gate run. A guessed "10-12h" was really ~1h of gates plus ~2.5h of rework — and the rework,
  not the verification, is what a reusable/generalised tool removes. For a generalisation card,
  make byte-identical reproduction of the old artifact (md5) plus the old gate numbers the
  completion criteria, and keep the original scripts untouched as the reference.
- **Estimating upcoming cards/phases ("작업예상시간")**: take each finished card's wall time from
  the board DB — `min(started_at)` → `max(ended_at)` over its `task_runs` (includes review rounds;
  also print coder vs reviewer run sums) — and bucket by card size (small follow-up vs large build).
  Quote the bucket range and median for a card of the same size; for phases with no comparable
  finished card (first web/admin build), give cards × large-card range as [추정], say serial vs
  parallel, exclude user-decision waits explicitly, name the card after which you will re-estimate,
  and write "모름" for phases gated on external parties (servers, DNS, company input). If the
  expected finish falls in quiet hours, say the report comes in the morning.
