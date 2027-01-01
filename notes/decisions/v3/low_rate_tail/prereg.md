# Low-rate tail: 50M more steps at the final learning rate

Frozen 1 Jan 2027 (SGT): the owner approved this test, the champion replay and the merge ("yes to all 3 over here").
The code that runs is commit `8d1d9a21`. Training aids stay as they are for this test. Any later change is a dated
amendment below.

## Question

The learning rate is the size of each change training makes to the network. In every v3 recipe it falls from 3e-4 to
3e-5 by the last step. Both 300M runs stretched that fall over more steps, so nobody has tried simply training longer
at the final, small rate. Does that still raise the win rate?

## Design

| | |
|---|---|
| Copies | the six finished 200M copies that sell normally: `v3_synergy_compact` s1, s2, s3 and `v3_anneal_200m` s7, s8, s9 |
| Change | 200M to 250M steps. The learning rate stays at 3e-5 and the exploration bonus at 0.005, because both schedules hold their last value |
| Unchanged | everything else, training aids included: move floors, repeat-move brake, 0.997 sub-step discount. The sell floor of s7-s9 reached 0 at 30M |
| Start point | a fork of each copy's archived 200M checkpoint (network, optimiser state and reward scaling) into a new run folder. The archive is only read |
| Command | `launch.sh run` in this folder, from the job copy |
| Scoring | V3_DEV, 1,000 deals per copy, once, at 250M. The 200M scores are the ones already recorded |

## Verdict rule

Each copy's gain is its 250M win rate minus its own 200M win rate on the same deals. The primary number is the mean of
the six gains, with a t interval over the six copies.

| Result | Reading | Next |
|---|---|---|
| mean gain at least 2 points and the interval above 0 | more training at the low rate helps | propose where to stop, and larger updates at a low rate |
| mean gain at least 2 points, interval includes 0 | unclear | report as unclear; no claim |
| mean gain under 2 points | the recipe has plateaued at this rate | go on to half the starting learning rate |

Also reported, never used to change the verdict: training win rate over the last 10M steps against 190M to 200M; the
two groups separately; loss rate against Violet Vessel; multiplying jokers held at the Ante 5 boss; blinds skipped per
game; joker moves and shop sales per game.

**Known bias.** s1-s3 are here because they scored best, so part of their 200M score is luck and their gain is likely
to read low. s7-s9 were not picked by score. If the two groups differ, s7-s9 is the fairer reading.

**What it cannot show.** There is no arm that stops at 200M or trains on at a higher rate. A gain means "longer at the
low rate helps", not "the low rate is what helps".

A 250M score never counts towards the 50% bar. V3_CONF_1 and V3_CONF_2 are not touched.

## Stop rules

- The trainer stops a copy at the first non-finite value.
- A copy whose training win rate over any 5M steps falls below 30% is stopped and reported as a failed copy; it stays
  in the mean at its last checkpoint's score. Measured as the plain mean of the logged `win_rate` rows over the copy's
  latest 5M steps, by `watch.py`; the copy is then stopped by its process id, and the rest restarts by hand with a log row.
- A run folder without `final.zip` stops the launcher. Nothing is restarted or overwritten without a log row.

## Offer log (separate, no training)

`launch.sh champion_offers` replays the archived champion (s1-s3) on V3_DEV once with `--offer-log`, which records what
each shop shelf and pack showed and what was taken. The play is the same, so the wins must come out as 481 / 429 / 434;
any other count means the run is wrong and is not read. It runs before the tail, which is scored by the same route, so
a wrong count also holds the tail.

Question: in Antes 1 to 5, does the agent pass on multiplying jokers, or does it not see them? A multiplying joker is
an xMult joker, Blueprint, Brainstorm, or any joker with the Polychrome edition. The number is the share `taken` among
those `affordable`: the game would have let the agent pay at some decision while the card was on show, debt limit
included, and a pick from an open pack counts as free. Each card is logged once.

| Share taken | Reading |
|---|---|
| 80% or more | shop luck: it takes nearly all it can afford, so training on this choice has little to give |
| 50% or less | it passes on them: a choice training could change |
| between | mixed: report by ante, and by whether a joker slot was free |

## Cost

| Part | Time | Basis |
|---|---|---|
| Training, two batches of three | about 80 min | 23k and 17-19k steps/s per copy in the parent runs |
| Two panels and the offer replay | about 10 min | the 29 Dec panel took 4 min for 6,000 games |
| Memory | under 5 GB in all | 1.2 GB per copy in the parent runs |
| Disk | about 0.7 GB | parent run folders and panels |

Power and free disk are written to `launch_log.tsv` at every start and end.

## Pre-launch review

GPT-6.3-Astra, 1 Jan 2027 (`notes/decisions/advisor/v3_low_rate_tail_prelaunch_astra.md`): no blocker in the fork or the
paired comparison. Three found and fixed the same day: the launcher could exit 0 after an invalid first panel and could
skip a failed joker-order check on restart; the offer log repeated a card when a voucher added a shop slot; and it did
not say what the agent could afford.
