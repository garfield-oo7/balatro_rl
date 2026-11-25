# Round 32 amendment A6 v1 DRAFT (25 Nov 2026): stage 2a readings

**Status.** Draft for the two-seat council (Sol + Opus), at most 3 rounds; per item AGREE or verbatim replacement.
After round 3 the more conservative text is applied. Stage 2a's build does not start before A6 freezes.

**Source.** The stage 2a tests-only child (`tests/test_round32_p2_stage2a.py`, red at `a6a4edeac`; header B1-B6)
named 16 points where the frozen texts (plan v4 sections 4, 6.2-6.6; A3, A4, A5) leave a choice that could change a
score, and bound a reading for each. A6 freezes those readings or replaces them. The tests' interface choices that
cannot change a score (field names, file layout) are not amendment text.

## Items (each: the reading the tests bind; the clause)

1. **Pack opened by a tag inside an arm** (plan 6.2 "Packs"; tags are rare: Diet Cola's Double Tag): the arm takes
   SkipPack.
2. **D's cap test** (plan 6.6 "fits 0.8 x the remaining cap"): forecast <= 0.8 x remaining cap.
3. **"Valid allocation" when shrinking** (A4 item 8): `round32_p2_alloc.allocate` at the common integer cap, and the
   resulting forecast fits at D = 32. The search runs over integer caps directly (599, 598, ...), never through a
   floating-point fraction, so every integer cap is reachable.
4. **Forecast** (A4 item 8, as written): mean active seconds per timing unit x D/32 x allocated work units / workers x
   elapsed factor; with the frozen elapsed-factor definition this equals the timing batch's wall seconds x D/32 x
   (allocated units / timing units).
5. **K1's path** (plan 4.3 "buy it; use it at once in the shop"): the treatment uses BuyAndUse when legal, else
   BuyCard then UseConsumable on the bought card, in the same shop step sequence.
6. **`refused_recorded`** (A4 item 1 count): includes a treatment's refusal of a recorded RR78 decision; the table
   reports the two kinds separately.
7. **Horizon play** (plan 6.4): each draw plays its full horizon (to game over or the round_eval of the horizon's last
   blind) whatever cells are requested; cells only label it.
8. **Mr. Bones save** (A4 item 3): detected when the run reaches `round_eval` with chips below the blind's target.
9. **K4's use** (plan 4.3 "before the first play or discard of the next blind, try U_T once on visible targets"):
   one try, at the first hand decision of the next blind, before P32 acts, on the dealt hand; no later try.
10. **Face-down play** (A4 item 2): the shortest tuple the engine accepts (`Game.check`), then lexicographic
    displayed positions.
11. **The Ox** (A3 item 6): `most_played_poker_hand` is exact at an anchor in the shop right after a Boss and after
    any simulated Boss end; a draw that reaches an active Ox blind without an exact value is unsupported, reason
    "private history".
12. **Reason strings** (reported only): "private history", "control refusal: <guard>", "outside horizon",
    "reconstruction gap", "unsupported shape".
13. **K2's T\*** (plan 4.3 "at each pick: the Planet of T\* first"): T\* is recomputed from the displayed hand table at
    each pick.
14. **K9 and L_S ties** (plan 4.2): L_S list order, then displayed pack order, as frozen; no other tie-break.
15. **Worker file denial** covers open, listdir and scandir under the denied roots.
16. **Null-rule identity (Q1)**: replacing the candidate by the recorded first decision makes the treatment's action
    sequence equal the control's; both arms then produce identical traces and results.
