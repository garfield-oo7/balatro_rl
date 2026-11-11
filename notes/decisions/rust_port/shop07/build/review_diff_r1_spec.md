# shop07 build, review-diff round 1: Spec axis

Read-only review of diff `af4922b...HEAD`. The `VALUES` rows were not checked one by one against `joker_main_table.md`.

## (c) Implemented, possibly wrong
1. **Face-down cards in LH.** The plan wants unknown cards "treated as unknown, through a deterministic unknown-card representation" (plan :138-139). The build removes face-down cards and drops every table entry that touches one. Under The House, Wheel, Mark or Fish, LH can therefore never play or discard those cards. That shrinks the action set; it is not a representation. The freeze review should accept this explicitly, or the build should use a placeholder card.
2. **NOPEEK seeding** "from (deal, decision index)" (:130). Each decision gets 10^5 counter seeds, and nothing asserts it stays inside them. An overflow would reuse seeds across decisions. Add an assert.

## (a) Missing or partial
1. "Antes 1-4 of every LH game identical to arm A's" (:140-141): only one deal (797013) is tested. `shop07_check validity` has no panel check against G0.
2. "choose the swap by the moving joker's instance id" (:79-80): `fire` picks by position and checks the sort_id only after the step. Safe, because the final order is asserted.
3. "firings and swaps per game by ante; copy jokers' targets before and after" (:118-119): the readout gives per-ante totals, not per-game rates, and reduces copy targets to a count of copies that copy nothing.
4. "the build checks it with the engine scorer" (:199): the Q2 board (147 vs 126) is checked only on the surrogate.

## (b) Not asked for
1. LH's `no_visible` fallback keeps the network's choice. The plan says the lookahead "replaces" every PlayHand or Discard (:125-126).
2. For copies 2-3, G0 compares events, hand_events and visits byte for byte. The plan asks for "blinds, outcome, steps, wins" (:94). This is stricter than the plan.
3. "only when the resolved target is `blueprint_compat`" (:61-62): the build follows the engine, which never reads the flag. A test asserts the flag is true for every valued key, so S comes out the same. Record this at the freeze.

## Consistent with the spec
S/P/M/R, no-op order, copy chains, edition order, the step cap, NextRound re-resolution, the LH search fork, the canonical deck, validity, exposure, and the rescue denominator.
