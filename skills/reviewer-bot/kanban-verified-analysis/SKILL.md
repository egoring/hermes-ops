---
name: kanban-verified-analysis
description: "Use when running or reviewing kanban cards via worker bots."
version: 1.0.0
metadata:
  hermes:
    tags: [kanban, multi-agent, verification, statistics, orchestration, analysis]
---

# Kanban Verified Analysis

Orchestrating analysis/optimization work across a `hermes kanban` board where an
orchestrator profile writes cards and a worker profile executes them. Covers role
discipline, verifying worker claims, statistical rigor, and board pitfalls.

## Role discipline

Orchestrator = analysis, design, verification, writing cards. Worker = ALL
implementation, file edits, and mechanical trial-and-error (including API endpoint
probing and scripted searches).

**Never edit files directly as the orchestrator** — not even a one-line revert or a
`cp` to restore a backup. Put it in a card. Probing endpoints with a script is also
worker work. If you already did exploratory work, don't discard it: hand the findings
to the worker in a card comment so failures aren't repeated.

## Verify every worker report against raw data

Worker summaries are self-reports, not facts. Before relaying any result, re-derive
the headline numbers yourself from the raw artifacts (pkl/JSON/bench output the worker
produced), and check file state with `ls`/`diff`/`md5`.

Real failures this caught:
- "deleted file X" — file was still present, overwritten with the original instead
- a hard pass/fail gate silently skipped on the second dataset
- a claimed "no effect" that was actually "effect present, outcomes unchanged"

Report results in your own voice with your own numbers. Never relay worker text verbatim.

When you list what a card will do (its to-do items, its scope), read the card body and its added comments first. Filling an item from memory or inference ("item 4 is probably the follow-up of 1–3") produces a wrong list that later needs a `정정:`; if you have not read it, say "not yet checked" instead of guessing.

Reviewing an implementation card (aggregator/kernel): also run the lenses in `references/implementation-review-lenses.md` (wrong-default path of a generalised parameter, old-vs-new output via a $TMPDIR worktree, kernel time-guard arithmetic, committed outputs that must re-run, verifying an A/B verdict via the discordant tasks, comment-only when a review worker is running, pre-registering the outcome at the rejection cap, pre-measuring while a review is pending).

A remote job's status label is not a cause. the remote platform shows ERROR for any non-zero exit, including
a guard you designed (skip-rate abort, time-guard exit). Before you report "crashed" or pick a
fix, download the output (`<platform-cli> jobs output <slug> -p <scratch>`) and read the last log
lines and the result json's `stage` field.

A survey or scrape report must give per-item success counts, not "read all N". Open the saved
per-item json and count error entries (e.g. browser `{"err": ...}`) before trusting a "covered
every item ≥ X" claim: a page set reported as fully read had 169 of 278 failed loads, and the
re-read found a missing target.

When a reported hash differs from yours, check the algorithm before calling it a change: a
worker's `shasum` (SHA-1 default) vs your `shasum -a 256` gives different prefixes for the
same unchanged file.

### Grep every quoted literal in the raw source before accepting the narrative on top of it

Re-deriving aggregate numbers is not enough. A report will also quote *specific artifacts* —
an action dict, a log line, a config value — as the evidence for its causal story, and those
are quoted, not computed, so no statistical check touches them. One report attributed a loss
cluster to a particular order at a particular step; searching that step across every game in
the cluster returned **0 occurrences** of the quoted order and a completely different pair of
orders in all of them.

So: for any claim of the form "at step/line X the system did Y", pull X out of the raw data
yourself and confirm Y is literally there. Require reports to cite the source location for
every quoted artifact so this check is cheap. A fabricated literal invalidates the entire
causal section built on it while leaving the surrounding aggregates correct — which is exactly
why it survives a numbers-only review.

## Sample size and statistics

**Never judge on small n.** In one project the identical code gave: n=5 → -1565,
n=20 → +2943, n=50 → -259 — the sign flipped twice. Check effect size against spread:
if per-seed sd is ~15% of the mean and the effect is ~1%, small samples are pure noise.

- Use n≥50 for benchmark judgments; measure and record per-run cost to justify it.
- Compare **paired** (same seed both arms); unpaired comparisons drown in between-seed variance.
- Report bootstrap CI and P(Δ>0), not just the mean. **A CI containing 0 means "not significant"
  even when the mean is positive** — say so explicitly.
- Make completion criteria **hard on regression, soft on improvement**. Gating on "mean must
  improve" fails genuinely good changes when effect < noise.
- A hard gate is empirical and **dataset-dependent**: re-measure it on every new dataset.
  "Same logic, so the earlier result carries over" is invalid.
- **Measure a new judge metric's same-config seed spread before comparing candidates on
  it.** An external judge can be far more seed-sensitive than the in-domain metric (seed sd
  0.009 vs ≤ 0.002 for the same models), so single-seed candidate comparisons on it measure
  seed noise. Check the spread on runs you already have (re-trains of one config), then
  compare k-seed means with SE = √(sd_a²/k + sd_b²/k).
- **A combination you find by re-analysing the eval data is a hypothesis, not a result.** Report it as "post hoc". Then validate it in a pre-registered card: fresh rows, the threshold copied unchanged, and perturbation families the discovery set did not use, with recall reported per family. Before the run, ask which family each stage is structurally blind to. A two-stage grader scored 10/10 on its discovery set and 0.57 on fresh data. Its numbers-only first stage never forwarded swapped names or dates to the stage that could catch them.
- **Price an efficiency gate over every call in the pipeline, and do it when you write the rule.** An adoption rule that counts only the answer step's context tokens and one stage's p50 delay lets an LLM reranker "save 30%" while the rerank call itself quadruples cost and pushes end-to-end p50 from 4.4 s to 8.1 s. Write the gate as total tokens per request (all auxiliary calls included) plus user-visible end-to-end latency (p50 and p95, and the share over the product's timeout). Write comparison branches as "correct ≥ baseline", not "correct the same". A literal "same" rejects candidates that win on both axes.
- **Never overturn a pre-registered verdict with a metric you thought of after seeing the result.** If the rule passes a candidate you dislike, approve the verdict as "adoption candidate". Put the missing metric in a separate decision table marked "rule limitation, not used in the verdict", and hand the on/off choice to the user with your advisory. Rejecting it on the new metric is the same goalpost-moving you forbid workers. A dispatched review that bounces you for it is right; retract your opinion on the card and say so to the user.
- **Price an ensemble gain against the deployed configuration, not against one model.** A
  gain measured as "single model → k-seed average" is mostly the generic averaging effect,
  which a deployed k-fold average already holds (single fold → 5-fold +0.026; adding seeds
  on top +0.000). Before training extra members, run the cheap inference-only gate: Δ of
  (deployed set + the members you already have) vs the deployed set, with a paired CI. It
  costs minutes and can save a whole training queue.

## Review a triage tool by walking the operator's documented procedure

A tool's output is safe only if the procedure people follow actually reaches every risky row. When a tool sorts items into labels such as "needs review / passed / not checked", read the runbook (OPS) line that tells the operator what to read. Then trace each label through that line. One chat-session approval accepted scoring failures because they were "visible as 미검사". The runbook said "read only 검토 필요", so those rows were never read, and 2 of the 3 were real positives (recall 37/37 → 35/37). The dispatched review caught it.

Fix pattern:
- Route every failure mode (parse error, timeout) into the label humans must read.
- State in the runbook that "not checked" ≠ pass.
- Make the tool exit non-zero while unchecked rows remain.

## A missed criterion caused by your own spec is not a rejection

When an implementation misses a completion criterion only because two criteria in YOUR
spec cannot both hold (e.g. a minimum success count and a per-item cap that excludes the
items needed to reach it), do not `request-changes`: the worker cannot fix a contradiction.
Verify the failures are all of the conflicting kind, approve, say in the review that the
spec was wrong, and hand the user the choice (accept the miss / relax one criterion) with
the cost of each. Record the user's choice as `사용자 결정(override)` on the card and in the
work log.

The same applies to a size or count target that the spec's own "keep verbatim" clauses make
unreachable. Before you write a numeric shrink target for a document (bytes, lines), add up the
sections the spec forbids rewriting and set the target above that floor. A cleanup card once
missed 13.5 kB only because the verbatim-protected rules alone came to about 11.5 kB.

**Never fix your own wrong threshold inside the review.** When a miss shows your number was
wrong (e.g. a 2 s latency gate against a worker that polls every 5 s, while the design's own
criterion is 60 s), writing "spec error → ≤10 s" into the round-1 review and approving on it
is loosening a criterion after seeing the result, even with a good reason. Approve the
implementation if nothing else is wrong, record the criterion as **unmet against the original
number**, quote the measured values and the design-level limit, and hand the user
"accept as override / fix (with its cost)". If you already relaxed it, say so to the user with
a leading `정정:` and comment the correction on the card. A "design judgment" comment you post
as spec author while the card waits for review, rewriting an expected value after the worker
reported the conflict, is the same loosening (a final check graded it "결과 보고 완화"). When your
spec contradicts itself, tell the user in that reply which criterion changed from what to what,
and record it in the decisions log and the card doc in the same turn, not later. Before writing any timing gate,
read the mechanism's period (poll interval, cron, TTL) so the number is reachable at all. The
same reachability check applies to coverage and tolerance gates: a "≥90% of the work matched"
gate must exclude parts the method structurally cannot match (e.g. a half that is not a mirror
of the analysed half), and a tolerance must exceed the measurement's own noise at the settings
the card prescribes (a 1-shot estimate cannot meet a tolerance a 64-shot run barely meets).

## Before a gated card starts, fold the final-check findings into the spec

When the user says "start after the final check", read the check's 🟡 items for ones that
would make the first run fail outright (missing env var, wrong input format) or make a
completion number meaningless (a guard that cannot see the data's id format). Reproduce
each in a minute yourself, post them as one superseding spec comment, then unblock. Starting
unchanged on "no 🔴" just spends a worker round discovering the same defects.

When the user overrides and wants the run to start before the check returns, do not hold
the whole card: verify the leak/validity risk of the FIRST stage yourself, record
`사용자 결정(override)` on both cards, unblock, and tell the checker its 🔴 will be folded in
before the next expensive stage. Then post the 🔴 as added pre-registered gates (existing
constants unchanged) on the card before that stage starts, and put the earliest one at the
first cheap checkpoint (e.g. fold 0) so a failing design stops before the long run.

## Answering "didn't we decide X earlier?"

Look it up before agreeing or denying: query the profile's `state.db` messages table for the
keyword in this session (`sqlite3 state.db "select id, substr(content,1,500) from messages
where session_id='<id>' and content like '%<kw>%'"`). Quote what was actually said, say
plainly if no such decision exists, and ask whether it was made elsewhere.

## Stop the review loop once the numeric core is reproduced and the conclusion is stable

Reviewing finds defects indefinitely — prose that contradicts its own table, a range quoted
with one endpoint wrong, a section that ignores a dimension the card asked for. Each round
costs a full worker cycle. An analysis card can run four rounds where every round after the
first finds only wording defects, every headline number is independently reproduced, and the
top-level conclusion never moves.

Apply a termination test at the end of each round:

1. Has the **numeric core** been independently reproduced (your own harness, not the worker's
   script, on a sample that does not overlap theirs)?
2. Would fixing the remaining defects **change the decision** this card feeds?

If (1) is yes and (2) is no, stop reviewing. Send the residual defects as a single
non-blocking correction comment, and move the track to an execution card. Findings that only
reinforce the existing conclusion — a second event also landing outside the window you were
testing — are the clearest signal that further rounds are buying nothing.

The deeper reason: for an analysis card the deliverable is a **decision**, not a publishable
document. Defect-free prose earns nothing on its own. Where the finding is genuinely uncertain,
the settling evidence is a controlled A/B, not another pass over the write-up — so a round
that cannot change the A/B you would run next is a round that should not happen.

Corollary for your own reviews: when a later round exposes something an earlier round waved
through, record that in the feedback. "I passed this without checking" keeps the defect count
honest and stops the loop being read as the worker alone degrading.

## Verifying an implementation chain before calling it complete

Approved cards add up to a working system only if the path the user will demo actually uses them. Run this pass yourself before the final report, in a scratch copy that includes the raw data and never in the project:

1. Run the project's check suite once. Then re-run every scenario from reset **twice** with your own harness, not the worker's verify script. Dump state with wall-clock columns excluded, and compare the sha of run 1 vs run 2.
2. Replay: load only the event log into a fresh DB, rebuild, and compare the state to the original.
3. Audit invariants with grep and with a query over the event logs: who emits the decision events (actor/channel), where the guarded states are written, and whether any result is dated before its cause. Date reversals pass every replay and determinism check, so they need their own query.
4. Feed every mock or user-facing input file (replies, corrections, votes) into the **standard** scenario DBs through the real CLI on copies. Then count each event type per run. A file can pass its own checker while being bound to state that only the checker creates, such as a plan version that exists only in the checker's flow. In that case the demo never shows the behaviour the user asked for, and no unit test notices.
5. Report a check → measured result table, plus every gap as 🔴/🟡, with the fix card already linked ahead of the remaining chain.

Treat a dispatched review's "approved, but checklist item N unmet" as **not done**. Route it to a decision or a fix card before anything downstream runs. When a review hands something to the user as "user decision", check whether it is really a defect (a data error, causal order, a value that contradicts the design spec). Reclassify defects as fixes, and only bring real trade-offs to the user.

## Correlation is not an intervention (the main failure mode)

Four consecutive targets failed because a strong *observed* difference was treated as a
cause. Before committing to a target, ask: **is this variable something we control, and does
changing it actually change the outcome?**

Examples of the trap:
- 37.5pp win-rate gap between "collides" and "doesn't collide" groups → sweeping the timing
  changed **zero** outcomes. The collision marked already-losing games; it didn't cause them.
- r=+0.67 between an environment feature and a top player's configuration → copying the
  configuration produced **negative** results, because the top bot was a live engine that
  also adapted everything downstream. Changing one constant gives you the cost without the benefit.
- A 45x behavioural difference vs top-ranked players that was **not intervenable** at all
  without rewriting the whole agent.

When the gap is large but you cannot intervene, say so and drop it. Don't build a card.

### Hold your own hypotheses to the worker-report standard

The verification discipline above is aimed at worker output, which creates a blind spot: the
orchestrator's own hypotheses get written straight into cards without the same raw-data check.
They fail at least as often. In one session four orchestrator hypotheses were falsified by the
cards sent to test them — a suspected wiring bug (every one of 11 state fields matched), a
selective-intervention scheme (predicted +6,369, delivered −2,092), a subsystem judged harmful
from a subgroup split (all 11 variants beat the baseline under control), and a narrow-loss
cluster judged fixable (the opponents were clones of our own build).

The shared mechanism is reading a pattern off **partial data** — one window, one subgroup, one
file — and generalising it to the whole system. Before spending a card on your own theory,
state what would falsify it and check that cheaply against the full data you already hold. A
card is the expensive way to discover you were looking at a slice.

A large disagreement with the incumbent on unlabeled data is itself the cheap falsification
check, and it must gate spend. A new pseudo-label source whose prevalence was a third of the
incumbent's on key targets (e.g. 20% vs 60%) and whose binary agreement was 0.83 (incumbent
sources agreed 0.95 with each other) went on to lose −0.107 macro AUC on the gold set after
$55 of labelling. The cause was a definition choice in the prompt (strict severity thresholds
mapped borderline findings to the same score as clean negatives, erasing rank information for
an AUC metric). Before a full run, pilot ~100 items and stop if prevalence or agreement is far
from the incumbent without an independent reason to believe the incumbent is wrong; for AUC
targets, never collapse graded evidence (mild/small/low-grade) into the clean-negative bucket.

Bulk LLM labelling (pilot gate, session-length limits against compaction drift, blind
relabels, drift detection by position, one-shot gold evaluation) is covered in
`references/llm-labelling-workers.md`.

- references/web-perf-probes.md — read when a design needs Lighthouse/font-weight numbers for unbuilt variants or the dev stack is down.
- references/web-research-cards.md — read before writing or reviewing a card where a worker finds facts on the web that will be written into a product, and the apply card that writes the confirmed rows (partition table, full-set visibility sweep, challenging "target unknown"/"already same" buckets), plus the follow-up glossary and no-page document display cards.
- references/board-recovery.md — read when a chat turn died with an error and the user asks to continue, when the host slept/shut down mid-run (including a remote GPU job whose wake fired late, or whose resume lost its watcher), a `crashed` notification arrives (it can be the late notice of a run already retried), the user says a completion notification never arrived, or a worker left temp files it could not delete.
- references/migration-rehearsal-cards.md — read before writing or reviewing an empty-stack full-load rehearsal card or its fix-and-re-rehearse follow-up, and before cleaning up test stacks and rehearsal worktrees afterwards (approval-gated deletes need a present user).

A note you already hold that flags a signal as suspect (e.g. "this status can be a false
positive") is a mandatory check before building a diagnosis on that signal — skipping it is
how a headline cause ends up refuted by the consultant instead of by you.

This matters for reporting too: name your own overturned calls as explicitly as the worker's.
A verification log that only ever catches the worker is not measuring itself.

- references/probe-and-gate-design.md — open it and check every gate line of the card against it before `create` (knowing a rule is not applying it: a card that gated a sweep's identity check on the swept quantity blocked its worker although the rule was already here). Covers cards that compare solutions (align exact symmetries first), sets a target against a public value under a stricter margin, runs a count test (write Y_crit and power), closes a path on a lower bound (candidate-set scope, lazy real-pricing loop), gates arms on a pipeline-dependent quantity (use same-builder official cost, not a per-unit constant), resumes a blocked card under a changed purpose, gates a stochastic sweep on an identity check (never on the swept quantity), sets a tolerance for reproducing a published component (gate on argmax/Δp at the precision used, not raw features), sizes a zero-error spot check that licenses a bulk change (1 − 0.05^(1/n)), registers a mutation-based manipulation check (show the mutant changes the value on some input first; equivalent mutants make a correct model "unverified"), designs a continuation/homotopy probe (freeze the shrunk part, pin both ends), compares methods (equal total budget, do-nothing baseline before "failed to absorb"), re-measures a worker's number in a persistent shell (subshell for env scripts), cites scratch files/tools, searches rewrite sites in an already-optimised artifact (count them statically first), reimplements a public stepwise chain from write-ups (per-step Δ table, "description missing" as a valid outcome), proposes an automated rewrite search (rediscovery control, only a family a hand edit proved), or proposes a from-scratch redesign (benchmark independent attempts first; prove a public source bundle is the incumbent's real ancestor before reading it), gates a module-by-module build (price forward + the cleanup it forces, two-line ledger vs the global margin; meter executed cost per shot), or writes a multi-criterion verdict (name every combination, e.g. "functional pass, cost fail").

## Writing cards

- Front-load facts you already verified, with the exact numbers, so the worker doesn't redo them.
- List **already-rejected approaches with reasons** so they aren't re-proposed.
- Name exact file paths / line numbers / constants for the intervention point.
- Give expected reproduction values; state that a mismatch means the implementation is wrong.
- State explicitly that **a negative result is a valid conclusion** and that criteria must not
  be loosened to pass. Without this the worker invents an improvement.
- Add a **pre-flight gate** when the measurement setup might be invalid (e.g. "if the sample's
  feature distribution doesn't match production, stop and report before sweeping"). This gate
  correctly halted a run that would otherwise have produced meaningless numbers.
- Forbid editing originals; require new files. Require `ls`/`diff` output as evidence in reports.
- **Before writing a gate that forbids or requires specific visible text or values, grep the project's decision log for earlier user decisions on the same element.** A gate like "phrase X = 0" that contradicts a recorded decision ("keep the X placeholder") forces the worker to silently pick one side, and the review then hands the user a conflict you created. Cite the decision in the gate or ask the user to revise it first.
- **Give every arm of an A/B its own positive control.** A treatment that removes something
  (an isolation flag, a feature, a dependency source) can also remove what the measurement
  needs to run: one "no inherited packages" arm had no test runner, so it failed 47/47 and the
  pre-registered "≥90% flip to FAIL" passed while proving nothing. Require that a known-good
  item still passes in the treatment arm; if it does not, the arm is invalid, not a result.
- **When a pre-registered headline count compares against a comparator you built (a custom
  env, a tuned baseline), require its composition in every report**: how many of the count
  come from items where the comparator deviated from default by design. Otherwise the headline
  clears its threshold by construction, and a reader takes it for the effect.

### Second-opinion consult cards (another model checks your judgement)

Pick the verification tier by stakes; this user watches token cost and pushes back on any
extra model stage that lacks evidence it catches something the cheaper tier misses:

1. **Every report (no extra model):** attach the query/script behind each number so checking
   it is a re-run, not an LLM pass, and falsify the 1–2 load-bearing claims yourself first
   ("if this were wrong, the data would show X" → look → absent). Most of a full consult's
   time goes into re-deriving numbers that a shipped query would have settled.
2. **Important design decision (narrow consult):** give the consultant only the 2–3 claims the
   decision rests on, as falsification targets, plus raw-data paths; set `--max-runtime`
   (~20–40 min). Free exploration only for whole-structure questions — it finds side issues
   a narrow card cannot, at roughly double the cost.
3. **Irreversible step (final submit, replacing a shipped build):** full independent final
   check from raw data (the 최종점검 route); don't economise here. Card recipe:
   `references/final-check-cards.md`.

Card rules for tiers 2–3:
- **Independent first, then compare, in ONE card.** Give the question and raw-data locations,
  not your conclusion; have the consultant write its own conclusion to a file, then open a
  separate file holding your claims. Leading with your conclusions anchors it on your frame;
  two cards double the cost.
- **Symmetric verdicts.** Each claim → `confirmed / refuted / unverifiable` + the query/number.
  State that "no refutation" is a normal outcome — a "find what's wrong" brief manufactures
  weak objections, a "confirm" brief becomes a rubber stamp. `unverifiable` must name what was
  missing and how to get it, or it becomes the escape hatch.
- **The consultant can be wrong too.** Its verdict is evidence, not the decision: resolve each
  disagreement once yourself on raw data, with no back-and-forth rounds (that loop is where
  tokens leak). Track cost and refutations-that-held per consult; if three in a row add
  nothing new, keep consults for irreversible steps only.
- Do not adopt multi-model council/MoA-style pipelines (parallel answers → peer ranking →
  chair) for routine work: take only the zero-cost element (independent-before-compare).
- Forbid code, push, submit and decisions; require measured vs estimated labels; keep DB
  access read-only (`sqlite3 'file:<db>?mode=ro'`) on live boards.
- For a follow-up "anything else?" consult, put every done, in-flight and rejected item in an
  exclusion list. Restate the target in the corrected terms from the first consult (e.g. a
  within-band rank, not a display step). Require at least N candidates, each with evidence,
  expected delta, cost and a numeric go/stop. Tell the consultant to say plainly when none
  qualifies.
- Prompts the user relays to an outside agent (answer-file identity check, re-derivation and re-running the scripts an answer ships, re-auditing a prompt against closed results and verifier formulas before it is sent, short continuation prompts with a "보충" block, question queue, widening a diagnosis-only chain to a pre-registered construction part, construction as the main task rather than a gated "if time remains" step, tagging each part closed/modelled/never-attempted before relaying a "no recommendation", lifting stale restrictions, verifying a returned diff with your own multi-salt run, closing a staged gate chain (미검증 = 닫음 at the last gate, out-of-scope leads reported but not reopened without the user; a user-reopened part keeps the thresholds and records the override; check the incumbent's own boundary layout before pricing a fit-in-width lead), formatting stalls, safety-filter blocks, handing over the whole analysis as a script-extracted pack with source-line headers, shrinking the question with a read-only probe before sending, pricing residuals in rank as well as points): `references/external-agent-prompts.md`.
- When the result lands, re-derive the one or two numbers that overturn your earlier statement
  before relaying them. Lead the reply with your own corrected claim ("I said X; it is Y"), then
  the consultant's points. A consultant can also correct its own previous consult, so check the
  new claim against data, not against the older card.

## Kanban operational pitfalls

- **Blocking a card twice trips `failure_limit` → the card routes to `triage`, where
  `unblock`/`complete`/`promote` are all refused.** Only `archive` gets it out. Inject course
  corrections as **`hermes kanban comment`**, never as a block.
  - A worker blocking at a pre-registered gate the user must decide on is correct
    behaviour, but it still counts toward the limit. Write gates that need a user decision
    as "comment the result and stop" rather than "block", or expect triage.
  - Once a card is in triage, the auto-decomposer can rewrite its title/body and promote it
    again. The worker, seeing no new decision, blocks again, and the loop repeats with
    another notification. Archive the triaged card promptly: comment what it produced,
    then archive. Carry the user's decision into a **new** card whose body records it as
    `사용자 결정(override): ...`, so the worker executes instead of re-asking.
- `hermes kanban comment <id> "text"` takes the body positionally — there is no `--body` flag
  (unlike `create`). For any body containing backticks, `$`, parentheses or quotes, **always**
  write it to a file first and pass `"$(cat file)"`. Inline double-quoted text gets
  command-substituted by the shell, which posts a half-garbled instruction the worker may
  act on. If that happens, post a full corrected comment at once and mark it as superseding.
- When a decision lands on a card that is in `blocked` (the user picks an option),
  comment the decision first and then `unblock`. Unblocking first lets the dispatcher spawn
  a worker that reads the old comments and blocks again.
  - If the implementation is already finished and the decision only accepts a missed
    criterion (`사용자 결정(override)`), send it straight to review: `request-review` is
    refused while the card is `blocked`, so run `unblock <id> && request-review <id>
    --reviewer <reviewer> --summary ...` as one command (no worker is live, and back-to-back
    leaves the dispatcher no window to respawn the implementer). Put the override in the
    summary so the review records the miss instead of rejecting on it.
- **Run cards in parallel only when their write sets are disjoint.** The serial chain is just your `link` order; the dispatcher has no per-assignee limit. A card that only creates new files (data sets, check scripts) can run beside an engine card, provided it does not touch the shared modules, the build/check config or the live DBs, and it defers checks that need the unfinished feature to a later card. Keep cards that edit the same core modules serial, because two coding sessions on one file lose edits. Expect side effects anyway, such as a new script tripping a repo-wide guard test, and re-run the full suite after the parallel batch lands.
- `--board` is not a global flag; switch with `hermes kanban boards switch <slug>`.
- **Wake crons for long queues must key on a sentinel line, not on process absence.** A
  `pgrep -f` pattern also matches the next job's process (a shared script name), so the
  waker never sees "finished" and the card sits unreviewed. Make the queue script log
  `ALL_DONE` / `QUEUE_STOPPED <reason>` and have the waker tail that log, write a done flag
  before acting (one-shot), then comment → assign → unblock. Delete the cron once it fires.
  For remote jobs (remote jobs) key on each job's terminal status instead
  (`kernels status` → not RUNNING/QUEUED for every kernel), with the same flag-then-act
  order; a worker that blocked "waiting on the remote platform only" otherwise sits until someone looks.
- **A card that went `scheduled` without a `SCHEDULED_UNTIL=` marker is invisible to the auto-waker.** When a worker comments that it did this and asks for a manual unblock at time T, act on it in the same turn: set a one-shot reminder or cron for T, or unblock it yourself at T. Missing that request let a remote kernel finish (in ERROR) and sit unread for a day. Before you recommend the next piece of work, sweep the board's `scheduled` cards for ones whose last run is older than their wake time, and check the remote job status for each.
- Subscribe the final/decision card with `--delivery-mode wake` so the orchestrator verifies and
  summarizes; intermediate coder/helper cards get `notify` (user cost rule 10/27).
- A `notify`-only card's review verdict reaches the thread without waking you, so a rejection or approval can go unrelayed. Whenever you query the board for any reason, list every run that ended since your last report (`task_runs` with `ended_at` after it) and relay each approval or rejection in that reply, with a leading admission if one was missed.
- A completed card's notification summary is **truncated**, and so is `hermes kanban runs <id>`
  (~120 chars per line). Read full run summaries and review verdicts with
  `hermes kanban show <id> --json` (`runs[].summary`, `comments[].body`; a model pin shows as
  `model_override`), then open the artifacts rather than acting on the notification text.
- **`kanban_request_changes` is refused ("task is not in an active review run") once the card
  has left `review`.** A stray `kanban_complete` from another session — one that defaults to the
  env task id — can close the card you are reviewing mid-verdict, leaving it `done` with a
  summary describing a *different* card's work. When this happens, do NOT restate the approval:
  file the defects as a new child card (`parents=[reviewed_card]`) assigned to the implementer,
  and add a comment on the closed card recording that the board summary is not the real verdict.
- Check whose work a `done` summary actually describes before trusting it. Cross-check the
  summary's numbers against the card's own fix list; a mismatch means the wrong card was closed.
- Give doc-editing cards `workspace_kind="dir"` + `workspace_path=<repo root>`. The `scratch`
  default hands the worker an empty tmp dir, forcing a "work in the repo instead" correction
  comment on every card.

## Verifying a table-heavy document

Don't eyeball a table that claims a trend — parse it and diff every cell against a
recomputation. Regex the `label | value` pairs out of the markdown section, rebuild the same
buckets from the raw data, then report three sets: cells missing from the doc, extra cells, and
value mismatches. This is what proves "47/47 intervals present, 0 mismatched" instead of
"looks complete".

Audit a count's **predicate**, not just its total. A listed breakdown whose items sum to a
different number than the stated total is the tell: one enumerated item usually fails the
stated condition (e.g. a row listed under "check X is not PASS" whose check X *is* PASS, inflating
101 to 102). Sum the breakdown yourself and confirm each item satisfies the predicate.

When a doc is revised, grep for the OLD claim across the whole file, not only the section you
asked to be rewritten. Parallel sections repeat the same conclusion, and workers fix the one
you quoted while leaving the twin intact — which leaves the document self-contradicting.

A worker reporting "my recomputation disagrees with your spec" is doing the right thing, but
verify *which* side was wrong before accepting the deviation; the spec is sometimes correct and
the worker's predicate subtly broader. Also credit the reverse case: when the worker's value
corrects your spec (e.g. a sign convention), say so and keep their version.

## Summarizing a large work log into one document

Use this when the user wants "everything we did, methods, results and code" from a log too big to
read in one pass (hundreds of sections).
1. Split the log into about 7 chunks of equal **bytes**, with cut points snapped to section
   headings. Use `grep -n '^## '` together with cumulative byte counts.
2. Spawn one subagent per chunk, plus one for the submission record, all in one parallel call.
   Give each the exact line range, a fixed per-section template (purpose / method / measurement
   conditions / results / recorded verdict / code paths), "copy numbers exactly", "`-` when
   absent", "no opinions", and a header comment with the section count.
3. Check the section counts against the heading count. Then string-match every decimal in the
   chunk outputs against the source, and report "N numbers, 0 missing" in the document header.
4. Write the overview yourself (timeline of rules, data versions, member table, ensemble
   lineage, code map). Then concatenate, demoting the chunk headings one level.
- When the user says "판단은 제외", keep the facts document free of evaluation. Put judgment
  (gaps, weaknesses, recommendations) in a **separate** document and cross-link the two.

## Deliverables

Keep a running handoff document in the repo (findings with verified numbers, methodology
lessons, a rejected-approaches table with reasons, reusable artifacts, and prioritized next
steps). Update it as conclusions are overturned — including **correcting your own earlier
recommendations** when data contradicts them.

- references/session-handoff.md — read when a new session starts from a handoff prompt (re-check every carried item first), or when the user closes a thread and asks for a handoff document or a new-session prompt (state sweep incl. scratch newer than the last report, re-verify every number, scratch prune deadline as step 1, side-project section, prompt shape).
