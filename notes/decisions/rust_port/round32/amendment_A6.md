# Round 32 amendment A6 v3 DRAFT (25 Nov 2026): stage 2a readings

**Status.** Draft for council round 3 (the last) (Sol + Opus), at most 3 rounds; per item AGREE or verbatim replacement.
After round 3 the more conservative text is applied. Stage 2a's build does not start before A6 freezes.

**Source.** The stage 2a tests-only child (`tests/test_round32_p2_stage2a.py`, red at `a6a4edeac`; header B1-B6)
named 16 points where the frozen texts (plan v4 sections 4, 6.2-6.6; A3, A4, A5) leave a choice that could change a
score, and bound a reading for each. A6 freezes those readings or replaces them. The tests' interface choices that
cannot change a score (field names, file layout) are not amendment text.

**History.** Round 1 (`advisor/round32_A6_sol_r1.md`, `advisor/round32_A6_opus_r1.md`): both AGREE on items 1, 2, 4, 5, 6, 8, 9, 10, 13, 14. Sol replaced 3, 7, 11, 12, 15 and added four items; Opus replaced 12, 15, 16 and added three. v2 uses seat text only; each item names its source; joins and conflicts are named.

**v3** (round 2: `advisor/round32_A6_sol_r2.md` DISAGREE 12, 17, 18, 19; `advisor/round32_A6_opus_r2.md` AGREE on all). v3 takes Sol r2's four replacements verbatim; item 18 now follows Opus's timing-set reading, which Sol r2 accepts with the override named. Every other item is agreed by both.

## Items

### 1. v1, AGREED by both

1. **Pack opened by a tag inside an arm** (plan 6.2 "Packs"; tags are rare: Diet Cola's Double Tag): the arm takes
   SkipPack.

### 2. v1, AGREED by both

2. **D's cap test** (plan 6.6 "fits 0.8 x the remaining cap"): forecast <= 0.8 x remaining cap.

### 3. Sol r1 replacement (Opus AGREE on v1; Sol adds the positive-allocation and shortfall condition)

> Search the integer caps 599 through 1 in descending order. At cap c, run `round32_p2_alloc.allocate(frames, c, c)` with the original allocation rules. Take the first allocation with at least one selected scoring work unit whose forecast fits at D = 32. Keep every zero-allocation stratum in the missing-data bounds. If no such allocation exists, report a timing shortfall.

### 4. v1, AGREED by both

4. **Forecast** (A4 item 8, as written): mean active seconds per timing unit x D/32 x allocated work units / workers x
   elapsed factor; with the frozen elapsed-factor definition this equals the timing batch's wall seconds x D/32 x
   (allocated units / timing units).

### 5. v1, AGREED by both

5. **K1's path** (plan 4.3 "buy it; use it at once in the shop"): the treatment uses BuyAndUse when legal, else
   BuyCard then UseConsumable on the bought card, in the same shop step sequence.

### 6. v1, AGREED by both

6. **`refused_recorded`** (A4 item 1 count): includes a treatment's refusal of a recorded RR78 decision; the table
   reports the two kinds separately.

### 7. Sol r1 replacement (Opus AGREE on v1; Sol adds the unsupported stop)

> For each arm, play from the qualifying state through game over or the `round_eval` of the last blind in the frozen horizon, whichever occurs first, subject to the frozen unsupported conditions. When either arm meets an unsupported condition, stop the pair and retain its full draw weight as missing for every requested in-horizon target. Requested cells identify results only. Stop at the final `round_eval` before CashOut.

### 8. v1, AGREED by both

8. **Mr. Bones save** (A4 item 3): detected when the run reaches `round_eval` with chips below the blind's target.

### 9. v1, AGREED by both

9. **K4's use** (plan 4.3 "before the first play or discard of the next blind, try U_T once on visible targets"):
   one try, at the first hand decision of the next blind, before P32 acts, on the dealt hand; no later try.

### 10. v1, AGREED by both

10. **Face-down play** (A4 item 2): the shortest tuple the engine accepts (`Game.check`), then lexicographic
    displayed positions.

### 11. Sol r1 replacement (Opus AGREE on v1; Sol checks the active Ox after SelectBlind, as A3 item 6 says "active")

> Use an exact `most_played_poker_hand` at a shop anchor immediately after a Boss and after the engine's simulated Boss-end update. At The Ox, inspect the active blind after SelectBlind resolves and before any hand preview or action can use the hand value. If The Ox is enabled and the value is inexact, or its enabled status cannot be established from the modeled state, stop the pair with reason "private history". A disabled Ox does not require the value.

### 12. Sol r2 replacement (round 2: Opus AGREE on v2; Sol replaced it)

> Determine the scoring disposition under the frozen clauses before formatting its reason. At the dispatcher, preserve the stage 1 checker reasons “reconstruction gap” for a missing or unequal required input or check, “unsupported” for shape and other map `Unsupported` refusals, and “private history” for the frozen private dependencies. Keep the map message as diagnostic detail for a normalized refusal. Use “control lacks RR78” under plan 6.2 when the required replay gate has failed or is incomplete. At pair level, use “private history” for A3 item 6 and A5 failures and “control refusal: <guard>” for a refused required control action. Preserve the map message for a pair-level map refusal. Use “outside horizon” only on the affected cell, without changing pair status. Other pair reason strings are reporting choices and follow the stage 2a reference where it specifies them.

### 13. v1, AGREED by both

13. **K2's T\*** (plan 4.3 "at each pick: the Planet of T\* first"): T\* is recomputed from the displayed hand table at
    each pick.

### 14. v1, AGREED by both

14. **K9 and L_S ties** (plan 4.2): L_S list order, then displayed pack order, as frozen; no other tie-break.

### 15. Sol r1 replacement's first sentence, then Opus r1 replacement (join: Sol adds no inherited handles; Opus names the mechanism and the denied roots, including the dispatcher's units file)

> Start each scoring worker with only its declared stdin and output channels and no inherited handles to source artifacts.
>
> 15. **Worker file denial** (plan 6.2, A4 item 9). Each scoring worker installs the denial before it reads stdin. It
> refuses with PermissionError every open (builtin and `io.open`, `os.open`, and through them gzip and pathlib) and
> every listing (`os.listdir`, `os.scandir`, and through them `os.walk`, glob and pathlib iteration) of a path that,
> after resolving symlinks, `..` and relative parts, lies under a denied root. The denied roots are at least the
> Phase 1 capture store, the replay fixtures, the archive and Phase 1 result files the dispatcher joins, and the
> dispatcher's own units file, allocation log and output folder. The denial guards against accidental reads by the
> project's own code. It is not a sandbox, and the descriptor allowlist (A4 item 9) remains the primary barrier.

### 16. Opus r1 replacement (Sol AGREE on v1; Opus corrects v1, which contradicted the test header: the null rule is rule and candidate None)

> 16. **Null-rule identity (Q1).** The brief's "candidate replaced by the recorded first decision" is the null rule:
> rule and candidate None. The treatment then executes no candidate action and no rule-keyed route (no K12 direct
> exit, no opened-pack replacement, no K4 use) and follows the control's route, so both arms produce identical traces,
> results, exit cash and counters for every draw, and the cash difference is 0. A candidate equal to the recorded
> action is not the null rule (the treatment would attempt that action twice).

### 17. Sol r2 replacement (round 2: Opus AGREE on v2; Sol replaced it)

> Charge each Phase 2 launch in active host wall seconds from its first worker spawn to its last worker's end, excluding time paused on battery. Sum those charges across every Phase 2 launch on the host, including timing and interrupted attempts, against the hard cap. D fits when its forecast is at most 0.8 times the hard cap remaining after those charges. Sum run-mode launch charges against the separate limit of 1.5 times the logged scoring forecast. At the earlier limit, stop dispatch, terminate in-flight work, and retain unfinished allocated units as missing. Record per-worker active seconds for the timing receipt and diagnostics.

### 18. Sol r2 replacement (round 2: Opus AGREE on v2; Sol replaced it)

> Replace A4 item 8's timing selection with the first 20 work units from the full-cap allocation whose anchors pass `prepare`, or all passing units if fewer. Run `prepare` on every anchor in that allocation before selecting the timing list. Keep A4's cross-rule hash order. If no unit passes, report a timing shortfall and retain allocated weight as missing.
>
> Time the frozen list at D = 32 with both arms and banks and the scoring launch's planned host and worker count. Require a complete receipt binding the list, host, worker count and timing settings, with finite positive measured batch wall time and summed worker active time. An interrupted or unaccounted unit leaves the receipt incomplete. Charge elapsed time for interrupted attempts under item 17. Withhold timing outcomes and rerun the draws for scoring under the logged D.
>
> For every candidate allocation, count all allocated work units in the forecast, including those that fail `prepare`. After a shrink, run `prepare` on each newly selected anchor before dispatch. Keep the receipt and timing list fixed. Log anchor refusals with their reason and keep their weight missing under plan 6.5. Use the receipt's host and worker count for scoring.

### 19. Sol r2 replacement (round 2: Opus AGREE on v2; Sol replaced it)

> Outside RR78, after a supported candidate sequence, replay the recorded first decision in treatment only if the engine accepts it and any required debit is at most the cash displayed in the current treatment state. Use the current rebound offer's price or the current reroll debit, with a free reroll treated as no debit. An action with no debit needs only the legality check. Apply A4 item 1 when the affordability or legality check refuses the action. If a required public price or action fact cannot be reconstructed, retain the pair as missing. The control and item 16's null treatment follow the control replay route. RR78 keeps its frozen guards, including the $25 reserve.

### 20. New. Sol r1 item 19 (resume binding and isolation failures)

> Before scoring, bind the implementation, frozen allocation and work-unit inputs, both banks, D and the logged forecast and caps to the output. On resume, reuse only complete units with the same binding and rerun unfinished units within the remaining budget. Refuse a changed binding outside a reviewed amendment. An isolation assertion stops Phase 2 and is reported as a run failure.

### 21. New. Sol r1 item 20 (blind progression and relabeling)

> Bind each blind's ante and slot at entry and require the next cell in the frozen horizon. Attribute its `round_eval` to that entry cell. If an ante repeats or a blind is relabeled so the target cannot be identified, mark the paired draw unsupported. Game over on a valid path leaves later in-horizon targets as failed reach-and-clear.

### 22. New. Sol r1 item 21 (known absence versus unknown targeting)

> Apply each pack selector to its current public state at every pick. For K7, recompute the pool-based fit after each pick. Skip a pack or keep K4's Tarot unused when the visible state establishes that no legal eligible choice exists. If a required public targeting fact is unknown and could change the selected action, stop the pair as unsupported and retain its draw weight as missing.

