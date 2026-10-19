# Step 0 pre-registration: the lookahead player's hand play with scripted shop C (FROZEN before the panel)

Written 20 Oct 2026, before any panel game; the pilot (5 non-panel seeds, timing only, blinds hidden)
ran first. Campaign log: `notes/decisions/run09_campaign.tsv`. No training.

## Question and hypothesis
run08 (entry 27) showed that practice on shop C's boards does not improve the network's hand play. The
failure analysis found the lookahead player (scripts/baselines.py) clears about twice the fatal blinds
the networks do, at every ante. Before any teacher training, measure the prize: how far does the
lookahead's hand play get with the same shop the networks are measured with?

**Hypothesis:** lookahead + C beats run07 + C by at least one blind per run.

## What is measured
- Players: lookahead (draws 8, depth 2, as the recorded entry 15 baseline; its random generator is
  seeded by the panel seed, so every game is reproducible), greedy (the harness check and the
  no-discard floor). Arms: A (player alone, leaves every shop at once) and C (shop C with its frozen
  stage 1 thresholds, entry 26). Every game goes through `scripted_shop.play_seed`, the evaluation path.
- 300 panel seeds, offset 100000. Driver: `scripts/lookahead_shop_panel.py` (tests/test_lookahead_shop_panel.py).

## Primary result and verdict rule
Per panel seed, blinds beaten by lookahead + C minus the recorded run07_sK + shopC (K = 1, 2, 3;
data/jackdaw_ca0c061/per_seed.csv, means 11.21 / 11.74 / 11.38), mean with 95% CI (1.96 sd / sqrt 300).
**MET** if the mean is at least +1.0 and the CI is above zero on all three; otherwise **NOT MET**.
No other reading.

## Secondary readouts (reported, not gating)
1. The same differences against run08_sK + shopC.
2. Ante 5+ share, wins, max blinds for lookahead + C (run07 + C: 48%, 7 wins).
3. lookahead + A on jackdaw ca0c061 (entry 15's 3.34 was measured on e66de78 and never replayed).
4. greedy + C: how much of lookahead + C's result is the shop rather than the discards.
5. Cost: player seconds per decision and per game (pilot: lookahead + C 3.0 s per decision, 75
   decisions and 234 s per game; greedy + C 9 s per game), which sets the labelling budget of a teacher run.

## Gate
greedy + A must equal `data/jackdaw_ca0c061/baseline_greedy.json` seed for seed (blinds and steps);
if it does not, the driver changes something outside the shop and nothing is recorded.

## Known limits of the player (stated now)
Its rollouts ignore boss side effects other than scoring and any joker that changes hand size, and it
chooses among a small structural keep-set list; on shop C boards (4.4 jokers at Ante 4 to 5) its
decisions are worse than its Ante 1 play suggests. The failure-analysis figure (59% of fatal blinds)
was measured on blinds the networks failed, which favours a different player; this panel is the
unconditioned measurement.

## Reading
MET: the lookahead is a teacher worth cloning; a teacher run (behaviour cloning, then PPO) is the
candidate after run09/run10, with lookahead + C as its bar. NOT MET: the teacher gap is under one
blind per run; the boards no hand player clears (a third of deaths) point back at the shop.

## Expected cost
About 300 x 234 s / 8 workers for lookahead + C (2.5 h) plus 1 h for lookahead + A and minutes for
greedy; one process per worker, about 0.65 GB each; runs alone on the Linux box (a training run at
the same time would halve both, entry 28).
