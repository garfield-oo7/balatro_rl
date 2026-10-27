# Advisor note: slot01 pre-registration draft (read 28 Oct 2026)

Reviewed: `notes/decisions/slot01_preregistration_DRAFT.md` (28 Oct), against `advisor/teacher01_gate_closeout.md`
section 4, `advisor/teacher01_bc_panel.md`, notebook entry 33, `scripts/scored_menu.py`, `scripts/train_bc.py`,
`scripts/record_teacher.py`, `scripts/balatro_wrappers.py`, `scripts/honest_view.py`, `scripts/hand_features.py`,
jackdaw's `env/gymnasium_wrapper.py`, `env/action_space.py`, `env/observation.py`, and the last 15 rows of
`notes/decisions/teacher01_campaign.tsv` (readouts 8 and 9, 18:10Z). Diagnostics run here (read-only, one core,
`.balatro/bin/python -I`): a scan of all 435 recorded games in `runs/teacher01_data` (17,527 hand decisions) for
hand size, mask structure and label kind. No code was edited, nothing trained, the readout queue was not touched.

## Summary

1. **The head as drafted is silently wrong on 10.2% of the recorded hand decisions, and the draft's fallback cannot
   see it.** When the hand-size setting is 9 or more (1,781 of 17,527 hand decisions; Juggler, Turtle Bean and
   the like under shop C), jackdaw enumerates C(9+, 1..5) combos and `_subsample` draws a random 218 of them,
   sorted (`gymnasium_wrapper.py` lines 69-74, 283; `CARD_COMBO_BUDGET` = 218 from `balatro_wrappers.py` line 60).
   The table then has exactly 218 plays and 218 discards, the observation holds 8 card rows (`_build_obs` caps at
   `max_count`, line 249) and `entity_counts[0]` reads 8. From the observation the decision is indistinguishable
   from an 8-card hand, but slot k is a random combo, not the k-th combo of 8 cards. The one honest signal is
   `obs["global"][15]` (hand_size / 15). Rule to add: the slot term is zero whenever `global[15] * 15 > 8`; report the
   share of decisions with the head off (recorded: 10.2%, 1,306 plays and 475 discards, mostly Antes 2 to 5).
2. **Sum and max pooling of the card rows cannot tell a pair from two unpaired cards once three or more cards are
   selected.** The rank column is one ordinal (`rank_id / 14`), so {2, 7, 9} and {3, 6, 9} pool to the same sum and
   max. The lookahead's play is its best-scoring combo 100% of the time (readout 8), and the hand type is a function
   of the rank and suit multiset. Add fixed (no parameters) one-hot pooled counts: rank histogram (13) and suit
   histogram (4) of the selected cards, and the same for the cards left behind (the keep set, which is what the
   lookahead values when it discards: `baselines.py` `keep_sets`, lines 69-99). Decided before the freeze, this is
   still one change: the head.
3. The recipe is one change if three details are pinned: the head is built after `super().__init__` so the trunk's
   initial weights for seed K equal `teacher01bc_sK`'s (test: state dicts equal apart from the head); `--keep-best`
   keeps the baseline's criterion (exact held-out hand-play agreement) and only logs the non-tie curve beside it;
   and the slot term is gated by the phase one-hot (`global[1]` = selecting_hand) so other phases get exactly zero.
4. Verdict rule and gate: keep both, consistent with teacher01. Add pre-stated predictions for readouts 2 and 4 so
   that the likely "no measured difference" verdict can be read (head moved agreement but not blinds, or head moved
   nothing). Readout 6 is correctly outside the rule; add that it cannot start until batch 2 finishes (not started as
   of this review: `runs/teacher01_data2` does not exist) and that its held-out agreement is not comparable to
   slot01_s1's (a different held-out draw).
5. Open choices: (1) three seeds with the seed-1 gate; (2) readout 6 in, after batch 2; (3) no DAgger now.
6. Readouts 8 and 9 should enter the draft as the two cheapest signatures of the fit defect: best combo on offer
   (lookahead 100%, frozen clones 64 to 65%, amended 83%) and cards per discard (lookahead 4 cards 50%, 5 cards 40%;
   frozen clones 5 cards 97 to 98%; amended 84%). Pre-state the expected direction for slot01 on both.

## 1. Recipe and head design (question 1)

### Is it one change?

Yes, with the three pins in Summary item 3. Facts behind them:

- `train_bc.py` seeds torch (`torch.manual_seed(args.seed)`, line 118) then builds `MaskablePPO(ScoredMenuPolicy,
  ..., seed=seed)` (line 68). If `SlotHeadPolicy` creates its head after `super().__init__`, the trunk, `action_net`,
  value net and menu weights draw the same random numbers as the baseline, so slot01_sK and teacher01bc_sK differ
  only in the head. Readout 1 (slot01_sK minus teacher01bc_sK, paired) is then as tight as it can be. Test: build both
  policies with the same seed and compare every shared tensor exactly.
- `ScoredMenuPolicy.__init__` rebuilds the optimizer so the late parameter is trained (lines 46-47). The head's
  parameters must be in that rebuild too, and the optimizer in `train_bc.py` is a fresh Adam over
  `policy.parameters()` (line 133), so cloning is fine; the rebuild matters for a later PPO fine-tune. Test: every
  head parameter appears in `policy.optimizer.param_groups`.
- `--keep-best` selects on exact held-out hand-play agreement (`train_bc.py` lines 160-163), which the close-out
  showed tracks tie-break labels. Changing the criterion would be a second change. Keep it; log per epoch, beside it,
  the agreement on searched non-tie decisions (`v_play` and `v_discard` are in the data, NaN where not searched) so the
  write-up can say which epoch that criterion would have picked.

### Design

- **Slot-to-cards map per hand size.** Correct for hands of 1 to 8 cards: `_card_combos` (gymnasium_wrapper.py
  lines 76-87) enumerates `combinations(legal_cards, k)` for k = 1..5 over `card_mask`, which is all ones over the
  hand (`action_space.py` line 214); types are enumerated in ascending order (line 264), so PlayHand (0) then
  Discard (1). For h = 8 that is `tests/test_full_combo_table.py`'s 218 lexicographic combos, then 218 discards.
  The map must use `h = entity_counts[0]` (cards in hand, capped at 8), not `global[15]` (the hand-size setting):
  the data has 793 six-card and 381 seven-card hands under a hand-size setting of 8 (The Hook, deck exhaustion).
- **Zero-initialised last layer.** Sound. Only the last layer should be zero; its weight still receives a gradient
  on the first step because the features are non-zero, and the earlier layers start learning from step two.
- **Latent as context.** Sound; note it means the head's loss also shapes the trunk, which is the point.
- **Pooling.** See Summary item 2. Keep sum and max of the 15 raw columns (count of best-hand cards, debuffed
  cards, face-down cards and enhancements come through them), add the four one-hot histograms. Cost: about 34 more
  inputs per slot; the per-slot MLP stays small.
- **Fallback for hands above 8 cards.** As drafted ("a table whose plays do not match C(h, 1..5), counted and
  reported") it cannot work at inference: the policy sees the observation and the mask, never the table, and the
  mask for a 9-card hand is identical to an 8-card hand's (218 plays, 218 discards). Replace with the `global[15]`
  rule. Residual it does not catch: a hand of 9 with a setting of 8 (DNA's copied card). The replay test below
  counts it.

### Ways the head could be silently wrong, and the test for each

| Failure | Evidence | Test |
|---|---|---|
| Hand-size setting 9+ gives a random, sorted 218-subset of C(9+) combos; mask and card rows look like an 8-card hand | `_subsample` lines 69-74; budget 218; data scan: 1,781 hand decisions with `global[15]*15 >= 9`, all with `entity_counts[0] = 8` and 218 legal plays | Replay the recorded games (`tests/test_teacher_route.py::test_recorded_observations_replay_bitwise_in_a_fresh_env` shows how); at every hand decision assert: head active implies `[fa.card_target for PlayHand]` equals the map for h, and discards likewise; head off implies `global[15]*15 > 8`. Report the two counts. |
| Card rows out of step with `card_target` indices | Both come from `raw["hand"]` in order: `encode_playing_cards_batch(hand)` (observation.py line 1150) and `card_mask` over `len(hand)`; `honest_view.hide_in_base_obs` rewrites rows `[:n]` in the same order | In the replay, for each PlayHand slot compare `hand_card[idx, 0]` (rank / 14) and `[idx, 1]` (suit / 3) with the engine's `hand[idx]` |
| Sorting or swapping reorders the hand between observation and action | Idle types 15 to 20 are masked by `RunWrapper.action_masks` (balatro_wrappers.py lines 187-190) in the recording (`restrict` only tightens the shop phase, scripted_shop.py line 450) and on the panel | Assert no recorded `acted` or `label` falls on an idle slot (data scan: labels are all plays or discards, 13,410 and 4,117) |
| `discards_left = 0` removes the Discard block; slots 218+ are swaps and sells | action_space.py line 243; data: 919 eight-card decisions with no legal discard | The map test above must treat the Discard block as absent when `discards_left = 0`; the head's discard features on those slots are harmless because the slots are masked, but assert the masked logits are never read (SB3 sets them to -inf) |
| Head applied outside hand play | Card rows are zero outside hand play (data scan: 0 non-hand decisions with a non-zero row), menus zero, but the head's bias and the latent are not | Gate on `global[1] == 1` (SELECTING_HAND, `_PHASE_IDX`); test: slot term exactly zero on every recorded blind_select and round_eval decision |
| Face-down cards | Row blanked except column 7 (face_down) and 12 (position); `menu_hidden` flags the slot; 652 recorded hand decisions have a hidden flag | Not silent: the head sees both flags. Test: a hidden card's rank change leaves the slot features unchanged (as `tests/test_honest_view.py`'s swap test) |
| Debuffed cards | Columns 6 and 9 carry it | Not silent; no extra test |
| Table cut past 640 | Only UseConsumable entries follow the discards (77 decisions with legal slots at 452+, two consumables with card targets); plays and discards sit in 0..436 | The existing cut counter (`tests/test_recipe_readouts.py::test_table_cut_counter...`) suffices |
| Untrained network differs from the baseline | Zero-init claim | Test in the draft (logits equal); add the trunk state-dict equality test |
| Saved model does not load in the panel tools | `scored_menu.py` docstring: the class must be importable under its module name; `scripted_shop.py` and `reevaluate.py` need the registration the draft lists | `MaskablePPO.load` in a subprocess as `tests/test_scored_menu.py::test_policy_trains_the_menu_weight_and_survives_save_load` does |

## 2. Verdict rule, gate, readouts (question 2)

- **Verdict rule.** Same as teacher01's (`teacher01_preregistration.md` lines 38-41): consistent, keep. Say in the
  draft what it can and cannot resolve: each seed's CI is about +/- 0.5, so IMPROVES needs about +1 blind on all three
  seeds; a true +0.5 lands in "no measured difference". Readout 5 (copies mean, +/- 0.38 in teacher01) is the finer
  instrument and should be named as such.
- **Gate.** Keep. It compares against run07_s1 (11.21), the weakest run07 copy; state that. One seed can only stop
  a clear failure, as the draft says.
- **Pre-stated predictions, not stops.** The hypothesis has a mechanism half (the head scores slots the trunk could
  not) that the panel alone cannot test. Write down, before training, what readout 2 should show if the head works:
  on seed 1's held-out set, agreement on searched non-tie decisions above the baseline's 0.302, on teacher plays
  with no menu feature above 0.047, and the cards-per-discard distribution closer to the teacher's. If the panel
  says "no measured difference" these tell the two stories apart (head worked, discards still wrong; or head did not
  move agreement, so the class or the implementation is the limit).
- **Readout 2 as drafted** is right (exact, non-tie, uncovered slots, value-weighted kind error). Add: the share of
  held-out hand decisions where the head was off (hand-size setting 9+), since agreement there is the baseline's.
- **Readout 3** (EVAL matched states, 50 games per copy): keep; teacher01's own readout 2 on the frozen clones is in
  the running queue, so the comparison exists. The cost is about 1 h per copy on 2 workers; if the box is tight, seed
  1 first and seeds 2 and 3 after the panels.
- **Readout 4** (hand-play diagnostics): the reference rows for the lookahead, run07_s1 and the four clones are
  already recorded (`data/jackdaw_ca0c061/hand_play_teacher01/*.csv`), so only the slot01 copies need running (about
  1 min each, readout 8's log). Add cards-per-discard as an explicit column to compare (see section 4).
- **Readout 6** is kept out of the verdict as written ("reported, not part of the rule"). Two additions: it cannot
  start until the queue's batch 2 finishes (18 to 24 h estimated from 27 Oct 16:09Z; `runs/teacher01_data2` absent
  at review time), and if it beats slot01_s1 by its CI the honest reading is "data size is the next one-change
  experiment", not a slot01 result. Its held-out set is drawn from a longer seed list (`train_bc.py` lines 123-126),
  so its agreement figures are not paired with slot01_s1's; only the panel comparison is.
- **Missing, cheap:** clone wall time and panel steps per second (the head adds per-slot work; the draft says "to be
  measured", make it a row); the trunk-equality and phase-gate tests above; the count of decisions with the head off,
  on the panel as well as in the data.
- **Box sharing.** The readout queue holds 5 to 6 workers for most of a day. Tooling takes 1 to 2 days with no CPU,
  so the clones and the gate panel will likely follow the queue; if they overlap, size workers from
  `scripts/machine.py` and expect the 35 min panel estimate to stretch.

## 3. The three open choices (question 3)

1. **Three seeds with the seed-1 gate.** The gate costs nothing (the seed-1 clone and panel run first either way)
   and saved two panels in teacher01. Its weakness (one seed, 1.1 blind spread) is stated. Recommend as drafted.
2. **Readout 6 in this pre-registration**, with the timing and comparability notes above. The alternative, a
   separate slot02 on data size, would repeat the tooling and the panel for one extra copy. Recommend in.
3. **No DAgger now.** teacher01's defect was on the teacher's own states (agreement 0.30 on searched non-tie
   decisions, over- or mis-discarding), and DAgger addresses compounding on the student's states, which readout 3
   will measure first (disagreement on EVAL states against 1 minus held-out agreement). Decide after the verdict,
   as drafted.

## 4. Readouts 8 and 9 (question 4)

From the TSV row of 18:10Z and `data/jackdaw_ca0c061/hand_play_teacher01/`, 50 panel seeds, own shop:

- Best combo on offer: lookahead 661 of 661 (100%), frozen clones 64 / 65 / 65%, amended 83%, run07_s1 68%. The
  per-slot head targets exactly this number. Pre-state: slot01 copies above the amended clone's 83%; if they stay
  near it, the head did not add a route the trunk lacked.
- Cards per discard (1 to 5): lookahead [0, 14, 33, 252, 201] (4 cards 50%, 5 cards 40%); frozen clones
  [0, 0, 0, 10-11, 416-425] (5 cards 97 to 98%); amended 84% five-card. The clones learned "discard five", a
  structural habit the head can express because count and the kept cards are slot features. Add the distribution
  to readout 4 and pre-state the direction (five-card share falling toward 40%).
- Discards per blind: lookahead 2.37, frozen clones 2.90 to 2.94, amended 2.33. Non-clearing plays with a discard
  and a hand to spare: lookahead 54%, frozen clones 18 to 24%, amended 42%. The teacher often plays a non-clearing
  hand instead of discarding; the frozen clones did the opposite. Both already in readout 4; keep them.
- Readout 9 (sampled plain rows, 0.47 to 1.86) measures own-shop play the clones never saw. Nothing for the draft.
- Note that readout 8's 50-game games are short (145 to 211 blinds with plays), so these rates carry a few points
  of noise; a difference of 5 points between copies is not a result.

## 5. Numbers from this session

Data scan of `runs/teacher01_data` (435 games, 17,527 hand decisions):

- Cards in hand (`entity_counts[0]`): 3: 3, 4: 6, 5: 24, 6: 793, 7: 381, 8: 16,320.
- Hand-size setting (`global[15] * 15`): 5: 13, 6: 782, 7: 369, 8: 14,582, 9: 1,203, 10: 451, 11: 47, 12: 40,
  13: 37, 14: 3. Setting 9+: 1,781 (10.2%), by ante 1: 109, 2: 324, 3: 372, 4: 557, 5: 380, 6: 39; labels there
  1,306 plays and 475 discards. Every one shows 8 card rows and 218 legal plays.
- Eight-card decisions with no legal discard: 919 (the Discard block absent). Decisions with a legal slot at 452 or
  above: 77 (two consumables with card targets). Decisions with a `menu_hidden` flag: 652. Non-hand decisions with a
  non-zero card row: 0. Labels: 13,410 plays, 4,117 discards, 0 on other slots.
