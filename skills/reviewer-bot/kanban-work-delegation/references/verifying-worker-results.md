# Verifying worker-reported results

## Contents

- Verification gates
- Check what a branch gate compares against
- A baseline that returns nothing is not a comparison
- A reported zero is a claim about a classifier — recount it mechanically
- Data migrations: reconcile fields against the source, not counts
- Check the headroom of any adopted limit
- Plumbing gates on a tiny smoke input
- Read rewritten text artifacts as bytes, not through the read tool
- Fail-closed guards: attack every way they can quietly weaken
- Derived quantities are not measurements
- A null sweep can mean the knob was never in the path
- The sample-size trap
- Designing acceptance criteria under noise
- A combination found on the evaluation data is a hypothesis
- Reproducing from the README alone
- Re-pointing your own probe at a new artifact
- Reporting
- Judging by the pre-registered rule (step 6)
- File-operation and doc-correction claims (step 6)

A worker's final summary is a self-report. Treat every number in it as a claim until you
have reproduced it from an artifact. Workers are not usually dishonest — they are
optimistic, they accept their own framing, and they report the criterion they remember
rather than the one written down.

## Verification gates

Run these before relaying anything. Any failure is grounds for rejection regardless of how
plausible the write-up reads.

1. **Scope** — did the change stay inside what was asked? Diff the workspace against the
   known-good baseline copy and read the diff yourself. "Only file X was modified" is the
   single most common inaccurate claim, and the cheapest to check. When the change is
   embedded (a script inlined as a string literal inside a notebook cell), extract it with
   `ast.literal_eval` and diff that against the original — a diff of the notebook JSON
   cannot show a one-line patch inside an escaped blob.
2. **Recomputation** — load the raw result artifact (JSON/pickle/CSV the worker produced)
   and recompute the headline statistics independently. Do not re-read the worker's summary
   table; compute from the values.
3. **Cross-run agreement** — when an earlier card produced overlapping measurements, check
   the two runs agree per-unit (per seed, per case), not just on the mean. Independent runs
   matching item-by-item is strong evidence; matching averages is weak evidence.
4. **Criterion identity** — re-read the acceptance criterion from the spec and confirm the
   worker evaluated *that* criterion. Check the margin: a gate cleared by a fraction of a
   percent is a reportable weakness, not a clean pass.
5. **Baseline sanity** — confirm the baseline numbers still match the previously recorded
   ones. A shifted baseline silently invalidates every delta above it.
6. **Deployment-context defaults** — when the change is gated behind an environment
   variable, flag, or config key, load the artifact **with that variable unset** and assert
   the gate resolves to the intended production value. An experiment toggle written for
   local A/B naturally defaults to *off*, so the shipped artifact is byte-for-byte new and
   behaviorally identical to the old one. Every benchmark still passes, because benchmarks
   set the variable. State the required production default in the card and verify it
   yourself before approving.
7. **Deployability** — confirm the artifact runs in the target environment, not just the
   dev tree. A wrapper that imports its base by path works locally and fails wherever a
   single self-contained file is required; check packaging form, entry point, and runtime
   limits (per-call time budget, memory) against the target's constraints.
   **Check which interpreter and library versions the worker's dry-run used.** A dry-run
   under the dev venv can pass on an import that the target's (newer or older) library no
   longer has. Require the run to print its key package versions, and compare them with
   the versions the target will install before you accept "dry-run exit 0".
   For "environment unchanged" claims (`pip freeze` before/after = 0 lines), re-run the freeze yourself under `env -u PYTHONPATH`: an inherited `PYTHONPATH` from the agent's own runtime adds or breaks packages and makes both a false diff and a false import failure.
8. **Measured vs derived** — for every load-bearing quantity, ask whether the script
   *observed* it or *computed* it from a formula. Only observed values are evidence; see
   below.
9. **Did the change change the output at all?** — compare the new output against the
   baseline output, not only against a recomputation of itself. See "Plumbing gates on a
   tiny smoke input" below.

## Check what a branch gate compares against

A gate that chooses between variants ("adopt weight 0.6 if its CI lower bound > 0") only means
something when the comparator is the **incumbent setting**. Read the script's paired-difference
line and confirm which arm is being subtracted. A sweep scored against a weak reference, such as
the component-removed baseline instead of the current weight, passes "CI > 0" at every grid
point, so it ranks nothing. The tell is that every variant clears the gate by a wide margin.
When you spot it, bounce with the exact pair to compute (C(w) − C(incumbent), same resample
indices). Leave the branch rule itself unchanged and keep the wrong-reference table only as a
record. Do not let a push the worker already made under the bad verdict count as approval: the
rule is re-applied to the corrected numbers, and that decides whether the push is used at all.

## A baseline that returns nothing is not a comparison

Before relaying "ours beats the baseline by X", count how often the baseline produced
any output at all. A baseline empty on most units turns the margin into a measure of its
emptiness. Recompute the comparison on the units where the baseline is non-empty and
report both. When you wrote the spec, own the weak baseline as a design error. Also
check any absolute floor you set against n: if the observed value sits inside the
binomial CI of the floor, a "miss" is undecidable. Say so, and route it to the user as an
override decision rather than a redesign.

## A reported zero is a claim about a classifier — recount it mechanically

When a worker reports "0 leaks", "0 failures" or "0 violations", recount from the raw
answers with a dumb matcher against the source list. For leaks, strip answers to digits
and match them against every personal number, then substring-match the addresses. Any hit
the worker did not count rests on a judgement ("a farm address is not personal"). Report
that judgement as a policy question for the user, not as a pass. The same matcher
confirms a real zero in seconds, so run it even when you expect agreement.
The same goes for "no sensitive text in the logged params/tags/artifacts" backed by eyeballing a sample ("checked 12 of 196"). Pull every logged value back out of the store (e.g. MLflow `runs/search` over all experiments) and match word 6-grams against the protected corpus (train texts). That turns a sampled judgement into a full count in about a minute; report `hits / values checked`.

## Data migrations: reconcile fields against the source, not counts

For a backfill/import card (records into a tracker, DB or registry), count equalities ("75 files = 75 runs", "57 API rows = 57 runs", re-run adds 0) prove coverage and idempotence only. Write the acceptance as a full per-field reconciliation against the source of truth: every numeric value vs the source file, every submission field vs the API, every derived tag (kernel, track, date) vs the document it was parsed from, with mismatch count = 0. Parsed markdown tables are the usual failure: two table rows glued onto one line make the parser copy one row's field onto its neighbours, and every count still matches. Three traps in "apply researched values" cards: (1) an "already same" verdict must compare every value column the seed holds (e.g. official text, not only date and successor) with the normalisation written down, or differing rows get counted as same; (2) a visibility check sampled from the rows that render is circular — sample from all inserted rows and report hidden ones as a structural miss; (3) "target cannot be determined" is a claim — check whether an already-approved seed maps the same legacy file (same name, then same stem) before accepting the skip. Also require tags that mark partial imports (`truncated`, `params_truncated`) on every source that lost values, and a refresh path for records whose source changes later (final scores after a deadline).

## Check the headroom of any adopted limit

When a card adopts a cap (output tokens, timeout, memory, batch size), report the
maximum observed value as a fraction of the cap, not just the failure count at the cap.
Above ~80% the margin is thin. Re-probe with inputs heavier than the worker's set before
approving; a cap with 0/30 failures on the worker's set failed on a reviewer-written
question that needed slightly more. A time margin ("max 59 s vs 240 s deadline") says
nothing about the token margin, so check each limit the run can hit.

## Plumbing gates on a tiny smoke input

When the only runnable input is a handful of rows (a competition's visible test, a smoke
fixture), a gate like "recompute == kernel output, max|d| 0.0" proves the wiring and
nothing about the effect. Check whether the new output is identical to the baseline output:
a small-weight rank blend over 3 rows cannot reorder anything, so a blend at any W ≤ ~0.3
returns the baseline exactly. Report that explicitly as "plumbing verified, effect
unobservable here", so a perfect gate sheet is not read as evidence the change does
something.

The same applies to **fail-safe fallbacks**. A design that silently restores the baseline
when the new branch fails (skip on timeout, error, format mismatch) makes an unchanged
downstream score ambiguous: "no effect" and "branch skipped" look the same, and in a
scoring environment whose logs you cannot see, the ambiguity is permanent. Name it before
the user spends a scarce slot on it. When designing such a card, prefer a path whose
success is observable (a variant that cannot be byte-equal to the baseline when it ran,
or a second arm whose expected direction differs), and state the residual ambiguity in the
decision packet when that is not possible.

## Read rewritten text artifacts as bytes, not through the read tool

When a worker rewrites a small text file (counts, id lists, configs), check it with `od -c | head`
or `cat`, not a line-numbered viewer. Workers that read a file with a `N|content` viewer and write
it back can leave `1|`, `2|` prefixes in the file; a line-numbered display hides them because it
adds the same prefix. Add `grep -c '^[0-9]*|' <file>` = 0 to the completion criteria of any card
that rewrites such a file.

## Fail-closed guards: attack every way they can quietly weaken

For a guard the spec says "cannot be turned off" (contamination filter, sha gate, quota
guard), passing its own tests proves little. Before approving, run the bypasses yourself:

- **Override arguments that replace instead of add.** Feed a partial list (e.g. the first 3
  lines of the held-out list) through the override flag; if a held-out item reaches the
  output, the flag replaces the default. Required fix: the default is always loaded, the
  flag only unions, and the default's size and sha are asserted and recorded.
- **Missing or unreadable auxiliary inputs.** Point every secondary input (a file the guard
  uses to derive extra keys) at a nonexistent path and at a copy missing one required row.
  A silent fallback ("id only") that shrinks the key count is the same bug as an off switch;
  require exit 1 with no output written.
- Compare the guard's key count against the full run (e.g. 81 vs 47) — a drop is the tell.
- **Baseline-relative exemptions.** "Skip what the baseline already contains" is fail-open when the baseline itself was never checked. A contaminated ancestor then passes every descendant. Plant the same bad value in both the baseline and the candidate. Require an explicit allowlist with a reason per entry, printed in the output.
- **Inputs the guard cannot parse.** A decode or parse error caught by `except: continue` silently drops the whole input. Inject one invalid byte into each accepted file type. The guard must FAIL that file and print it, not shrink its scan.
- **Spelling variants of a known-bad value.** A matcher that compares whole tokens only catches the fixture's exact spelling. Re-run it with the bad identifier behind a different prefix (`self.X`, `obj.X()`) or before a generic suffix (`X.add`).
- **Test-mode switches.** An env flag that skips part of the checks must not end in the same PASS line or exit code as a full run.

When writing the request-changes text, check the required outcomes are consistent with each
other ("flag only unions" and "partial list must exit 1" cannot both hold); state the
observable result of the intended behaviour instead of two incompatible ones.

## Derived quantities are not measurements

A number a worker's script calculated from a pricing rule, a cost table, or a known formula
is a model output wearing the costume of an observation. Two consecutive "fully attributed
root cause" reports can be built on the same fabricated quantity and both be false.

Three checks, cheap and decisive:

- **Close the account.** Sum the claimed components and confirm they reach the observed
  total. If a residual remains, the attribution is incomplete no matter how confidently it
  is worded — and a residual of roughly the same magnitude as the headline finding means the
  finding *is* the residual, mislabelled. Renaming a residual ("the gap was offset by
  revenue loss") is not closing it.
- **Sanity-check against a hard aggregate.** A claimed expenditure larger than what the
  observed balance change permits is arithmetically impossible, and one subtraction catches
  it.
- **Distrust suspicious invariance.** A quantity identical to the last digit across every
  seed, user, or shard looks like a strong deterministic mechanism but is equally the
  signature of **a formula that never reads state**. Invariance raises the question; it does
  not answer it.

Prefer a primitive the environment itself reports (a balance, a raw event log) and trace it
per-step. When start values are identical across arms, the in-window delta equals the final
delta exactly, which turns a per-step dump into a closed and complete account.

**Carry the same rule into cards you write**: name the raw field to use and ban derived
cost/revenue estimates outright, or the next worker reinvents them.

## A null sweep can mean the knob was never in the path

Before accepting "we swept it and nothing changed", read the full code path **downstream** of
the parameter. An unconditional block later in the same function can discard everything the
knob influenced and substitute its own behaviour, so the sweep measures nothing while
producing a clean, plausible null.

The tell is a value that returns **byte-identical results for every setting**. Genuine
no-effect parameters still perturb something; exact equality across an entire sweep means the
output is being overwritten, not that the knob is neutral. Find the real trigger — often a
hardcoded threshold — and report that the parameter was never the lever rather than that the
idea failed.

## The sample-size trap

Before accepting any "X improves/regresses Y" verdict, compare the **effect size against
the spread across units**. If the per-unit standard deviation is an order of magnitude
larger than the effect being measured, the verdict is noise and the sign will flip when the
sample changes. This is the failure that quietly invalidates small benchmark suites:
identical code can measure negative, positive, and negative again as n grows.

Rules that follow:

- **Measure the cost of a bigger sample before defending a small one.** Runs are often
  seconds each; a suite ten times larger is frequently minutes of wall time. Cheap
  measurement means there is no excuse for an underpowered verdict.
- **Report a confidence interval, not just a mean.** A paired bootstrap over the per-unit
  deltas is enough. An interval spanning zero means "not shown", and must be stated that
  way even when the point estimate is favorable.
- **Count how many units actually changed.** An effect concentrated in a handful of units
  and diluted across the rest is a different, weaker claim than a broad shift — say so
  explicitly, with both numbers.
- **A prior verdict built on too few units is void, not merely uncertain.** When the
  original failure finding evaporates under a larger sample, the correct report is that the
  premise was wrong — including the part where you accepted it.

## Designing acceptance criteria under noise

When effect size sits below the noise floor, "every unit must not regress" is unsatisfiable
by any real change, and "the mean must improve" is a coin flip. Split the criteria:

- **Hard gates guard against regression**: no unit drops more than a set percentage; the
  worst unit stays above a floor; the number of units whose behavior changes at all stays
  bounded.
- **Soft gates track improvement**: mean and median at least match the baseline.

For latency (or any per-item cost) criteria, compare **paired per-item differences**, not
the set-level p50 before vs after. Different items dominate each set's median, so a
set-p50 of +1.5 s can hide a paired median of +0.2 s when the per-item sd is 2.8 s. Write
the criterion as "paired median Δ ≤ X" from the start. When an old card used set p50,
record the miss under its rule and add the paired numbers as decision info.

Publish the expected reproduction values (mean, median, the exact list of changed units and
their deltas) inside the criteria. That turns acceptance into an equality check a worker
cannot argue with, and catches an incorrect implementation that happens to score well.

## A combination found on the evaluation data is a hypothesis

When your own post-hoc analysis of a failed card finds a variant that clears the bar on the
same rows (two failed graders chained, a threshold picked after seeing the misses), do not
adopt it and do not report it as the result. Open a validation card with the rule
pre-registered, written before any data is generated, and committed. Run it on fresh rows
with **different perturbation families** than the discovery set (e.g. swap names, shift
dates, not only change numbers). Report recall per family. A stage that sees only one
feature type passes the discovery set and fails every family it cannot see. A failed
validation is a valid result: the card ships no tool, and the user decides whether to
override.

## Reproducing from the README alone

When the user asks "can someone reproduce this from the README", run it yourself from a clean copy, with the commands read out of the README rather than retyped:

1. `rsync` the project to scratch, excluding everything a recipient would not get: `.venv`, `node_modules`, `.next`, `__pycache__`, `*.pyc`, generated DBs, recorder logs. Record the original-data hash before and after.
2. Strip AI keys and backend env vars, and put a PATH without the AI CLI first, so the run takes the documented fallback path.
3. Parse the README's ```sh blocks by section heading and run each block in one bash process line by line, echoing `$ cmd` and `[exit n]` per line (a `cd` or `source activate` carries to the next line only inside the block, so re-apply the venv to PATH between blocks). Use `scripts/readme_repro.py`.
4. Byte-compare the run's outputs with the committed evidence (state summaries, event/task dumps). Then run the test suite even if the README does not mention it. Fixtures that no documented command creates show up only here, and a packaged zip without them fails the recipient's test run.
5. List every step you needed that the README lacks. Route the README fix to the worker with exact wording, then re-run from a fresh copy and attach the full output and the README diff. The pre-fix copy's README is the "before" side of the diff.

Run read-only verification scripts (version/hash calculators) in such a copy too, not in the live tree. Even a script you believe only prints breaks the "verify in a copy" rule, and you have to confess it in the role audit.

## Re-pointing your own probe at a new artifact

To re-run an earlier probe (leak check, edge probe) against a fixed version, edit its input-path constant and **print that constant line before reading the output**. A `sed` pattern that does not match the exact path text leaves the old path in place. The probe then re-reads the old artifact and "finds the bug still there", or worse, passes on stale input. Also confirm that the input's sha or size equals the new artifact.

Keep cleanup (`rm -rf` of probe folders) out of the probe command. Build probes under the auto-pruned scratch dir and leave them. A destructive step chained into the same shell call waits for approval, and on timeout the whole check, including the read-only probes, never runs.

## Reporting

Lead with whether the claims verified and how you checked. Give the reproduced numbers, not
the worker's. Name the residual weaknesses — narrow margins, intervals containing zero,
small numbers of affected units, outputs identical to baseline — next to the pass, because
the worker's own summary will not.

When the next step spends a slot whose score is max-of-selected (leaderboard submissions),
say so in the recommendation: a worse arm cannot lower the kept score, so submitting both
arms of a fixed pair costs only the slots and buys the direction of the effect.

## Judging by the pre-registered rule (step 6)

Take every time label in an amendment or pre-registration from `date`; a label later than the real post time reads as a post-result edit.

**Judge a measurement card by its pre-registered rule as written, never by a metric you
thought of after seeing the results.** If the wording is ambiguous, read it by its intent.
"Same accuracy and −30% tokens" means "accuracy not lower", not "exactly equal". A concern
the rule did not measure goes on the card as a separate decision-info table, labelled "rule
limit, not in the verdict". Examples are the extra LLM call's own tokens and the end-to-end
latency the user feels. Using such a concern to flip the verdict is moving the goalposts,
and the dispatched review will rightly bounce your approval. When you write the next rule,
fix the gap there. For an LLM post-processor, define efficiency end to end: every call's
tokens, and retrieval plus answer latency against the interim threshold.
If the design lists a known limitation that could move a gate, write it into the pre-registered rule itself. Use an exclusion criterion, a stratum, or a gate computed only on unaffected units. A limitation that lives only in a "limits" paragraph does not stop the gate from failing on it. That FAIL then has to be reported as the verdict, with the limitation as labelled decision info and an override offered to the user. One extra rule line written before the run removes that whole decision round.

When your chat-side human grading and the dispatched review's differ on a measurement card, report the dispatched number, scored by the pre-registered rubric, as the official one. Give your reading next to it as a labelled dissent with its reason, e.g. "the answer key is ambiguous because the new document is titled 조정안". Put the item's design flaw on the next pack's spec, not into this score.

**Re-running the worker's own script proves only that it is deterministic, not that its counts are right.** Before a chat-side "🔴 없음", check each headline count's definition against the raw records with an independent probe. Typical traps: a cap counted from trace length that includes rejected calls, a "first edit" that includes scratch-file writes, and "arguments not visible" when the trace does keep them. One rerun-only opinion got three headline numbers wrong in a doc already sent to the user, and the dispatched review bounced them.
The same holds for a worker's "dry-run exit 0": before agreeing, check which venv/library versions it ran under (see Deployability in `references/verifying-worker-results.md`). Matching the summary against the raw tables does not catch a dry-run run on the wrong environment.

State residual weakness even when every gate passes — a criterion cleared by a hair, or a
confidence interval still spanning zero, belongs in the report next to the PASS.

## File-operation and doc-correction claims (step 6)

**Also verify file-operation claims by listing, not by reading the summary.** "Deleted X"
is routinely reported when the file was overwritten, moved, or left in place; one `ls` or
`diff -q` settles it, and an unverified file claim is the kind that turns into a real
accident on the next card. "Output unchanged" claims get the same check: compare the
**set** of output names before and after, because a worker that diffs only same-named files
misses a newly created output. The same goes for a reported commit hash: check it with
`git log --all --oneline`, because workers amend after writing the summary and the quoted
hash may not exist.
Cards that finish without review (helper-bot) need this check most. A helper told to
"append one section" to a work log rewrote three past lines with `\"` escapes in place of
`"`. Right after such a card, run `git show <hash> -- <log>` and require zero removed
lines. Put the restore on whichever running card already edits that file, so two cards
do not edit it at once.
**Give every doc-correction card grep-count completion criteria for each defect it fixes**, e.g. `grep -c '^|- ' <file>` = 0, `grep -c '<old timestamp>'` = 0, and the expected count of the new string. List every occurrence of the defect too, including table rows and detail sections that repeat the same value. A fix written only as "replace X with Y" got done in one place and left in another, and a format fix (`||-` → `|-` instead of `- `) got applied the wrong way. Each miss cost a full card round.
For a card that aligns a runbook with a new user decision, derive the grep terms from **every concrete token the old plan used**: times (`08:30`, `14:30`), subcommands (`run`), step names and owners. Run that grep over the whole doc yourself before writing the card and list each hit with a fix-or-keep verdict. Also grep the **scripts the runbook tells the operator to run** for the instructions they print (usage text, failure hints such as "to undo: … --rollback"). Those strings are runbook text the operator reads first, and a doc-only grep passed while a script still printed the now-unsafe step; the review bounced it. A spec that named only the four places you remembered left two contradicting sentences (a timetable row, a tool-budget line), and the round bounced. After one helper miss on a format-exact edit, send the next correction to the coder tier with those counts. Re-run the counts yourself before calling it done.
For a file the worker rewrote, check its first bytes (`od -c <f> | head -2`), not only its
rendered content: a worker that edits through a line-numbered read tool can write the `N|`
prefixes into the file, which `cat`-style views and the worker's own grep hide.
