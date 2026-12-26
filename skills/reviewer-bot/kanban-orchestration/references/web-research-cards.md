# Web research / fact-finding cards (worker collects public facts, reviewer gates before anything is applied)

Use when the user says "find it by searching and fix it" for data a company or manufacturer would normally supply (company info, specs, discontinuation notices, official doc links, product copy).

## Procedure
1. **Split collect from apply.** Research cards write only a CSV + summary md (no DB/seed/site writes, no manufacturer files saved). Applying is a separate card written by the reviewer after the gate below. Run research cards in parallel (different output files); serialize the apply card(s) because they touch shared seeds.
2. **Classify up front what search cannot decide** and say it to the user in the same turn: legal/policy text (privacy retention, processor delegation, officer), permissions (redistribution, logo use, link notice), business choices (new lines to carry), files only the company has (hi-res photos). The card marks these "검색으로 정할 수 없음" with one line why; they become the company question list.
3. **Pre-probe 2–3 facts yourself before writing the card** (one web_search each). It surfaces premise errors cheaply — e.g. a registry listing the business-number as a sole proprietorship while the old site says "(주)", or a vendor recorded as defunct that a government registry shows as active.
4. Card body rules (copy into every research card):
   - Source tiers: 1 = the manufacturer/company's own official pages and catalogs, government/public registries; 2 = official distributors; 3 = everything else. **확정 needs a tier-1 source whose text contains the value**; tier 2/3 only → 후보; sources disagree → 충돌 (do not pick).
   - Columns: target, current value, found value, verdict, URL, tier, quote (≤200 chars), checked-at, edition/date, recheck, note.
   - Exact-name match (a model token must not continue into more letters/digits: `X-13` ≠ `X-13B`); for shared tables the quote must show the row/column header proving the value belongs to this model.
   - Latest edition of a catalog; editions disagree → 충돌. Prefer the domestic-market variant; cannot tell → 후보.
   - No unit conversion, rounding, translation or inference from sibling models; not visible → 못 찾음.
   - Discontinuation only from a dated official notice naming the model; successors only from an official replacement table.
   - Company facts: aim for two different tier-1 institutions.
   - One request rate per host ≥ 1.1 s; no login/paid pages; never record private personal data (e.g. a personal mobile in a footer).
5. Completion criteria: every row has a verdict (n/n); **quote check runs on the `찾은 값` column itself** (if the found value is translated/composed, keep a separate original-value column and check that, plus a `대조 방식` column) with mismatches 0/n; **fix candidates (확정 rows where current ≠ found) are computed by that definition, not a hand list**; random-20 recheck plus **every** fix candidate re-fetched with a different request.

## Variant: checking all stored spec values against maker catalogs
Use when a sample check finds migrated numbers that differ from the catalog. Fixing only the sampled pages leaves the unchecked models wrong, so survey every stored cell (model × key).
- **Premise probe first**: download the maker's current catalog, confirm it has a text layer, and compare one series table with the hosted older catalog and the DB. Both catalogs agreeing against the DB shows the DB is wrong rather than the edition being newer.
- Get the denominators from the DB (models, cells, series per group) and split into parallel survey cards by maker/kind, with the common rules in one shared file. Then one apply card with every survey card as parent.
- Fix the source list per series before comparing: official latest → later-dated maker original wherever it is hosted → the catalog we already hold. A distributor's own table never decides, but a maker-made PDF with a printed edition code counts even on a distributor's server (record where it was fetched). Two maker sources: the later date wins; dates unknown → 충돌, listed for the user.
- **Require an edition search before the held catalog may decide.** The stored values may have been copied from a newer edition or the maker's old spec page, and then "different from our catalog" replaces right values with older ones. For each series the official site no longer lists:
  - web_search one distinctive row of the *stored* values plus the model name; a hit is the edition they came from.
  - try the maker's other country subsidiaries (`.fr`, `.jp`, `.eu`, `.us` domains): they often keep the last catalog of a line the head-office site has dropped.
  - list the maker's removed pages with `web.archive.org/cdx/search/cdx?url=<maker>/<path>/*&filter=statuscode:200&collapse=digest&fl=timestamp,original`, then fetch `https://web.archive.org/web/<ts>id_/<url>` for the raw page.
- **Signs that the wrong edition is being compared:** many "item not in source" cells in one series (stored ratios or sizes the catalog lacks), a whole table differing by a smooth offset, or rounded vs finer weights. Find the other edition before accepting any 확정 in that series.
- Verdict per cell: same / wording only / different (확정 or 후보) / item not in source / no source. "No source" is a valid result for defunct or undocumented lines, but only after the edition search above ran for that series and its attempts are listed; a removed maker page in the archive is the usual miss. Until then tell the user "not found yet", not "does not exist".
- Before calling a value wrong, try to derive it from the source: keyway depth vs bore + depth, mA vs A, per-face vs total count. A difference that arithmetic explains for every size is notation, so it goes to "wording only".
- A document for a related product does not refute a value: a drive manual lists only the encoders that drive accepts, not every encoder the motor is sold with.
- Match by row and column header, not "the number occurs somewhere on the page", which misses wrong values that match another cell.
- Tool gates: known wrong values from the earlier check all found again; N altered cells in a copy all flagged; a random sample of "same" cells confirmed on the page image; every confirmed difference re-read by a second method.
- Apply only 확정 differences. Gates: changed cells = applied list exactly, derived range lines recomputed, footnote marks unchanged.
- **Gate the re-run of the compare tool on number cells only.** Text cells rewritten in Korean can never read "same" against a Japanese/English source, so "all applied cells = same" fails a correct implementation. Gate text cells on number/grade set equality plus the reviewer's line-by-line read of the pair CSV.
- **Old values also live in body tables and prose; put their fix in the plan before the demo/deploy card.** Searching the body for old value strings keeps missing cells (short values like `IP65`, `≤ 8`, bare integers, merged model headers), and each pass finds more. For tables, compare every body cell as (model column × row label) against the spec cell, inheriting merged blanks and keeping a saved row-label → key map; use the known leftovers as the positive control and altered "same" cells as the second. Fix only where the spec cell was confirmed by the survey; list conflicts and cells covering models with different values. Prose and image text need a separate read, so report them as not covered.
- **Body-table cells that match no spec cell are unverified, not fine.** The survey only compared stored spec cells, so specs that exist only in the body were never checked. Count the unmatched cells per table, drop non-spec ones (part lists, links), and survey the rest against the maker source before the demo/deploy card.
- **Compare paired part numbers and lifecycle marks too, not only measurements.** The motor→drive/amplifier rows and a printed `[단종]` beside a model sit in the same catalog table; a wrong pair causes a wrong order, and a rule that puts "combination rows out of scope" hides it.
- **"Match the source" must name every table in it that decides the item.** One page can list a torque table and a configuration table (stage 1 × stage 2 ratios); a value missing from the first may be derivable from the second. Remove a stored value only when no table on the page supports it, and list tables that contradict each other for the company.
- **When the compare tool still says "different" after a faithful fill, check which column it reads.** A catalog splits a redesigned product into two columns (old and new suffix); a tool fixed on the old one reports false differences.
- **Before listing a body value as wrong, match it to the right variant's spec cell** (A-type vs B-type amplifier): a family page describes several variants, and a value that is wrong for one is right for another.
- **Reviewer pre-check of a survey CSV:** recount the verdicts, print one example per (series, key) group of differences and read them all, compare the number sets of every "wording only" row, and open source pages from several makers. The grouped print is what exposes notation, wrong-edition and shifted-row patterns that a random sample misses.
- **Write the apply rules into the apply card's file as each survey lands**, so the worker never decides them:
  - number → the printed value; text → edit only the differing part of the existing sentence, one row per distinct pair in a CSV the reviewer reads line by line.
  - only the unit notation or an added parenthesised variant differs → leave.
  - the newer edition is merely silent on a caution, test condition or measuring terminal → keep it; silence is not a retraction.
  - a value that claims a safety function or certification the product's own catalog never mentions → delete it, because a false certification is worse than a blank.
  - printed `-` for a configuration that does not exist → blank the cell; one key covering two printed values → write both with their conditions.
  - allowable loads where the newer edition merged directions → lower only the cells above the new value.
  - compare the item *name* with the maker's row name too, not only the value: a limit the maker calls emergency-stop torque, stored as "max output torque", reads as usable in normal operation.
  - units differ from ours (kgf vs N) → change value and label unit together for every model of the series, never convert; one model without a value → leave the whole series.
  - keep a rewritten sentence short, with the deciding number early, and check it at 360 px: a collapsing cell ("더 보기") hides the tail, which may be the number that matters.
  - sources disagree and the current value matches none → decide it yourself when the evidence ranks them (the source the sibling cells already follow, or the lower limit for a load/torque), tell the user what you chose, and re-open the source before inserting. Ask only when nothing ranks them.
- **Change physically linked cells as one group** (coil voltage, resistance, power, current): fixing some leaves a row that contradicts itself. Check V²/R ≈ W afterwards, and blank a linked cell that has no source. When several cells of a model are wrong together, compare the row with sibling products; a whole row copied from another product is a common cause.

## Variant: filling models whose specs are empty
A correctness survey never sees blanks, so run the blank census at the same time as the survey, not after it. Found late, it reopens the demo and the final check.
- **Census:** per series, list models with 0 spec cells and models below half of the series maximum. Compare with the pre-change snapshot to tell "never migrated" from "deleted by our fix", and note for each group whether a held catalog has its table (file, page). Before telling the user a model can be filled, check that the table prints the *items* our schema has, not only a column with the model's name; a column without those rows fills nothing.
- **Offer the user one choice before the final check:** fill now (one check covers it, one more demo) or check now and re-check the filled part later. Say what happens by default if he does not answer.
- **Split read → apply.** The read card writes only CSVs, so it can run beside a demo card; the apply card waits for both.
- **Read card rules:**
  - Give the spec page per series × stage × variant after opening the page titles yourself, and exclude names the catalog does not print. An accessory page ("foot kit for X") is not a spec table for the look-alike model; send it to the company list.
  - Read the model's own column; never copy the sibling, even when most cells are equal. Reuse the sibling's Korean sentence only where both source cells are the same.
  - A value printed only under a suffixed column (`44A`) does not belong to the unsuffixed model.
  - One model covering several stages: put stage and ratio in the key and label, because the same ratio can appear in both stages. Split any other item whose value differs by stage.
  - Two independent reads (text coordinates, page image) of the decision cells, plus a monotonic-by-size check to surface shifted columns and misprints.
  - Compare tables with each other, not only with the print: a 2-stage table that repeats the 1-stage numbers, or differs from the older edition by a constant factor, is marked suspect even when both reads agree. Two reads prove the transcription, not the catalog.
  - Look up how an earlier card judged the same table for sibling sizes and follow it; otherwise one series ends up holding values from two standards.
  - Carry a printed footnote condition ("at output ≤ 100 rpm") into the item name on every page that prints it, and check the page list mechanically.
  - List our order-number ratios that the catalog's ratio line lacks.
- **Apply card:** series without specs often have model pages switched off, so model URLs redirect to the series. Turn the pages on with the fill, and gate title/description/sitemap for the new pages.
- **Put readability of the filled pages in the apply card, not in a follow-up.** Correct values can still render badly, and each point found later adds a card before the demo. Open one model page and one series page per item shape yourself, and gate:
  - **Units:** every measured value shows its unit on the model page. Text-typed values (`≦2`, `≧95`) can lose the unit that the comparison table prints in its header. Run a site-wide census of number-only cells without a visible unit and sort them by cause: hidden by the renderer, never stored, or a table header split wrongly between name and unit. Add a missing unit only from the maker's table header.
  - **Derived card lines:** code that recognises keys by pattern (ratio and torque ranges) does not know a new key shape, so the new series silently has no range line.
  - **Order:** model rows sort by size, not as text (120 before 44).
  - **Intro prose:** backlash, lubricant and model lists above the table match the new cells, on sibling families that share the same old sentence too.
  - **Titles:** no duplicates once the model pages are on, including a model named like its family.
- **Final-check card:** sample the newly filled cells separately; they have no old value to compare with.

## Review gate (before any apply card)
- Pre-measure the raw CSV yourself before the review run: count `found ⊂ quote` with NFKC/whitespace normalisation, and count 확정 rows per source URL. A summary claiming "quote match n/n" while the found-value column is composed text means the checker compared a hand-picked fragment.
- Sample ≥30 fix candidates (or all), **stratified by source URL** — a few download pages can back hundreds of rows, so one misread page fails them all. One wrong row → send back to re-judge every 확정 row resting on the same source. Name the series to redo (including their "same" rows when the source itself changes), require the rest of the CSV to stay byte-identical, and give the fetched source URLs in the card file so the worker does not repeat the search.
- **"Not on the official page" is not evidence the current value is wrong.** Check the same vendor's other official pages (history/연혁, download library, discontinuation table) before accepting a correction; an intro page omitting a predecessor name while the history page states it is the typical false fix.
- Values that differ inside one source (two room numbers on the same company site) are 충돌; the card must not choose one.
- When the first research card in a batch is sent back for a tooling defect, comment the same checklist onto its still-running siblings so they self-check before requesting review.
- The apply card re-fetches every source at apply time and inserts only rows whose value is unchanged.

## Apply card (after the gate)
- Table every 확정 row into exactly one bucket — inserted / already same / gate-failed / excluded-by-rule (name the rule) — with the sum = 확정 n/n. Use existing seed paths only; anything needing a new key, page or business choice is listed for the user, not invented.
- **"Cannot find the target" is a claim to disprove before excluding.** Look the legacy file up in the approved seeds that already map legacy files to entities: same file name first, then same stem with another extension. A worker excluded 232 broken-doc rows as "board page, no brand"; the existing mapping placed 230 of them.
- **"Already same as seed" compares every stored field** (dates, successor, official text), with the normalisation written down (NFKC, whitespace). Comparing two of three fields hid 4 rows whose text differed; those go to a "seed differs" list and the seed is not changed.
- **Measure screens only after a warm-up request and a ~20 s wait.** Stale-while-revalidate pages return the old value on the first request after a cache purge, and two back-to-back requests can both be old, which reads as a failed apply.
- **The screen check samples from all inserted rows, not from rows already known to be visible.** Report structural invisibility as a count (rows stored but rendered nowhere, e.g. links to models on series without model pages) and treat it as a separate design decision.
- **Foreign-language spec values:** translate only through a glossary file (`ja,ko,근거` with source quote + URL), longest-match first; numbers, Latin, model codes and unit symbols stay as is; any kana/kanji left → hold the row. Mechanical check per row: strip glossary pairs from original and output; the remainders must be byte-identical. Symbols change only by an explicitly listed single exception (e.g. `・→·`). The reviewer reads every glossary line in context (a word like 「工程」 meant program steps, not "공정").
- **Footnotes:** for each inserted value, list the source cell's footnote markers (`*n`, `注n`, `※`) with the footnote text. Carry into the value those that change its meaning (a protection rating that excludes the shaft or drops with a reducer, a variant that is IP00); informational ones ("see manual", "single-phase also possible") stay out. Search the whole inserted set for markers, not only the row someone noticed.
