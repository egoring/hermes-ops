# Probe and gate design checks

Read when you write a pre-registered card that compares solutions, sets a numeric target against
a public/incumbent value, or runs a statistical test. Each item is a check to do BEFORE the card
is created.

## Quotient out exact symmetries before calling two solutions "far apart"
- Before claiming "our optimiser is stuck in a different basin" or "the best-known point is far
  from ours", check whether the parameterisation has exact symmetries: permutation of
  interchangeable columns/channels, sign flips, gauge rotations, block reordering. Align the
  other point to yours (e.g. per-block Hungarian match on |column| then sign), then measure.
  Why: an unaligned distance can be 1,000× the real one, and a "different basin" verdict closes
  a path that is actually a short step away (the real gap was one variable group moved ~160×
  less than the reference).
- Verify the alignment is exact by running the OFFICIAL evaluator on the aligned point; it must
  return the reference cost to the last printed digit. Do this in scratch, not in the adoption log.
- Then compare per-variable-group distances (‖ΔW‖, ‖Δoffset‖ separately) and sparsity counts;
  the group that moved least is the first optimiser hypothesis.
- Put a positive control in the follow-up card: the worker's fast objective evaluated on the
  aligned reference must reproduce the official value (≤1e-10), else the objective itself is
  the bug.

## Prove each registered mutation actually changes the value before registering it
- A manipulation check of the form "change constant c to c±1; the comparison must then mismatch" is valid only if the change alters the model's output on at least one input. Before writing it into a prompt or card, run the model with each mutant on a sample (thousands of inputs) and record one input where the output differs and which bit moves. A mutant with zero differing inputs is an equivalent mutant: replace it, do not register it.
- Why: rounding/shift sites absorb small constant changes. In `(r + c) >> 3`, the low bits of r were the same value for every input, so c = 1..8 gave the same function. The "+7 must mismatch" check could not pass, and a model that matched on 186 boundary comparisons came back "unverified" because of the spec, not the model.
- When this happens: keep the literal verdict ("unverified, manipulation-check design defect") and report the measured numbers next to it. Say in the reply and in the continuation prompt that the defect is yours. Add a standing rule to the next round: every mutant is registered only after its "value differs on input X" line is written in the answer, before the circuit comparison runs. Post-hoc mutants the agent added are evidence that the checker detects differences, not a substitute for the pre-registered check.

## Price each stage of a staged build against the whole cost it commits to
- When a card or prompt builds an artifact module by module (forward stage now, its cleanup/teardown later), gate each module's cost on **everything that module forces into the final artifact**: the forward part plus the inverse/cleanup it will need, measured on the module's own round-trip build. Keep a running two-line ledger (forward Δ, cleanup Δ vs the incumbent's same stages) and compare the sum with the global margin (e.g. the cost gap to the best known alternative) after every module.
- Why: modules gated on forward cost only came back "pass" (forward equal to the incumbent) while their cleanup cost far more, so the build was already over the incumbent and past the whole remaining margin before half the stages existed. The "pass" carried no information about the decision the chain fed.
- When cleanup is measurement-conditioned, define the metered cost as executed ops per shot (simulator op counts ÷ shots), take the worst of ≥3 seeds, and add a meter check on the unchanged baseline arm (it must reproduce the static count exactly) before any arm is graded.

## Enumerate every combination of sub-criteria in the verdict wording
- A verdict built from several criteria (value, cleanup, cost, width, controls) must name an outcome for every combination, in a fixed order, e.g. pass > partial (cost within +5%) > functional-pass-cost-fail (continue, add the excess to the ledger) > fail (a functional criterion failed) > unverified (a control or the meter failed), and "overall = worst module". Write the consequence of each band (what happens next) too.
- Why: a five-criterion verdict without the "everything passed except cost" case came back unnamed; a careful worker correctly refused to name it after seeing the result, which cost a round of wording repair. Fill the gap in the next prompt and say the gap was yours.

## Make targets reachable under your own safety margin
- If your adoption margin is stricter than the comparator's (e.g. 1e-7 vs 4e-11 from a hard
  limit), a target of "≤ comparator value" may be unreachable by construction. Measure the
  margin's cost (project the same point at both margins) and set the target = comparator +
  2× that cost, stated in the card with the reason. Report the loose-margin value as an
  ablation that is not used in the verdict.

## Write the test's critical value and power, not an adjective
- For a count comparison (failures per draw), pre-register: which data enter the test, the
  statistic (e.g. conditional binomial Y ~ Bin(Y + X_ref, 0.5)), the decision rule with BOTH a
  p-threshold and an effect-size floor, then compute the minimum Y that triggers it and the power
  P(Y ≥ Y_crit) under 2–3 plausible rates. Write those numbers in the card.
  Why: "p will be far below 0.01" at the expected value hid a power of only 0.77 at the
  pessimistic rate and 0.15 at a milder one, so "undecided" was a likely outcome.
- Exclude the draws that generated the suspicion from the test; re-run them only as a
  reproduction check (did the earlier harness count correctly?).
- If a past measurement's raw rows are missing from the project log, re-measure them in the card
  rather than citing a number nobody can re-open.

## An identity check before a stochastic sweep must not use the swept quantity
- Before a long failure-rate sweep of a downloaded file, the check "is this the intended artifact and is the harness right?" should be: sha prefix, size, width/structure (e.g. Q), PASS at one salt. Never gate it on the cost at that salt when cost depends on the failure count. The failure count is what the sweep measures, so the gate can reject the file for exactly the effect under study.
- A continuous fingerprint (mean gate count per shot) is fine as an extra check. Set its window from our own data: the reference file's mean over our salts, plus the published delta between the two files, ± 4× our per-salt SD. Do not use the author's single-salt value ± a guessed width, because a salt-to-salt SD of ~1.8 makes a ±3 window reject a correct file about 1 time in 10.
- If a worker blocks on such a gate, the error is in your spec. Post the corrected gate in one comment, with the derivation from data independent of the observed value, then unblock. Check any alternative the worker proposes against the mechanism: a window copied from the reference file's own range ignores the expected shift and rejects the correct file too.

## A noise control must carry zero information, not wrong information
- For a fixed-weight re-scoring or blend (`log p_base + w·log q`), a "shuffled q" control is not null: it injects confidently wrong scores and is expected to hurt rows the base already gets right, so a gate like "shuffled |Δ| < 0.005" is unreachable by construction. Use a uniform/constant q (must change 0 predictions) as the no-effect control, plus an oracle q as the positive control (must give a large +Δ). Report shuffled-q only as a lower reference (real q above shuffled = some signal, below base = weaker than what the base already knows).
- If a worker hits such a gate, treat it as a spec error on your side (comment it before the review run), not an implementation defect.

## When the measurement subsamples one item per group, put the draw in the variance
- If a probe picks one row per group from a larger pool (e.g. one external row per (prompt, label) cell), re-run it over 5–10 draw seeds and report the per-cell median and the count of draws below/above the bar. A bootstrap over groups alone leaves out which row was picked.
- Per-cell threshold verdicts near the bar flip with the draw: one cell went 0.555 → 0.607 across the threshold on a different draw, and the "below 0.60" cell list changed membership. Pre-register the verdict on the multi-draw median, not on a single draw.

## A go/no-go gate on a cheap proxy is a cost filter, not a verdict
- When a card spends compute only if a proxy clears a bar (e.g. lexical top-1 of a reconstruction before an hours-long scoring kernel), label the gate in the card as "cost filter". Have the worker report the proxy's bootstrap CI next to the bar.
- The proxy may barely track the real effect: reconstructions with 0.79 top-1 recovered only about 21% of the measured upper bound. Do not let a proxy pass stand in for the verdict, and do not let a near-miss close the path.
- When the proxy misses by less than its own CI, honour the literal rule: approve the stop. Then give the user "override the filter and run the cheapest decisive arm only" versus "leave it unverified", with the cost of each. Leave the verdict thresholds unchanged and record the choice as `사용자 결정(override)` in the follow-up card. Never move the filter bar after the result.

## Set a reimplementation check's tolerance on the outputs that decide, at the numeric precision used
- When a card reproduces a published component (copied inference code + a reference json of a few rows), gate on what the verdict consumes: per-row argmax agreement and the probability difference at the author's own stated tolerance, plus exact token-id agreement. Calibrate any raw-feature tolerance against your own fp16-vs-fp32 drift on the same rows before writing it.
- Why: derived features such as pairwise t-statistics amplify fp16 noise. A `max|Δ| ≤ 1e-2` gate on 54 raw features failed at 0.116 (fp32 0.09, bf16 0.84) while argmax was 8/8 and Δp 0.031 sat inside the author's 0.05, which forced an otherwise informative arm to "unverified". Honour the literal rule once it is written; fix the tolerance in the next spec, not after the result.
- When the component ships fitted statistics (a head's scaler mean/scale, a normaliser), compare them with your own features on the same labelled rows (mean gap in z, sd ratio, refit-coefficient correlation). This tests fidelity on hundreds of rows instead of the handful in the reference json.

## A bound decides only over the candidate set it was computed on
- A lower bound used for "close" ("min extra cost 53 > break-even 47.7") must be a minimum over
  ALL feasible constructions, not over a restricted family (e.g. rebuild only at the window end).
  Before accepting it, ask what the candidate generator excluded; widening the family can only
  lower an LB, so one counter-example from the excluded family (an earlier rebuild point that
  is already a function) turns "close" into "hold". State the family in the verdict text.
  - Typical widenings to list before closing: rebuild points inside the window, and clearing a
    XOR of two wires (CNOT one wire into another first, then clear). The XOR widening resolved
    most states a single-wire eviction search had marked impossible; the verdict survived only
    because a different stage stayed uncoverable. Write the verdict's scope as "single-wire
    directions" when that is all you searched.
- When the LB comes from MODEL prices ("nonlinear ≥ 1 AND") and the UB is ∞ (no verified
  construction), the verdict stays "hold" whatever the LB is. Settle it with a lazy-pricing
  loop: give real, all-input-verified construction prices to the elements of the current
  LB-optimal cover, set failures to ∞, re-solve with real prices where known and model prices
  elsewhere, and repeat until the optimal cover is all-real (then LB = UB) or the LB passes the
  close threshold. Cap iterations/time and pre-register "unverified" for hitting the cap.
- Price every non-trivial element, including the ones whose model price looks exact (a
  "quadratic = 1" class can have real cost rank/2 > 1), and check interactions the per-element
  price ignores (a rebuild must not read a wire that is evicted at the same moment).

## Gate on the official metric of same-pipeline builds, not on a conversion constant
- When arms differ in an intermediate quantity (gate count, table structure), do not write the verdict as "Δunits × score-per-unit". A per-unit constant from memory or an old summary may not be traceable to any record, and it bakes in a pipeline-quality assumption. Have the worker build every arm, including the incumbent, with the SAME builder/compiler and settings. Then run the official scorer on each and gate on the cost ratio (e.g. "≤ incumbent × (1 − 0.001)"). Quote the score equivalent only as an aside.
- Write in the card that a pass is relative to that builder. If the shipped artifacts come from a better builder we lack, a pass is a "proceed to builder work" signal, not a submission candidate.

## When a user decision changes a blocked card's purpose, supersede its gates in one comment
- A blocked reproduction card often resumes as a different experiment, e.g. "our own start instead of the unpublished record input". Before unblocking, post one comment that explicitly replaces the body's stages, verdict section and checklist. It should state:
  - the new question;
  - a positive-control arm at the shipped setting, whose failure makes the verdict "unverified";
  - the treatment arm that differs by one knob;
  - the comparison method;
  - the verdict bands fixed now.
- Also resolve every sub-question the worker raised in the block (e.g. which tree/order file to use: the one matching the chosen start). An open sub-question makes the worker block again.
- If the card has already blocked once, tell the worker in that comment to handle the next user-decision point with "comment + `kanban_schedule`" instead of a block, because a second block trips the failure limit and sends the card to triage.

## Size a zero-error spot check to the bulk action it licenses
- A sample with 0 errors in n bounds the error rate at 1 − 0.05^(1/n) (95 %, ≈ 3/n): 16/16 still allows ~17 %, 60/60 ~5 %. Before a check like "16/16 looked right" authorises changing hundreds of rows, compute that bound, and if it is above what the user would accept, enlarge the sample (seeded `random.sample`, ids written into the card) rather than applying.
- When the user conditions a go on the evidence ("근거가 맞다면 진행"), run that check yourself before creating the card, put the result and sample ids in the card body, and lead the reply with what was verified and how. Re-checking can also surface downstream effects the original evidence never covered (a data change that alters how existing screens render); fold those guards into the same card.

## Card inputs must not live in auto-pruned scratch
- `ls` every tool or path a card names, including ones the project AGENTS.md lists: a
  documented helper can be missing, and the worker then improvises or blocks.
- Grep the tool's `add_argument` lines before writing CLI flags into a card. Spelling (dash vs
  underscore) and required companion flags (e.g. a start-file option that only works with
  `--kind file`) are not guessable from a JSON dump of a previous run's args, and a wrong flag
  costs the worker a failed first launch. If it is absent,
  say so in the card and name the method that actually produced the previous artefacts.
- Subagent outputs and probes under the profile scratch dir are pruned after ~24 h of idleness.
  A card that points at a scratch file can find it gone when the worker starts, and a later
  "what changed since the last survey" diff loses its baseline. In the card's first step, have
  the worker copy referenced scratch artifacts into the project `runs/<card>/ref/` and record
  sha256. Keep survey summaries you will diff later in the project docs (or copy them there)
  rather than only in scratch.

## Continuation (homotopy) probes: freeze the part you shrink and pin both ends
- To test "the hard cut failed because of a bad start", shrink the removed component by a multiplier S → 0 in stages, re-fitting the rest at each stage, then drop it and run the same final budget as the hard-cut arm.
- Freeze the shrinking component's own parameters (stop-gradient or update mask). Otherwise the optimiser grows its weights by 1/S and cancels the multiplier, so the probe silently never removes anything.
- Pre-register three manipulation checks before launching arms: S = 1 with 0 steps reproduces the start's official value; the frozen block is bitwise unchanged after a stage while the rest moved (max|Δ| > 0); S = 0 then drop equals the hard-cut start (byte-identical or Δ < tolerance). Any failure → "unverified", not "closed".
- Also record each stage's official value: a big jump at the very first, mildest stage already shows the remaining parts cannot carry the removed share, without waiting for the end.

## Compare methods at equal total budget, and state interpretations against the do-nothing baseline
- Before writing "method B ended slightly lower than A", match total iterations/compute (B's staged steps + final steps vs A's steps at the same count). Unequal budgets can reverse the sign: a staged arm "0.1 lower at its end" was 1.6 worse at matched total steps.
- Before claiming a component "could not absorb / compensate" a removal, measure the uncompensated reference (apply the change with no re-fit). Re-fit taking 299 → 16.6 absorbed ~95%; the honest statement is "absorbs most, but converges to the same floor", not "fails to absorb".
- Asymptote extrapolations from one run differ by model (power-law fit vs successive-ratio): quote both as [추정] and close a path only if the more optimistic one still misses the gate.

## Count candidates statically before launching a local-edit probe on a heavily optimised artifact
- Before a card that searches for rewrite sites in an artifact many people have already optimised (a public-lineage circuit, a tuned kernel), count the candidate sites yourself with a parse of the file: e.g. unconditional vs conditional gate split per region, same-signature neighbour pairs and the number of blocking ops between them. That takes seconds and costs no worker cycle.
- If the count is 0 or tiny, close the idea without a card, or narrow the card to the region the count points at. Why: two consecutive probe cards each spent a full worker+review cycle to report "0 eligible sites", and a one-minute scan reproduced both verdicts (every neighbour pair had ≥ 7 blockers; the excess sat entirely in conditional fix-ups, which neither rewrite targeted).
- Put the static count and its script in the card body as the expected reproduction value, so the worker's first step confirms it instead of rediscovering it.

## Reimplementing a public stepwise improvement chain from its write-ups
- Before writing the target, tabulate each public step's Δ from the public cost manifest (Δcost ÷ cost-per-unit) and mark which steps our base already contains. Set the target on the steps whose descriptions you actually hold. When a later step was built on intermediate steps our base lacks (e.g. it assumes a layout we do not have), set its target below the public Δ and say why in the card.
- Pre-register the outcome "step not attempted: description missing or too vague to pin the edit" as valid. A worker that skips an under-described step instead of guessing it is following "no reinterpretation", not falling short. Have the card record, for each such step, where a fuller description might exist (another author's reproduction notebook) as follow-up material, without implementing it in the same card. That keeps one variable per card.
- Build the steps cumulatively, one artifact per step, each with an all-input oracle check and a Δ against the previous step. A sync/preparation step with Δ≈0 must be exempt from the "drop if Δ > −x" rule, because later steps depend on it.

## An automated rewrite search needs a rediscovery control and a new rule family
- Before proposing "search for improvements ourselves", list the past own-search probes on the same artifact and the rewrite families each covered. Propose a search only over a family that a hand edit has already shown to pay. Repeating a family that closed at Δ=0 buys nothing.
- Pre-register a positive control: run the search on the pre-edit artifact and require it to rediscover the known hand-found gains (each step's Δ within tolerance). If it misses them, the verdict is "unverified (engine defect)", not "no further gain".
- State the size honestly before asking for the go: convert one unit of saving to score, and compare the best case with the rank gap the user cares about.

## Gate a from-scratch redesign on what independent from-scratch attempts achieved
- Before promising a multi-day "rebuild the structure ourselves" plan, look up public independent attempts at the same component (READMEs, dataset descriptions) and compare their ratio-to-baseline with the lineage you must beat. If they sit far below it (×5–×13 vs ×80), a from-scratch design starts far behind and cannot catch up within the deadline; say so before spending the day.
- Check where the algorithm-level description of the incumbent lives. If it exists only in source code and the project policy allows reading descriptions only, the model stage cannot be built: stop and ask the user to choose between reading licensed source for understanding (credited, no copying) and closing the path. Do not substitute guesses about the incumbent's algorithm.
- Before proposing a lever that trades correctness for cost (smaller decoding radius, truncated range), compute the test distribution's tail from the verifier's own definition and convert it to expected failures per scoring run (tail × N). A tail of a few percent at the edge closes the lever immediately.
- Before deep-reading a public source bundle to learn the incumbent's algorithm, prove it is the incumbent's ancestor: build it and compare width, op count and per-shot cost with the incumbent (a same-community bundle built 29% costlier and held none of the incumbent's levers). Lineage-tracing recipe for verifier-scored comps: `project-competition-lifecycle` → `references/verifier-scored-optimization.md`, "Redesigning a task".
- When a closed gate leaves one cheap unexplored check (e.g. the incumbent's true lineage source), name it with its cost and value instead of a flat "not worth it"; this user often picks it, and the check can change the frame.

## Reviewer re-measurement hygiene
- The terminal tool keeps cwd and env across calls. Run project env scripts that rewrite HOME/TMPDIR/thread vars inside a subshell — `( source tools/<env>.sh; <cmd> )` — and use absolute output paths; sourcing them at top level silently redirects every later command's `~` and scratch paths.
- Write probe and download outputs to the explicit profile scratch path, never to `$TMPDIR`: the terminal tool's `$TMPDIR` can point at the system temp dir rather than the profile scratch, so files land where pruning and cleanup rules do not reach.
- Use the project's own interpreter/venv for official evaluators (the system python may lack the scorer's compiled deps); a fast exit with an import error is a tooling failure, not a result.

## A solver/search arm needs a power gate before its main budget
- Before a SAT/search arm gets hours of CPU, gate it on solving a planted instance (known solution, same constraints, same per-instance time limit) inside that limit; if the planted case times out, a later "0 found" carries no information. Why: a cube-split arm spent ~32 CPU-h with 0 SAT while its own planted cubes did not solve in 300 s or 1,800 s.
- **The same gate applies to a home-built compiler or optimiser used to close a lever.** First run it on a unit where a good result is already known. If its shortfall there exceeds the room being tested on the target, its bad result on the target measures the tool, and the verdict is "unverified", not "closed". Write the calibration limit (shortfall ≤ room) into the card. Also check that the tool builds the structure the spec names, not only a sub-problem of it.
- When a card may close on "evidence per path" or "time box used up", check both clauses in review. A path whose own feasibility gate passed has no blocking evidence, and "we judged the remaining time would not help" satisfies neither clause.
- Size an existence-search gate in the unit the public source counted (raw items vs equivalence classes), or state the conversion; otherwise the gate is silently stricter or looser.
- Fix the planted-control pass criterion in the card body; a worker swapping it after seeing a fail is a pre-registration breach to report, even if the substitute check is sound.

## Before re-surveying public material, diff instead of re-reading
- Fan out one subagent per task area, give each the previous summary path and the exact
  notebooks updated since the last survey (by lastRunTime), and ask for "what is NEW" plus any
  artifact whose sha is not in a provided known-sha list. Re-derive the one or two numbers that
  would change a decision yourself before relaying them.
