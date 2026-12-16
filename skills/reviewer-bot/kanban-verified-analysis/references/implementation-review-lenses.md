# Review lenses for implementation cards (scripts, kernels, aggregators)

Read when reviewing a worker's implementation of a measurement/aggregation script or a run kernel. These are checks that a numbers-only re-run does not cover.

## Wrong-default path of a generalised parameter
When a script gains a size/selection parameter (`--n-tasks`, `--set`) and the old value stays the default for backward compatibility, feed it the NEW artefacts with the flag omitted. If it silently filters rows and exits 0, it is a blocking-class bug even with every test green: the operator who forgets the flag gets a different verdict with no error (one aggregator turned PASS into "no difference" this way). Require a guard that compares the input's own ids/size against the parameter and exits non-zero on mismatch. A dispatched review caught this after a chat-session review passed it — run this lens explicitly.

## Old-vs-new output comparison
Run the old revision outside the project: `git worktree add $TMPDIR/wt <rev>`, symlink any git-ignored data dirs it reads into the worktree, run, `cmp` the outputs, `git worktree remove`. Do not copy the old file into the project tree even briefly; a script that derives ROOT from `__file__` tempts that, and an interrupted run leaves a probe in the repo.

## Time-guard arithmetic in a run kernel
For a kernel with stage caps and a total cap, derive the worst-case end from the code (e.g. second arm deadline = min(elapsed + arm cap, total − final reserve)) and check the stage caps sum ≤ total; then compute, from the per-task time estimates, how many tail tasks the slower arm will skip and whether the completed pairs stay above the verdict's minimum-pairs floor. Report the expected pair count with the approval.

## Committed artefacts must re-run
Open every committed `*_out.txt` the summary cites and grep it for `Traceback`/`Error`: a probe that crashed after printing the needed rows still yields valid numbers, but if its script lives only in `$TMPDIR` the number cannot be reproduced. Flag it 🟡 (commit the script or regenerate the output cleanly).

## Verifying a pre-registered A/B verdict from GPU outputs
The verdict hangs on the few discordant tasks, so check those, not just the totals:
1. Recount W/L and the sign-test p from the raw records + grade files with your own code (not the aggregator).
2. Re-grade only the discordant arms' patches into `$TMPDIR` (`--tmp-root $TMPDIR/...`); all must reproduce, or the verdict rests on test flakiness. Minutes of Docker, no GPU.
3. List every grader row with an infra-looking exit (2 collection error, 137 killed) and confirm each sits on a task both arms failed; one on a discordant task can flip the verdict.
4. Split W/L by kernel (counterbalanced arm order); same direction in both kernels rules out an order effect.
5. Compare the baseline arm's solve count with its historical rate; a far-off baseline means the run, not the treatment, moved.
6. For each discordant loss, note how the losing arm ended (time cap / tool cap with empty patch / wrong patch) before naming a cause; one run cannot separate a speed tax from a quality loss.

## Paired behaviour metric with undefined values (censoring check)
A per-task paired metric that is None for some runs (e.g. "calls before first edit" when a run never edits) is usually registered as "pairs where both have a value". That drops exactly the runs that show the hypothesised behaviour most strongly (never editing = the latest possible edit). Before accepting a "no effect" on such a metric, re-run the sign test with one-sided None counted in the hypothesis direction (treatment None & control valued → "later"; the reverse → "earlier"). Report it next to the registered number. If the verdict holds, say so. If it flips, the registered metric was blind, so report "미검증" for that gate, not "no effect".

## Chat session vs dispatched review worker
Check `hermes kanban runs <id>` right before any transition, not only when you start. The dispatcher spawns the review worker a few minutes after `review_requested`, so a card that had no worker when you began can have one by the time you finish. When a review worker is already running on the card, post the independent re-run as a comment (numbers, verdict, 🟡/🟢) and leave the transition to the worker. Compare its findings with yours when it completes and say plainly in the reply which ones you missed.

Before telling the user a card "awaits your decision", re-read the card's latest comments: another reviewer session (a review worker or another thread) may already have posted a directive such as a stop order under a pre-registered rule. Report who issued it and on what rule, rather than contradicting it.

## At the rejection cap: pre-register the next submission's outcome
After the last allowed rejection, comment on the card before the worker resubmits: the exact numbers that mean approve, and what happens otherwise (e.g. demote the failing slice to "candidate" and approve only the independently verified remainder). Record it in the decision log too. The next review becomes a lookup instead of a negotiation, so you need neither a third rejection nor a whole-card redesign for a narrow defect, and the bar cannot drift after the result is seen.

## Pre-measuring while a dispatched review is pending
When a hand-off notification arrives and the review run has not finished, run the cheap mechanical checks on the committed artefact yourself (value-in-quote per declared method, rows per source cluster, the specific rows the last rejection named) and post them as a comment addressed to the review run. Leave the verdict and the transition to it. Tell the user only what you measured, labelled as pre-review.

## "Show me first" and promised personal checks
- On any "보여줘 / 진행상황" message, query the board (status, last run outcome and time, latest heartbeat note) before answering. Chains keep moving between messages: a card the user asked to see first had been implemented, reviewed and approved ~40 minutes earlier, and a whole night's chain (several cards plus the release card) had finished by the next morning. A `notify` subscription posts to the thread but does not start your turn; subscribe cards the user wants to see first with `--delivery-mode wake`.
- A dispatched review's approval does not discharge a check you promised the user ("I will eyeball the 79-photo sheet myself"). Open the artefact (contact sheet, before/after captures, the live page at 1280 and 360) yourself before showing it, list what you see that the gates did not catch (smudged padding, coloured backdrops, a category row pushed below the fold, a range that reads as a limit), and present those as the next fix list with the captures attached — the user then decides in one message.
