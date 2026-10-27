# slot01 pre-registration (DRAFT: not approved, not frozen; the owner reviews before anything trains)

Drafted 28 Oct 2026 from the teacher01 close-out (entry 33; notes/decisions/advisor/teacher01_gate_closeout.md
section 4). The owner chose this experiment on 28 Oct. Nothing here trains until the owner approves it and it is frozen
(sha256 and commit in a row of `notes/decisions/slot01_campaign.tsv`); later changes are dated amendment rows, each
with the owner's recorded answer before it takes effect.

## Question and hypothesis
teacher01's clones copied the lookahead's hand play into run10's network and landed 1 to 2 blinds below run07 + C.
Two measured holes: the network has a per-slot score (the scored menus) for only about 4 of about 205 legal plays
and 3 of about 194 discards per decision, and the teacher's choice falls on an unscored slot in about a quarter of
its plays and discards, where the clones agree 1 to 5% of the time; and the clones' play-or-discard choice does not
follow the teacher's on the decisions where the teacher has a preference (searched non-tie agreement 0.302 for both
seed-1 clones).

**Hypothesis:** a policy that scores every hand-play slot from that slot's own cards copies the teacher's choices
where the current network cannot, and the copy + C beats run07 + C on the panel.

## Recipe (one change from a named baseline)
**Baseline:** teacher01's amended cloning recipe (amendment 1): `train_bc.py --data runs/teacher01_data --lr 3e-3
--epochs 70 --keep-best`, run10 encoding, ScoredMenuPolicy (64x64 Tanh, five menu weights), vf-coef 0.5, batch 256,
10% of games held out by seed. Its seed-1 copy is `teacher01bca_s1`.

**The change: a per-slot scoring head** (`SlotHeadPolicy`, a subclass of ScoredMenuPolicy). In the hand-play phase
the action table is the PlayHand combos of the hand in a fixed order (sizes 1 to 5, lexicographic), then the same
combos as Discards, then swaps and sorts. For a hand of h cards (1 to 8) the slot-to-cards map is therefore fixed
and is stored as a buffer per h. For each PlayHand and Discard slot the head builds:
- the selected cards' rows of `obs["hand_card"]` (8 x 15), pooled: sum and max over the selected cards (30);
- the number of cards (1) and the kind, play or discard (2);
- the slot's five menu channels (`menu`, `menu_high`, `menu_hidden`, `menu_discard`, `menu_discard_ratio`) (5);
- the policy's latent vector for the decision (64), so the slot is scored in the context of the hand, blind,
  jokers and counters.

A small shared MLP (102 -> 64 -> 1, Tanh) gives one extra logit per slot, added to the existing logits:
`logits = action_net(latent) + menu bias + slot_head(slot features)`. Every other slot and every other phase gets
no extra term. The extra term is 0 where the map does not apply: a hand larger than 8 cards (the observation holds
8 rows), or a table whose plays do not match C(h, 1..5) (counted and reported). Its last layer starts at zero, so an
untrained slot01 network equals the baseline network. The critic and everything else are unchanged.

Data, seeds and training as the baseline: `runs/teacher01_data` (435 TEACH games, 29,198 decisions, as recorded),
`train_bc.py --policy slot --lr 3e-3 --epochs 70 --keep-best --seed K --out runs/slot01_sK`, K = 1, 2, 3.

## Primary result and verdict rule
Per panel seed (300, offset 100000, greedy), slot01_sK + shop C minus the recorded run07_sK + shop C, K = 1, 2, 3,
mean with 95% CI. **IMPROVES** if every seed's CI is above zero; **WORSE** if every one is below; otherwise no
measured difference. No seed dropped.

**Gate before seeds 2 and 3** (stated now, as amendment 1's): slot01_s1 + C minus run07_s1 + C at or above -0.5:
clone seeds 2 and 3 and apply the rule; at or below -1.0: stop, report seed 1, no further seeds; between: back to
the owner. One seed: the frozen clones spread 1.1 blinds across seeds, so the gate can only stop a clear failure.

## Secondary readouts
1. slot01_sK + C minus teacher01bc_sK + C (same seed, paired), and slot01_s1 minus teacher01bca_s1 (the baseline's
   seed-1 copy): what the head adds over the same data.
2. Held-out agreement on hand play, reported four ways: exact; on searched non-tie decisions (the teacher's two
   options differ in value); on the teacher's plays and discards that fall on slots with no menu feature; and the
   play-or-discard error weighted by the recorded value gap `|v_discard - v_play|`. (The held-out figure of the kept
   epoch is optimistic, as in amendment 1.)
3. Teacher labels on each slot01 copy's own panel states (record_teacher.py --prefix EVAL, 50 games, the student
   acts): agreement off the teacher's distribution.
4. Hand-play diagnostics on panel seeds 100000-100049, own shop (as teacher01 readout 8): best combo on offer,
   discards per blind, cards per discard, non-clearing plays with a discard and a hand to spare.
5. Games ending by Ante 2 and by Ante 4; Ante 5+ share; mean of the three copies minus run07's three, per panel seed
   (with the recipe-level caveat of about +/-0.4).
6. Data size: one more seed-1 copy trained on both recorded batches (`runs/teacher01_data` and
   `runs/teacher01_data2`, 870 games), panel + C against slot01_s1 + C, paired. Reported, not part of the rule.

## Monitoring and stop rules
- Cloning: held-out agreement per epoch (exact and hand play); train minus held-out reported; no stop rule.
- The gate above is the only stop.
- Before any clone trains, a test that the slot map reproduces `env.action_table` for every hand size met in the
  recorded data and on panel seeds, and that an untrained slot01 network gives the baseline's logits exactly.

## Expected cost on the Linux box
Tooling about 1 to 2 days of thread time (new policy class, its tests, `train_bc.py --policy`, registration in
`scripted_shop.py` and `reevaluate.py`). Clones a few minutes each (to be measured: the head adds per-slot work).
Gate panel about 35 min on 6 workers; two more panels about 1 h 10 min; readouts 3 and 4 about 3 h; readout 6 one
more clone and panel, about 45 min. About a day of box time in all.

## Risks stated now
- The lookahead's discards rest on two-draw lookahead statistics no slot feature carries. The head may lift play
  agreement a lot and discard agreement little. If the panel still trails run07 + C, the limit is the discard
  decision, and the next lever is the loss (weight the play-or-discard choice by the value gap) or more data.
- 29% of hand-play labels are the teacher's tie-breaks toward playing. A better-fitting network copies that habit
  too (amendment 1's lesson); readout 2's non-tie and value-weighted figures are there to see it.
- Hands larger than 8 cards get no slot term; their share of decisions is reported.

## Open choices for the owner (before freezing)
1. Three seeds with the seed-1 gate as above (recommended), or three seeds with no gate.
2. Readout 6 (both recorded batches, one extra seed-1 copy) in this pre-registration (recommended), or later.
3. DAgger: not in this pre-registration (recommended: decide after the verdict), or one round as in teacher01.
