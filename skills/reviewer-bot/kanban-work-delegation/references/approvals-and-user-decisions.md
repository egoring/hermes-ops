# Approvals, spending and recording user decisions

Depth for step 7 of SKILL.md (Let the human approve side effects).

**Batch the user's hands-on checks into one session.** When a new feature needs the user
to do something himself (send a chat command, register a key, eyeball one message), do
not ask him per card. Build it so it works without him, with the feature off by default
and a test double in the card's criteria. Then append his steps to the final acceptance
script and tell him they are queued there. He wants "build it all, then check once".

**Do not automate spending of a limited resource on a guessed schedule.** A cron or retry
loop that keeps spending quota (API credit, free-tier generation, GPU hours) is itself a
spending decision. Propose it with its trigger and cap, and arm it only after the user agrees.
Never base it on an unverified assumption such as "quota refills at 00:00 UTC". When the user
says he will check the quota himself, pause the cron, kill any run it already started (and
that run's children), confirm with `ps`, and report the row and cost delta that run produced.
An explicit event-triggered request ("submit X as soon as the pending one finishes") is that agreement, even under a standing "no auto-submit cron" rule. Record it as a one-time override. The worker extends the guarded script and writes fake-backend tests. You run those tests and one live read-only dry-run yourself, then arm the cron at once, because the trigger can fire any time. Do not wait for the dispatched review to arm it. Pause the cron if that review finds a 🔴, and remove it after it fires. The submit-specific recipe is in the project-competition-lifecycle skill, code-agent-eval-harness reference, §6b.

**A decision that conflicts with a source you flagged stays open until the user names the governing source.** When his answer matches one of two conflicting official statements (a mail vs the main page), ask which one rules before you push the value into cards, docs or skill notes. If he says he has asked a third party ("문의 남겼으니 냅두고"), mark the item "unconfirmed" everywhere: post a correction comment on every card you already instructed, and keep the safe default (run longer, do not rewrite dates). Do not apply your own recommendation to it.
When he later confirms the value, ask first whether he means the exact boundary ("11/1 24:00 = 11/2 00:00?"). Then resolve it everywhere in the same turn. Send a doc card for the rest, carrying the exact replacement lines and a grep criterion: no "unconfirmed" or old date left. Keep the protected-file line off the headless card; apply it yourself only after his approval. Also update any operational constant tied to it (an alert window) and your skill notes. Keep a safety margin past the confirmed end for uptime.

**Resolve a terse numbered reply ("2,3번으로 진행") against every list the user just saw, not only your own last reply.** Workers and dispatched reviews tag him directly with their own numbered options, such as "1 stop / 2 override the gate / 3 change the design". Before acting, run `show` on the cards that finished since your last turn. If two lists fit, say which one you read it against in the first line and ask him to confirm before you create cards. A guess against the wrong list builds a plan he did not choose.
**"Keep going until it's done" ("될때까지 진행해줘") or "proceed with this first" over a multi-stage plan does not pre-approve its spend stages** (TPU/GPU pushes, dataset uploads, submits). Keep each spend behind its own ask, stating its cost and the gate it follows. If you do read such a reply as covering a spend, say so in the first line of the reply and ask him to confirm. Write it as a conditional on the card, never as settled. The user later restated "push and submit only after my approval" and revoked a pre-approval recorded this way.
**When he asks for a final check before a side effect ("최종점검 후 진행해줘")**, use this order:
1. A prep card does everything except the side effect: metadata, diff, runbook, with no upload and no push.
2. Review it.
3. A fable card follows as the prep card's child.
4. Create the side-effect card only after reading the report: zero must-fix items means go; anything else goes back to him first.
Do not pre-create the push card as a child of the fable card. It would release on the report's mere completion.
**When the final check is requested after implementation cards already started**, the check covers the plan, not a gate in front of it:
- `link <fable card> <card>` for every card that has not started yet, so the report gates it; check `show <card>` → parents.
- Running cards keep running (a worker-held card gets comments only). Say so in the reply, state why that is acceptable (local, reversible) and offer a "stop at the current step and schedule" comment if he wants a hard gate.
- Hold protected-file edits (AGENTS rule lines) until after the report; put the draft in a file the checker reads.
- Facts you discover while the check runs go to the fable card as "verify independently" comments, not as verdicts.
- A pre-approval such as "결과 오면 추천대로 진행" covers the report's fixes only: record it on the fable card, and still ask for rule breaches, irreversible steps, gateway restarts and approval-prompt edits.

**"Decide overnight as you recommend" ("새벽동안 결정할 사항이 생기면 추천대로 진행해줘"): turn it into a written policy plus two crons before you end the turn.** You cannot stay awake, and a fresh cron session knows nothing of the chat, so the delegation is only as good as the file it reads.
1. Scope it in the reply. List what can actually need a decision before morning: a worker block caused by a spec/measurement-design error, or a pre-registered verdict that triggers a planned follow-up card. Exclude submits, GPU/quota spends, threshold changes and rule breaches, and say so. A delegation of "decisions" is not the submit word, and slot mistakes cannot be undone.
2. Write `cache/<project>/night_policy_<date>.md`. It holds:
   - the user's words and the expiry time;
   - the in-scope cards with their pre-registered bands;
   - one action per situation:
     - spec-design error → a correction comment with numbers derived independently of the observed value, then `unblock`;
     - fixed verdict reached → accept it as is;
     - resource or rule question → leave it for the morning;
     - "proceed" verdict → create the follow-up design + coder cards from a template whose thresholds you fix now;
   - the bans: worker-held cards get comments only; no second block (comment instead, to avoid triage); no @-tags during quiet hours;
   - a shared `night_<date>.md` log with one line per action, so later runs do not repeat a decision;
   - a ≤5-line final output.
3. Create a recurring agent cron (`every 2h`, `repeat` sized to reach the expiry, `deliver=local`, `workdir=<project>`) whose prompt says to read and follow the policy file. Judgement is needed here, so an agent job is right. The no-agent script rule is for unattended submits.
4. Create a one-shot cron at the end of quiet hours, delivered to the thread. It reads the night log, the board and today's UTC submit count, tags the user, and lists the pending decisions (submits first) with recommendations.
   - Write the submit recommendation as a rule over card state ("recommend the newest reviewed zip of each final-slot side; name any older zip it supersedes"), not as a fixed file name. A name fixed at night goes stale when a card is approved between the report and the user's reply, and the report then recommends a zip that can never be a final pick. When the user answers the report, re-derive the pick before submitting.
5. Comment the delegation verbatim on every in-scope card, so workers and dispatched reviews see it. Then confirm both jobs show `active` in `hermes cron list` before replying.

**An approval posted as a comment can miss the run it was meant for.** A card in `review_requested`/review can be completed by the dispatched review run minutes after your "사용자 승인: …" comment, and nothing then executes the approved work (the review only judges the submitted checklist). After posting, re-check `runs <id>` at the next turn; if the card reached `done` without acting on it, say so to the user and carry the approved step into the next card's body (quote the approval and its scope) instead of reopening the done card.

**Re-check `runs <id>` before telling the user a card is "in progress".** A CPU card can finish and be reviewed within 15–20 minutes. A status claim made from a check several turns old misleads every decision he makes next.

**Write a user decision into the project work log in the turn it is made.** When he relaxes
a criterion or a standing rule (accepting a missed floor, dropping a one-shot held-out),
open a small helper card that appends a `user decision (override): <what>, basis: <numbers,
card>` section verbatim and commits it. A decision recorded only in a card comment is
invisible to the next audit and gets flagged as a rule violation.
