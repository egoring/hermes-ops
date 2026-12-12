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

## A noise control must carry zero information, not wrong information
- For a fixed-weight re-scoring or blend (`log p_base + w·log q`), a "shuffled q" control is not null: it injects confidently wrong scores and is expected to hurt rows the base already gets right, so a gate like "shuffled |Δ| < 0.005" is unreachable by construction. Use a uniform/constant q (must change 0 predictions) as the no-effect control, plus an oracle q as the positive control (must give a large +Δ). Report shuffled-q only as a lower reference (real q above shuffled = some signal, below base = weaker than what the base already knows).
- If a worker hits such a gate, treat it as a spec error on your side (comment it before the review run), not an implementation defect.

## A bound decides only over the candidate set it was computed on
- A lower bound used for "close" ("min extra cost 53 > break-even 47.7") must be a minimum over
  ALL feasible constructions, not over a restricted family (e.g. rebuild only at the window end).
  Before accepting it, ask what the candidate generator excluded; widening the family can only
  lower an LB, so one counter-example from the excluded family (an earlier rebuild point that
  is already a function) turns "close" into "hold". State the family in the verdict text.
- When the LB comes from MODEL prices ("nonlinear ≥ 1 AND") and the UB is ∞ (no verified
  construction), the verdict stays "hold" whatever the LB is. Settle it with a lazy-pricing
  loop: give real, all-input-verified construction prices to the elements of the current
  LB-optimal cover, set failures to ∞, re-solve with real prices where known and model prices
  elsewhere, and repeat until the optimal cover is all-real (then LB = UB) or the LB passes the
  close threshold. Cap iterations/time and pre-register "unverified" for hitting the cap.
- Price every non-trivial element, including the ones whose model price looks exact (a
  "quadratic = 1" class can have real cost rank/2 > 1), and check interactions the per-element
  price ignores (a rebuild must not read a wire that is evicted at the same moment).

## Card inputs must not live in auto-pruned scratch
- `ls` every tool or path a card names, including ones the project AGENTS.md lists: a
  documented helper can be missing, and the worker then improvises or blocks. If it is absent,
  say so in the card and name the method that actually produced the previous artefacts.
- Subagent outputs and probes under the profile scratch dir are pruned after ~24 h of idleness.
  A card that points at a scratch file can find it gone when the worker starts, and a later
  "what changed since the last survey" diff loses its baseline. In the card's first step, have
  the worker copy referenced scratch artifacts into the project `runs/<card>/ref/` and record
  sha256. Keep survey summaries you will diff later in the project docs (or copy them there)
  rather than only in scratch.

## Before re-surveying public material, diff instead of re-reading
- Fan out one subagent per task area, give each the previous summary path and the exact
  notebooks updated since the last survey (by lastRunTime), and ask for "what is NEW" plus any
  artifact whose sha is not in a provided known-sha list. Re-derive the one or two numbers that
  would change a decision yourself before relaying them.
