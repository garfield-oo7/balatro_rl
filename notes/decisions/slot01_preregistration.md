# slot01 pre-registration

Approved by the owner on 28 Oct 2026 (chat: "Approved", to the three settings under "Settings"). Frozen: sha256 and
commit of this file in the `freeze` row of `notes/decisions/slot01_campaign.tsv`. Later changes are dated amendment
rows, each with the owner's recorded answer before it takes effect. Drafted 28 Oct from the teacher01 close-out
(entry 33; notes/decisions/advisor/teacher01_gate_closeout.md section 4), revised the same day after the advisor's
review (notes/decisions/advisor/slot01_draft_review.md).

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
- one-hot rank (13) and suit (4) histograms of the selected cards and of the cards kept (17 + 17): sum and max of
  the ordinal rank column cannot tell {2, 7, 9} from {3, 6, 9}, and the kept set is what the lookahead values when
  it discards (advisor review, 28 Oct);
- the number of cards (1) and the kind, play or discard (2);
- the slot's five menu channels (`menu`, `menu_high`, `menu_hidden`, `menu_discard`, `menu_discard_ratio`) (5);
- the policy's latent vector for the decision (64), so the slot is scored in the context of the hand, blind,
  jokers and counters.

A small shared MLP (136 -> 64 -> 1, Tanh) gives one extra logit per slot, added to the existing logits:
`logits = action_net(latent) + menu bias + slot_head(slot features)`. Every other slot and every other phase gets
no extra term (gated on the phase one-hot in `obs["global"]`). h is the number of cards in hand. With no discard
left the Discard block is absent and the swaps follow the plays; the map allows for that.

**Where the map does not apply, the term is 0.** When the hand-size setting is above 8 (Juggler, Turtle Bean;
`obs["global"][15] * 15 > 8`), jackdaw keeps a random 218 of the combos, the observation still shows 8 card rows,
and slot k is a random combo: indistinguishable from an 8-card hand from the observation alone. That is 1,781 of
the 17,527 recorded hand decisions (10.2%, mostly Antes 2 to 5; advisor review, checked). The share of decisions with
the head off is reported in training and on the panel.

The head's last layer starts at zero, so an untrained slot01 network equals the baseline network; the head is built
after the baseline's layers, so slot01_sK's trunk starts from the same weights as teacher01bc_sK's. `--keep-best`
selects on exact held-out hand-play agreement, as the baseline; the non-tie curve is logged, not used to select.
The critic and everything else are unchanged.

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
   epoch is optimistic, as in amendment 1.) **Predictions stated now**, so a null verdict is readable: if the head
   works as intended, seed-1 non-tie agreement rises above the baseline's 0.302 and agreement on zero-menu plays
   above 0.047 (teacher01bca_s1, advisor round 3).
3. Teacher labels on each slot01 copy's own panel states (record_teacher.py --prefix EVAL, 50 games, the student
   acts): agreement off the teacher's distribution.
4. Hand-play diagnostics on panel seeds 100000-100049, own shop (as teacher01 readout 8): best combo on offer,
   discards per blind, cards per discard, non-clearing plays with a discard and a hand to spare. Reference rows exist
   (data/jackdaw_ca0c061/hand_play_teacher01/). Two signatures stated now: best combo on offer (lookahead 100%,
   frozen clones 64-65%, teacher01bca_s1 83%) and the share of discards that throw five cards (lookahead 40%,
   frozen clones 97-98%, teacher01bca_s1 84%); the head should move both toward the lookahead.
5. Games ending by Ante 2 and by Ante 4; Ante 5+ share; mean of the three copies minus run07's three, per panel seed
   (with the recipe-level caveat of about +/-0.4).
6. Data size: one more seed-1 copy trained on both recorded batches (`runs/teacher01_data` and
   `runs/teacher01_data2`, 870 games), panel + C against slot01_s1 + C, paired. Reported, not part of the rule.
   Batch 2 is recorded (see Settings). Its
   held-out games differ from slot01_s1's, so the two copies' agreement figures are not paired.

## Monitoring and stop rules
- Cloning: held-out agreement per epoch (exact and hand play); train minus held-out reported; no stop rule.
- The gate above is the only stop.
- Before any clone trains, tests that: the slot map reproduces `env.action_table` at every recorded decision with
  the head on (a replay over the recorded games), including no-discard-left tables; the head is off exactly when the
  hand-size setting is above 8 and outside hand play; an untrained slot01 network gives the baseline's logits
  exactly; and slot01_sK's trunk initialisation equals teacher01bc_sK's.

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
- Hands with a size setting above 8 (10.2% of recorded hand decisions) get no slot term; their share is reported.

## Settings (approved by the owner 28 Oct)
1. Three seeds, K = 1, 2, 3, with the seed-1 gate stated under the verdict rule.
2. Readout 6 (one extra seed-1 copy on both recorded batches) is part of this pre-registration, outside the verdict.
   Batch 2 finished on 28 Oct (runs/teacher01_data2: 435 games, 29,014 decisions, teacher 12.96 +/- 0.37 blinds).
3. No DAgger in this pre-registration; decided after the verdict. (teacher01's matched-state readout found no
   compounding signature: agreement on the clones' own panel states 0.47 to 0.48, not below their held-out 0.40 to 0.46.)
