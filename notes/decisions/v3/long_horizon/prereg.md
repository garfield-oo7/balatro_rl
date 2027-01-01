# Longer horizon: 6 new copies x 200M at gamma 0.995

Written 1 Jan 2027 (SGT). The owner approved it as the run after the copier-facts test ("yes do A first and then B";
`../decisions.md`). That approval named the test, not its details. Three details were put to the owner on 1 Jan, 22:57 SGT, with a start time of
about 00:30 SGT: the value 0.995, the fading sell floor in all six copies, and last run's bars as the verdict. No answer had come by the freeze,
so **these three are this thread's recommendations, not owner rulings**. Frozen by the `freeze` row in `launch_log.tsv`, which holds this file's sha256 and commit. Any later
change is a dated amendment below.

## Question

`gamma` sets how much a reward that is still many decisions away counts now. If the agent plans further ahead, does it win more?

| Decisions until the win | Where that is | Share of the win reward that counts at 0.99 | at 0.995 |
|---:|---|---:|---:|
| 150 | start of a winning game | 22% | 47% |
| 78 | entering Ante 5 | 46% | 68% |
| 40 | | 67% | 82% |

**Why it could help:** early antes are near-perfect and most losses come in Antes 6 to 8. Those fights are decided by jokers bought
in Antes 2 to 5, when today's setting counts under half of the win.
**Why it could hurt:** far-off rewards are noisier, so the network's value estimate gets harder to learn.

**Why 0.995 and not 0.997:** it doubles the horizon, from about 100 to 200 decisions, which already covers a whole game. It is also
the smallest step in the audit's range (0.995 to 0.997), and both old tests of a longer horizon lost, so a small step is the safer one:
0.998 scored 8.3% against 13.6% at 30M steps, with `gae_lambda` changed too; 0.995 scored 1.8% against 2.5% at 20M on one copy, with twice
the games per update. `gamma` alone has never been tested, and neither test ran to 200M.

## Design

| | |
|---|---|
| One change | `--gamma` **0.995 instead of 0.99**. The reward scaling uses the same number, so it changes with it, as in any normal use of this setting |
| Unchanged | everything else: `gae_lambda` 0.95, the 0.997 discount on joker-move steps, learning rate 3e-4 to 3e-5, all training aids |
| New copies | `v3_gamma995` s19 to s24: six, from zero, 200M steps each, training seeds never used before |
| Recipe | that of `v3_anneal_200m` (sell floor fading to 0 at 30M) for **all six** |
| Comparison copies | the same six as in the half-rate test, at 200M: `v3_anneal_200m` s7-s9 (441 / 392 / 464 wins) and `v3_synergy_compact` s1-s3 (481 / 429 / 434) |
| Scoring | V3_DEV, 1,000 deals per copy, once, at 200M. The 50M, 100M and 150M checkpoints are kept and not scored |
| Command | `launch.sh run` in this folder, from the job copy, under launchd |

**Why all six use the fading sell floor.** Without a floor, 2 of 9 copies never learned to sell jokers and ended near 20 to 24%. With it, none
of 6 did. Three copies without a floor would have about an even chance of holding one such copy, and one is enough to hide a 4-point gain.
The price: s1-s3 trained without a floor, so the comparison is not purely `gamma`. They average 1.6 points above s7-s9, so
mixing them in makes the test a little harder, not easier. The comparison with s7-s9 alone is printed beside the verdict.

V3_CONF_1 and V3_CONF_2 are not touched.

## Verdict rule

Two numbers, each the mean of the six new copies minus the mean of the six comparison copies:

- **V3_DEV win rate.** Comparison mean 44.02%. Bar: **+4.0 points or more**.
- **Training win rate**, the plain mean of the logged `win_rate` rows after 190M steps. Comparison mean 43.21%. Bar: **+3.0 points or more**.

| Result | Reading | Next |
|---|---|---|
| both bars met | a longer horizon helps | propose it as the base recipe. Calling it champion needs a held-out check that the owner approves first |
| exactly one met | unclear, no claim | the base stays at 0.99 |
| neither met | failed: no gain of the size this test can see | the base stays at 0.99, go to the next item in the audit's list |

Every copy counts in both means, whatever it scores. No copy is replaced. The rule reads the point values. The 95% t intervals
(9 degrees of freedom, spread taken within each recipe) are reported beside them and do not change the verdict.

Also reported, never used for the verdict: both numbers against s7-s9 alone, the share of games past Ante 6 that win (old copies 57%; the
reason for this test predicts a rise), blinds played and beaten, blinds skipped, joker sales and moves, multiplying jokers at the Ante 5
boss, loss rate against Violet Vessel, when each copy learned to sell, and the training curve at 50M, 100M and 150M.

## Known limits

- **What it can see.** Six against six gives about 4 points either way on V3_DEV. A true gain of exactly 4 points meets that bar only about half
  the time. If the change does nothing, chance alone meets it about 1 time in 40.
- **s1-s3 were kept as champion because they scored high**, so the comparison mean is likely a little high.
- **Two earlier tests lost**, each mixed with another change. So the odds of a 4-point gain are not good; the test is cheap next to what it could settle.
- **One value is tested.** A failure at 0.995 does not rule out 0.993 or 0.997.
- This is the third test against the same comparison copies and the same deals. A win here needs fresh deals before it counts.

## Stop rules

`watch.py` reads each copy's training win rate in blocks of 5M steps:

| Rule | Trigger | Action |
|---|---|---|
| Broken numbers | the trainer's own check finds a non-finite value | that copy stops itself |
| It broke | at 50M or later, a block falls under half of the copy's own best earlier block | stop that copy by its checked process id |
| Machine | memory over 16 GB, Mac on battery, or under 30 GiB free disk | memory: stop this thread's other work first. Battery or disk: tell the owner at once |

A slow copy, or one that never learns to sell, is not stopped. A stopped copy gets a `STOPPED` file; `launch.sh run` then trains the rest, scores
its newest checkpoint in a panel of its own, and it stays in both means, its training number being its own last 10M steps.

After a crash: `launch.sh resume SEED...`, then `launch.sh run`. Recovery files are written every 1M steps. Every restart gets a log row.

## Before the launch

| Check | State |
|---|---|
| `gamma` reaches the credit calculation and the reward scaling; the GPU trainer never reads it, so no code changes | read in the code; the trainer's own check compares both with the flag |
| Readout on a stand-in job made of the half-rate copies | reproduces that run's -5.90 and -6.41 |
| `launch.sh smoke` (code `e7d308fe`): (1) the parent recipe at 0.99, seed 7, prints its first million steps again; (2) 1M steps at 0.995, settings equal to the parent's but for `gamma` and the recovery files; (3) 20 smoke deals; (4) today's code scores s7-s9 at 441 / 392 / 464 again | passed: 1,285 logged values, 0 differ; 207 settings, 0 unexpected; same wins |
| One fresh read-only blocker review (GPT-6.3-Astra, `../../advisor/v3_long_horizon_prelaunch_astra.md`) | done: one blocker, the recipe check rejected the recovery-file settings; fixed |

## Cost

| Part | Expected | Basis |
|---|---|---|
| Training, two batches of three | 5 to 6 h | this recipe took 175 min in December and 146 min today |
| Two panels | 3 min | today's panels |
| Smoke | about 4 min | today's smokes |
| Memory, disk | under 5 GB, about 3 GB | today's run |
