# Round 32 choice of lever, Opus seat, round 3 (last)

Written 24 Nov 2026 by the Opus seat (claude-opus-5-5) against `round32/lever_brief_r3.md` (branch `round31`, commit
74c2fcc2f). I read both round 2 notes. Read-only work: no code edits, commits, games or Mac access. Scratch is in
`/tmp/round32_lever_opus/`.

## Summary

Round 3 adopts the substance of my round 2 blocking text for item 9: a Phase 1 ceiling limited to the estimator's
reach, a plan floor with the measured mean effect, and an "unresolved: pays beyond the estimator's horizon" status that
keeps early deck-building classes from being closed as failures. Sol's round 2 blocking points (item 4's decision-state
artifact and item 8's same-blind credit and displaced-action control) are also in. I have no blocking objection.

I found five gaps. None blocks, because under the brief's own wording each one ends in "unresolved" or "not
failed", never in a false "failed". Each needs a sentence in the frozen text, given below. The first one corrects my own
round 2 note.

## Recomputed

Scripts in `/tmp/round32_lever_opus/`: `r2_sample.py`, `r2_reach.py` (rerun today, same output as round 2), and the new
`r3_order.py`.

- **Sample (item 2).** 1,655 games on 599 deals, 544 / 542 / 569 by copy. The world is 1,000 deals x 3 copies. All 341
  Ante 8 Boss arrivals are in the sample (236 losses, 105 wins): 186 lie on the 500 sampled deals and 155 are extras.
  Design weights give 341 + 2 x 1,314 = 2,969, so dividing by the known 3,000 differs from the ratio estimator, as Sol
  said.
- **Floor (item 9).** 100 x 2.8 x 0.041 / sqrt(1000) = 0.3630 points (`round30/facts/trackS.md:180`).
- **Per-cell ceilings (item 9)**, world losses x conversion / 3,000 x 100 (`r2_reach.py`): Ante 8 Boss 7.87, Ante 7
  Boss 1.48, Ante 6 Boss 1.08, Ante 7 Big 0.60, Ante 5 Boss 0.44, Ante 6 Big 0.30, **Ante 8 Big 0.19 (37 losses)**,
  Ante 4 Boss 0.12, Ante 5 Big 0.08. Summed ceilings from a shop before Ante A, horizon 2 (to Ante A+1's Boss): A=2
  0.14, A=3 0.23, A=4 0.68, A=5 1.94, A=6 3.54, A=7 10.22.
- **Run order (item 10)** (`r3_order.py`). Under the brief's order (155 extras, then the 500 deals in hash order), the
  Ante 8 Boss census is complete only after the last sampled deal:

  | Deals played after the extras | Cumulative Mac hours (archived rate) | Ante 8 Boss arrivals played |
  |---:|---:|---:|
  | 0 | 0.48 | 155 / 341 |
  | 100 | 1.27 | 196 / 341 |
  | 250 | 2.38 | 242 / 341 |
  | 400 | 3.47 | 298 / 341 |
  | 500 | 4.30 | 341 / 341 |

  Playing all 341 arrivals first costs 1.04 Mac hours.
- **Costs (item 10).** Phase 1 replay at the archived rate is 4.30 Mac hours or 17.59 Linux hours; at Round 31's rate
  5.65 or 23.1. The extension is 1,345 games, 3.42 Mac hours. The headroom under the 6-hour Mac cap is about 1.7 hours
  before the identity batch and the recorder's overhead. Item 4 now adds a decision-state artifact at every shop and
  pack decision, and its overhead is unmeasured, so a capped stop is a real possibility.

## Items

**1. AGREE.**

**2. AGREE.** Design weights over the known 3,000, with the ratio-calibrated 2.0236 as a sensitivity, is a fair merge.
The prefix rule in item 10 below extends it.

**3. AGREE**, with one clarifying sentence (not blocking). Add: "The named cells are the readout's focus. Item 9's sums
run over every blind cell with losses, named or not." Ante 8 Big has 37 world losses and a 0.19-point ceiling and is
not named; Ante 4 Boss adds 0.12. Without the sentence, item 9's "losing cells" could be read as the named list.

**4. AGREE.**

**5. AGREE.**

**6. AGREE**, with one note for Phase 0 (not blocking). Each game counts once, at its first actionable decision. A class
offered in most shops (Planets, for example) then qualifies in Ante 1 or 2, where the within-reach ceiling at horizon 2
is 0.14 to 0.23 points. It cannot pass and goes to "unresolved" by construction, and Phase 2 scores nothing for item
7's first classes. Add to item 6: "Phase 0 may freeze an ante or state condition in each action rule's 'when it acts',
so a rule's first actionable decision can fall in Ante 4 to 7."

**7. AGREE.**

**8. AGREE**, with one clarifying sentence (not blocking). Sol's round 2 text treated Big Blind rows as unresolved if
only boss horizons are modelled; my round 2 ceilings counted every blind on the path to the horizon boss. Add: "A Small
or Big cell on the path to a horizon boss is within reach only when the estimator produces a reach-and-clear value for
that blind and passes the 0.70 AUC check on observed boards at that blind. Otherwise its losses count only in E_max
over all later cells." Round 24's AUC was measured at the boss (0.975) and at Small and Big (0.96 each,
`round24/results/results.md:26,41`), so this is reachable.

**9. AGREE**, with one sentence to close a status gap (not blocking). My round 2 text made a class unresolved when it
failed "the Phase 1 gate or the plan floor within reach". Round 3 keeps only the ceiling half. A class that passes the
Phase 1 gate and then lands below the plan floor in Phase 2 is not failed, unresolved or passing, yet item 12 needs a
status for it. Add: "A class that passes the Phase 1 gate but whose E is below the plan floor is *unresolved: effect
within reach below the floor*. Its row reports E with its deal-level interval and E_max over all later cells. The next
council may send it to a pilot only with a stated mechanism that pays beyond the horizon." Item 11's closure rule
already treats such a class as not failed, so the gap does not change the outcome.

**10. AGREE**, with a replacement for the run order (not blocking). My round 2 note said that playing the 155 extras
first left a complete Ante 8 census after a capped stop. That was wrong: 186 of the 341 arrivals lie on the sampled
deals, and the table above shows the census completes only at the 500th deal. A capped stop then makes "Ante 8 Boss
counts are exact" false, and the fixed weight 2 over 3,000 understates every other cell. Replace the first sentence
with:

> Play all 341 Ante 8 Boss arrival copy-deals first (about 1.0 Mac hour), then the other games of the 500 deals in
> hash order, so a capped stop leaves an exact Ante 8 Boss census and a hash-order prefix. On a prefix of k complete
> deals, each non-arrival game carries weight 1,000 / k in item 2's combined estimates.

This does not block, because item 9's missing-coverage clause sends a class on a capped run to unresolved, not failed.

**11. AGREE.**

**12. AGREE.**

## Blocking items

None. The five additions above (item 3's cell set, item 6's rule timing, item 8's reach, item 9's status gap and item
10's run order) should go into the frozen text. Each one, if left out, resolves to "unresolved" or "not failed" under the brief's existing wording.

VERDICT: AGREE
