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

## Review gate (before any apply card)
- Pre-measure the raw CSV yourself before the review run: count `found ⊂ quote` with NFKC/whitespace normalisation, and count 확정 rows per source URL. A summary claiming "quote match n/n" while the found-value column is composed text means the checker compared a hand-picked fragment.
- Sample ≥30 fix candidates (or all), **stratified by source URL** — a few download pages can back hundreds of rows, so one misread page fails them all. One wrong row → send back to re-judge every 확정 row of that card.
- **"Not on the official page" is not evidence the current value is wrong.** Check the same vendor's other official pages (history/연혁, download library, discontinuation table) before accepting a correction; an intro page omitting a predecessor name while the history page states it is the typical false fix.
- Values that differ inside one source (two room numbers on the same company site) are 충돌; the card must not choose one.
- When the first research card in a batch is sent back for a tooling defect, comment the same checklist onto its still-running siblings so they self-check before requesting review.
- The apply card re-fetches every source at apply time and inserts only rows whose value is unchanged.

## Apply card (after the gate)
- Table every 확정 row into exactly one bucket — inserted / already same / gate-failed / excluded-by-rule (name the rule) — with the sum = 확정 n/n. Use existing seed paths only; anything needing a new key, page or business choice is listed for the user, not invented.
- **"Cannot find the target" is a claim to disprove before excluding.** Look the legacy file up in the approved seeds that already map legacy files to entities: same file name first, then same stem with another extension. A worker excluded 232 broken-doc rows as "board page, no brand"; the existing mapping placed 230 of them.
- **"Already same as seed" compares every stored field** (dates, successor, official text), with the normalisation written down (NFKC, whitespace). Comparing two of three fields hid 4 rows whose text differed; those go to a "seed differs" list and the seed is not changed.
- **The screen check samples from all inserted rows, not from rows already known to be visible.** Report structural invisibility as a count (rows stored but rendered nowhere, e.g. links to models on series without model pages) and treat it as a separate design decision.
- **Foreign-language spec values:** translate only through a glossary file (`ja,ko,근거` with source quote + URL), longest-match first; numbers, Latin, model codes and unit symbols stay as is; any kana/kanji left → hold the row. Mechanical check per row: strip glossary pairs from original and output; the remainders must be byte-identical. Symbols change only by an explicitly listed single exception (e.g. `・→·`). The reviewer reads every glossary line in context (a word like 「工程」 meant program steps, not "공정").
- **Footnotes:** for each inserted value, list the source cell's footnote markers (`*n`, `注n`, `※`) with the footnote text. Carry into the value those that change its meaning (a protection rating that excludes the shaft or drops with a reducer, a variant that is IP00); informational ones ("see manual", "single-phase also possible") stay out. Search the whole inserted set for markers, not only the row someone noticed.
