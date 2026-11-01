# shop01 stage 2 pre-registration: the network makes shop C's decisions (FROZEN 1 Nov 2026)

Experiment: can the network make shop C's decisions itself, so an agent plays whole runs with no script? Plan approved by
the owner 1 Nov 2026 (`notes/decisions/shop01_plan.md`; design `advisor/shop01_plan.md` sections B-C, amended by the
campaign log and `advisor/c3_result_and_stage2.md` section 3). Stage 1 kept shop C as the teacher (C3: no measured
difference). Campaign log `notes/decisions/shop01_campaign.tsv`. Simulator jackdaw 42404f6; comparisons only with
`data/jackdaw_42404f6/` rows. Frozen by a fresh Fable advisor under the owner's standing instruction (29 Oct) after five changes
(`advisor/shop01_preregistration_review.md`), all applied; the sha256 and commit are in the campaign log's freeze row.

## Question and hypothesis
**Hypothesis:** a per-action shop head on ft01_sK@1M's frozen network, cloned from shop C with three DAgger rounds,
plays its own shop within 1.0 blind of ft01_sK@1M + C. How it moves the win rate: no agent has won a game without a
script (every own-shop row in `eval_summary.csv` has win rate 0). Putting the shop into the network is the step PPO on
the shop (shop02) needs, and shop02 is the first experiment that could raise the win rate above C's level.
**Ceiling, stated now:** a perfect clone reaches C's level (about 11.1-11.3 blinds, wins on 2-4 panel seeds per copy)
and no further: C values one hand on today's board, never changes the deck, over-buys fading jokers (facts section 11).

## The recipe (one change from a named baseline)
- **Baseline:** ft01_sK@1M, K = 1, 2, 3 (`runs/ft01_sK/ckpt/ppo_1000000_steps.zip`). Recorded rows: own shop 3.24 /
  3.23 / 3.12; + C 11.06 / 11.24 / 11.29 (half-widths 0.57 / 0.54 / 0.54); + C wins s1 100079, 100230, 100276, 100279;
  s2 100079, 100279; s3 100079, 100230, 100276, 100279 (`per_seed.csv`).
- **The change:** the network makes the shop decisions. `ShopHeadPolicy` (`scripts/shop_head.py`, commit 69662d7):
  ft01's every parameter copied and frozen (trunk, hand-play logits, slot head, critic); a head of 36,449 parameters
  scores action indices 0-31 in the shop and pack_opening phases from `obs["shop_actions"]` (`scripts/shop_view.py`,
  9201b75: per index its type, cost, affordability, the target's encoding with pack jokers by `encode_joker`, a learned
  center-key embedding) and a context (latent, global, held jokers, consumables); indices from 32 get probability 0.
  Outside those two phases the action distribution is ft01's bit for bit (`tests/test_shop_head.py`, with ft01_s1@1M).
- **Labels:** C (`scripted_shop` arm C, frozen thresholds) labels every shop-phase decision the student reaches
  (`scripts/record_shop_labels.py`, 5fca667), computed before the action from the same state; C shadows every action
  taken. Rounds, data shared by the three seeds:
  - round 0: ft01_s1@1M plays, C acts (beta 1), 3,000 games, seeds 0-2999, prefix SHOP0
  - round 1: student `shop01_r0_s1` (BC on round 0, seed 1), C acts with probability 0.5 per decision, 1,500 games,
    seeds 3000-4499, prefix SHOP1
  - round 2: student `shop01_r1_s1` (BC on rounds 0-1, seed 1), beta 0, 1,500 games, seeds 4500-5999, prefix SHOP2
  - deals: `reset(seed=k)` deals `str(k)` whatever the prefix, so label games are kept off the panel (100000-100299) and
    the pilot range (200000-200029) by seed range; the recorder refuses both.
- **BC** (`train_bc.py --policy shop --init ft01_sK@1M --seed K --holdout 0.1 --val-frac 0.1`): masked cross-entropy on
  C's label, head only, Adam lr 3e-3, batch 256, gradient clip 0.5, at most 60 epochs; 10% of games held out by seed
  (readouts, G0); 10% of the remaining games are validation games and the saved epoch is the one with the lowest
  validation NLL. The held-out games choose nothing. The held-out and validation games are a fresh draw per BC run (rng
  seeded by K over the games that run loads), so G0's held-out games (round 0, seed 1) are not readout 1's, and the
  three final clones' held-out sets differ; each number is on games its own model never trained on. If the validation
  minimum falls on epoch 60, that epoch is saved and reported, and the log row says the cap bound; it is not a stop. Final model per seed K: BC on rounds 0-2 with `--init ft01_sK@1M --seed K`.
- **Not in the recipe:** C's valuation as an input (the fallback arm shop01v, built only if G0 or G1 fires); the deck
  tally and card-target scoring (a deck teacher's needs, `advisor/c3_result_and_stage2.md` section 4); PPO.

## Evidence before the run
- Tests: `test_shop_view` 3, `test_shop_head` 4, `test_shop_labels` 3, `test_train_bc_shop` 3, `test_shop01_tooling` 2,
  `test_shop01_lanes` 3 passed; full suite 189 passed (14 min) before the `--val-frac` change.
- Identity: a ShopHeadPolicy built from ft01_s1@1M with C in the shop reproduces ft01_s1@1M + C on panel seeds
  100000-100001; the recorder at beta 1 reproduces `play_seed` + C on 8 label games (6 of 6 smoke games, 2 test games).
- Round-0 smoke (300 games, seeds 6000-6299, outside every round, `logs/shop01_smoke_checks.log`): 7,974 decisions,
  0 illegal labels, 0 labels past the cap; shop tables max 23 (p99 20), pack tables max 9: the 32-row cap holds.
  Labels NextRound 41%, Reroll 30%, BuyCard 18%, OpenBooster 4%, PickPackCard 4%, SellJoker 3%, UseConsumable 1%;
  labels under C's pending two-step plans (swap_buy, planet_use) 3.7%.
- BC on the smoke (7,150 train decisions): held-out agreement 0.78-0.82, hard set 0.72-0.75, BuyCard 0.79-0.86,
  SellJoker 0.04-0.20 (n 25). The plan's early check (BuyCard under 0.3 makes shop01v the main arm) is not met. The
  best epoch moved from 14 to 20 when the training games doubled (`logs/shop01_halfdata_check.json`), hence the
  validation rule instead of a fixed epoch count.

## Primary verdict
Per seed K, `shop01_sK` own shop (reevaluate greedy row, 300 panel seeds, offset 100000) minus `ft01_sK@1M+shopC`,
paired per panel seed; mean and 95% CI 1.96 sd (ddof 1) / sqrt(300). Copies-mean: the per-panel-seed mean of the three
differences, with its CI. Non-inferiority bar -1.0 (`logs/shop01_primary.py`):
- **REACHES C:** all three seeds present, every seed's mean above -1.0, and the copies-mean CI entirely above -1.0.
- **FAILS:** the copies-mean CI entirely below -1.0 (over the seeds present).
- Otherwise **NO MEASURED READING.** A stopped seed counts as not above -1.0 and is reported.

**Prediction (low confidence; no shop clone exists in the project):** per seed -1.5 to -0.3, copies-mean about -0.8,
own-shop rows 9.5-11.0. Reasons: Reroll and NextRound follow an observable rule; buys depend on C's valuation, which the
head approximates from identity, price, ante and the board (BuyCard 0.8 on the smoke); C's swaps (SellJoker 0.1 on the
smoke) will mostly not be copied, which costs late-game upgrades.

**Wins readout beside it (not pooled over 900 games):** panel seeds won per copy, paired with the same copy's + C row
(new, lost, seed list). Prediction: each copy re-wins a subset of its + C row's seeds, 0 new. 100079 and 100279 are won
by every C arm with every hand player; a copy that loses either has lost C's shop on that seed. Any own-shop win is the
project's first win without a script and goes in the notebook as such.

**Hard set** (G0, readout 1): decisions whose label is BuyCard, SellJoker, OpenBooster, PickPackCard or UseConsumable
(`train_bc.HARD_TYPES`); NextRound, Reroll and SkipPack are left out because they are 70% of C's labels and would mask
the rest.

## Gates (enforced by `scripts/shop01_lanes.sh` through `scripts/shop01_gates.py`; a fired gate stops the unit)
- **G0** after BC r0 (seed 1): held-out hard-set agreement of the saved epoch below 0.40 -> stop; advisor round (likely
  next: shop01v).
- **G2** after the seed-1 panels: `shop01_s1 + C` differs from the recorded `ft01_s1@1M+shopC` on any panel seed
  (blinds, steps, jokers at end) -> stop (a bug in the head's phase switch). Checked again for seeds 2 and 3.
- **G1** seed 1 own-shop mean below 8.0 -> stop before seeds 2 and 3; advisor round. (From-scratch own-shop rows
  run07 7.63-7.87, run10 7.59-7.76.)
- Monitoring (logged, not stop rules): illegal labels > 0, dead ends > 0, collection wall time above twice the estimate.

## Secondary readouts (`logs/shop01_readouts.py`, numbered as here; predictions)
1. Held-out agreement of the final clones, per label type (n from about 80k-decision rounds): overall >= 0.80; hard set
   >= 0.70; Reroll >= 0.85; NextRound >= 0.80; BuyCard >= 0.75; OpenBooster >= 0.65; PickPackCard >= 0.65; SellJoker
   0.1-0.4. (Revised from the plan's before the freeze, from the smoke: SellJoker 0.04-0.20, NextRound 0.68-0.96. Reroll
   versus NextRound is a rule on the Reroll row's cost and affordability; agreement under 0.9 there at full data means
   the head does not read those columns well, worth a sentence.)
2. DAgger check: on the round-2 games held out from the final seed-1 clone, the final clone's agreement minus the round-0
   clone's: >= +0.05. If lower, reported, not acted on.
3. Own-shop decisions per game (arm A events) vs + C: BuyCard 3.5-5.5 (C about 4.4-4.7), OpenBooster 0.7-1.5, SellJoker
   0-0.5; Reroll per shop visit <= 1.2 (rerolls over the rows' `shop_visits`).
4. Deaths by ante, own shop vs + C: within 15 games per ante in Antes 1-4.
5. Hand-play identity: `shop01_sK + C` equals `ft01_sK@1M + C` on 300 of 300 games (this is gate G2).
6. Dead ends in the own-shop panels: 0. Collection: tables past the cap counted per phase; labels or actions taken past
   the cap: 0.
7. Panel speed: own-shop games 2-3 s per game per worker.
8. Fading-joker share (Popcorn + Ice Cream of joker buys and pack picks), own shop vs + C (+ C: 7.4 / 7.3 / 7.3%):
   within 3 points.
- **Dropped:** the plan's offline readout "agreement of a round-0 BC with C's value as a feature". It has no tooling, it
  feeds no decision, and the recorded `c_value` keeps it possible later as an exploratory readout, labelled as such.

## Cost (measured on this box, 6 workers, total workers 6)
Collection: round 0 about 61 min (7.3 s per game per worker), rounds 1-2 about 45 min together (student-played shops
are shorter). BC: about 1.2 s per epoch per 7k decisions at one thread; r0 and r1 clones 10-20 min each, three final
clones 20-30 min each (2 threads). Panels per seed: plain row on one worker about 15 min, arms A and C at 6 workers
about 10 min. Readouts minutes. **Total about 5-7 h** as one systemd unit. Memory: the final BC holds about 1.5 GB of
compact rows plus a transient copy; collection workers about 0.4 GB each.

## Schedule
Heartbeat armed (T3 schedule_task, about 2 h, bound to the campaign thread) before the unit launches; then
`systemd-run --user --unit=shop01-lanes --same-dir scripts/shop01_lanes.sh`. Advisor round after each gate outcome and
after the verdict; notebook entry 39 and the results page with the verdict.

## Known limits, stated now
- The clone cannot exceed C (ceiling above). A REACHES C says the shop can live in the network; it says nothing about a
  better shop.
- Hand play is frozen: the own-shop agent meets boards C would not build, with ft01's hand play, which never saw them.
- C's per-run state (offers seen, pending plans) is not observable; the clone learns the average. 3.7% of smoke labels
  were pending-plan steps.
- One hand player (ft01_s1) generates all labels; seeds 2 and 3 differ from seed 1 in initialisation, batch order and
  the frozen network they sit on, not in their data.
