# Writing numeric acceptance gates (and pre-checking results against them)

Use when a spec card carries numeric completion criteria, and when you pre-verify a worker's
numbers before the review run judges them.

## Check every gate against the spec's own constants before sending
- A throttle with a minimum interval T, fed a burst lasting D seconds, fires ceil(D/T)+1 times
  (the trailing coalesced refresh counts). "≤3 refreshes for a 5 s burst at T=2 s" cannot pass.
  Derive the bound from the constant, or drop one of them.
- A rediscovery period equal to a detection deadline leaves no margin (10 s rescan vs "≤10 s"
  passes at ~7 s and can reach ~10.8 s). Put the deadline at period + margin.
- A gate that a running unrelated worker can move (CPU, event counts) must state the conditions:
  tab count, which boards are active. Otherwise isolate the component in its own measurement.

## Match the gate to the measurement's resolution
- A "±10 % latency regression" gate needs old and new measured interleaved (old, new, old, …)
  plus a bootstrap CI narrower than the threshold. With n=10 run sequentially, pure noise read
  +18 %. Even n=30 interleaved gave a CI of ±15–20 %p, so neither "no change" nor "within
  10 %" could be decided. Size n from a pilot's variance, or write the gate on the CI
  ("upper CI bound ≤ +10 %").
- When the gate is unresolvable at the measured n, report it as "undetermined", not as
  pass or fail. Then let the user decide whether a larger-n re-measure is worth it.

## Define event metrics from one clock
- Define "spurious" and "missed" from the client's own log: each reaction has its trigger just
  before it, and each relevant trigger is followed by a reaction. Do not compare timestamps from
  two separate subscribers. Their clocks drift by hundreds of ms, which flips the sign and
  manufactures failures.

## Pre-verifying an event-driven result: check both directions
- "Every refresh had a triggering event" (no wasted work) says nothing about "every relevant
  event produced a refresh" (no silent stall). Look for a client log that simply ends while
  events keep arriving: that is a dead subscriber, often an error boundary that unmounted the
  live component.
- Also check whether a failure is reflected in the status the client reports. A dead tab whose
  mode still read "live" hid the stall from the measurement.
- A one-directional pre-check called a card "no defects", and the review run then found the
  stall. Do not tell the review worker "approve, no defects" until both directions are checked.

## Reading a review run's approval before you relay it
A review worker's "승인, 🔴 0" is not the same as "the user's ask is met". Read the whole summary before you report it.
- **Look for unmet items inside the approval.** Watch for phrases like "체크 N 미충족", "사용자가 정한다", "미검증", or "설계단계로 남김". Workers approve a card whose code is faithful to the spec even when a user-requested outcome failed, such as "real AI call: 0 successes" or a scenario that never exercises the requested path. Report each one as unmet, then go fix the root cause or put the decision to the user.
- **Re-classify "user decision" labels yourself.** A worker may hand a plain data defect to the user, for example a reply dated after the event it caused. If the fix is implied by the approved design (that is, it follows the design value), it is a defect: route it to a card. Only a real trade-off goes to the user.
- **Treat a moved checkpoint as a finding.** When an implementer makes failing expectations pass by changing the check (an earlier inspection date, a refreshed baseline) instead of the code, the review must say why the old expectation was wrong. If it doesn't, ask that question yourself before you approve.
- **Verify at the level the user consumes.** A component checker passing ("replies 21/21 supported") does not mean the demo path uses those inputs. Run the actual user-facing scenario and feed each input through the real entry point on a copy. Inputs bound to a checker-only fixture are rejected on the real flow, and only that run shows it.
- **Deploy/demo cards must exercise every interactive path through the real public front, not just "pages 200".** A demo proxy that allowed only GET/HEAD (plus one form POST) silently broke every lazy-loaded section, because Next.js server actions are POSTs to the page URL; two demo reviews passed on GET 200 + screenshots while the dev server (no proxy) worked. Gate: open every page that has lazy/expandable content and expand all of it, submit each form, run a search — all via the fixed public address — and count failures (`data-state=error`, non-2xx fetches) = 0. When the front is a deny-by-default proxy, also gate that the blocks still hold.
- **Check that the worker actually loaded the skills the card recommended.** A `## 추천 스킬` line is advice, not enforcement: a wireframe card recommending a design skill was built without loading it, and the user later rejected the look. Query the worker profile's DB read-only — `sqlite3 "file:~/.hermes/profiles/<worker>/state.db?mode=ro" "select s.title, m.tool_calls from messages m join sessions s on s.id=m.session_id where m.tool_calls like '%skill_view%' and m.timestamp > <epoch>"` and pull the `name` values — and report misses in the review's `스킬: 놓침=` line; when the missed skill governs a user-facing quality the gates do not measure (visual design), say so to the user.
- **Add one probe outside the worker's own suite.** Re-running the worker's scripts inherits their blind spots: a 12-step all-green suite (coverage, contrast, Lighthouse) passed while every generated page linked to a path one directory short. Re-run 2–3 cheap scripts to confirm the numbers, then measure something none of them check (crawl every local link, open the artifact the way the user will). A miss found after you already reported "approved, all met" goes out as a `정정:` line plus a comment on the approved card; put the fix in the next card instead of reopening the done one.

- **Do not accept a review's evidence that traces back to a sentence you wrote.** A review run
  cleared a "needs confirmation" label by citing a design-doc line — an illustrative example
  the reviewer itself had written without opening the cited source. Before relaying "근거 있음",
  follow the citation to a primary source (the notice, the data file); if it ends in your own
  doc, the claim stays unverified and goes to the next check as a priority item.
- **A Discord comment posted while a review run is live may land after its verdict.** Check
  `kanban runs <id>` right after commenting; if the run completed in the same minute, assume the
  comment was not seen and move the item into the next card's scope (comment there as a
  scope amendment) instead of reopening the approved card.

## Caps derived from your own estimate
- When a numeric cap comes from a pre-measurement or estimate, estimate with the gate's exact
  measurement (same counter, response headers included, every input the real consumer reads)
  and set the cap ≥ 10 % above that estimate. A cap 8 % above a narrower estimate failed a
  faithful build on 3/30 items by < 1 %.
- When a faithful build misses your cap by a hair, do not redefine the measurement afterwards
  ("count body bytes only") — that is moving the comparison after seeing results. Report it as
  unmet, own the estimate error in a `정정:` line, and give the user "accept as
  사용자 결정(override)" vs "follow-up card" with cost.
- The same applies when **you, as reviewer, call your own unpassable number a "spec error" and
  approve against a looser one** (e.g. a 2 s save→live gate rewritten to ≤10 s in the review after
  the build measured 1–6 s because the revalidate worker polls every 5 s). Even if the design doc
  allows more, that is loosening after results: record the original gate as unmet, ask the user
  for override vs follow-up, and open your next reply with `정정:` if you already told him the
  original gate. Prevent it by reading the pipeline's real cadence (poll interval, cron period,
  debounce) before writing any time gate.

- **Never write a whole-artifact gate as a fraction of the current value ("≤ half of now") when the change touches only part of it.** Decompose first: measure the parts the change cannot move, simulate the change on the rest (CSS injection, a dry run, a what-if script), and gate at the simulated floor + margin. A ratio picked without the breakdown is unreachable by construction and ends as a user override on a faithful build.

- **Before gating Lighthouse LCP/performance on a card whose levers are images and fonts, check that those levers can move the metric.** Lighthouse's simulated (lantern) LCP for an image element still charges all critical-path JS and font bytes, so thumbnails + priority hints + a font subset lifted the home 82→89 but left LCP at ~3.8 s against a 2.5 s gate. Run a what-if first (the after-build trace, or the metric with the card's changes injected) and gate at what it reaches, or scope JS into the card; also pin the load condition (other projects' jobs pushed the host to 28–100 and made the gate unmeasurable for hours).

- **Pin the measuring tool's version and target before relaying a delta against a baseline.** The same server scored 100 with Lighthouse 13.7.0 and 89 with 13.6.0 (simulated LCP ~1.6 s vs 3.3–3.8 s), and a review that measured the dev server with the newer CLI reported "78 → 100" against a baseline taken on a frozen copy with the older one. Before quoting "X → Y", confirm tool version (`lighthouse --version`, the `lighthouseVersion` field in the JSON), target (copy vs dev server, build hash) and load are the same; otherwise label it "conditions differ" and re-measure under the baseline's conditions. Write the version into every perf gate.

- **Before writing a whole-database equality gate ("rebuilt-from-seed DB = live DB, tables n/n"), run the comparison once yourself and list every current difference.** A gate written on the assumption that only the rows you know about differ is unpassable when sibling cards or earlier work left other diffs (generated thumbnails, kept originals, old test rows); gate on "the named rows match + every other diff listed with its cause", and send the rest to a follow-up card.

- **Before writing "word X appears 0 times on public pages", list where X appears now and mark each use as wrong or legitimate.** The same word can be a leftover in a heading and a true source label ("archived copy") elsewhere, and headings exist at family, series and model level. Gate on the named places, not on the word; otherwise a faithful build fails or removes true provenance.

## Name the metric, not just the threshold
- **Gate the claim the user reads, at the surface the user sees.** "Displayed values match the computing rule (20/20)" passes when the rule itself contradicts the on-screen label (a range labelled "all registered models" computed over the 56% that had the key); "search first row 5/5" measured on the API passed while the page re-ordered groups and showed a different first row. Write the gate on the rendered page and on the label's meaning (denominator coverage, visible first row), and add one probe that checks the rule against the words, not just the numbers against the rule.
- **A visual-diff gate ("≤ 0.5 % different pixels") must name the metric**: strict (any channel ≠ 0) or perceptual (pixelmatch YIQ threshold t=0.1), plus the viewport widths. The two differ by ~5× on font/kerning changes; a gate without the definition is decided by whichever metric is chosen after the numbers are in, which is moving the comparison. If it already happened: record the strict metric as unmet and offer `사용자 결정(override)`, then write the metric into every later visual gate.
- **Do not gate a rule change on "existing output byte-identical (diff 0)".** When the fix must change a naming/keying rule (e.g. colliding labels get a `parent/child` key), diff-0 is unreachable by construction. Gate on preservation instead: every old value present in the new output (value loss 0), keys changed only where they collided, plus the list of changed keys and affected schemas. Check this feasibility before sending the spec, not when the worker blocks on it.

## Gate structure: hard gates, soft signals, decision tags

- **Separate hard gates from soft signals.** Hard = regression guards (nothing gets worse);
  soft = the improvement you hope for. When effect size is near the noise floor, gating on
  the improvement makes pass/fail a coin flip.
- **Tag every gate with the decision it controls** ("G0,G1,G3,G5 → upload A; G6–G8 → candidate B
  only"). A multi-gate card then cannot hold one artifact hostage to another artifact's slow or
  buggy gate, and a mid-run "can we ship now?" is answered by recomputing only that decision's
  gates.

## Event→reaction pipelines: check each consumer

- **Check an event→reaction pipeline in both directions, per consumer.** "Every reaction has a
  preceding trigger" (no spurious actions) says nothing about "every relevant trigger got a
  reaction". Take each consumer's log, find where it ends, and count the triggers that arrived after
  that point. A consumer that dies silently (error boundary unmounting the listener, a sig committed
  before a failed compute) looks perfect on the first check while it drops later events, and its
  status flag can still read "live".
