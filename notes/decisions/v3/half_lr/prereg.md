# Half the starting learning rate: 6 new copies x 200M

Written 1 Jan 2027 (SGT). The owner approved the run and its launch ("Yes to both the decisions ... once the thing has
been written, you can immediately start the new training"; `../decisions.md`, last row). Frozen by the `freeze` row in
`launch_log.tsv`, which holds this file's sha256 and commit. Any later change is a dated amendment below.

## Question

The learning rate is the size of each change training makes to the network. Every v3 recipe starts at 3e-4 and falls to
3e-5. Do smaller changes from the start give a better player?

**Why it could:** big early changes can push the network into habits that later, smaller changes cannot undo. 50M more
steps at the small final rate gave only +1.17 points (`../low_rate_tail/readout.md`), so this tests the other end.
**How it moves the project:** the recipe family averages 44.0%, and the bar is 50%.

## Design

| | |
|---|---|
| One change | starting learning rate **1.5e-4 instead of 3e-4**. Same straight-line fall to 3e-5 at 200M |
| Unchanged | everything else, training aids included: move floors, repeat-move brake, 0.997 sub-step discount, exploration bonus |
| New copies | six, from zero, 200M steps each, training seeds never used before |
| Recipe A, 3 copies | `v3_halflr_compact` s13, s14, s15: the recipe of `v3_synergy_compact`, no sell floor |
| Recipe B, 3 copies | `v3_halflr_anneal` s16, s17, s18: the recipe of `v3_anneal_200m`, with a sell floor that fades to 0 at 30M |
| Comparison copies | six at 200M: `v3_synergy_compact` s1-s3 (481 / 429 / 434 wins) and `v3_anneal_200m` s7-s9 (441 / 392 / 464) |
| Scoring | V3_DEV, 1,000 deals per copy, once, at 200M. The 50M, 100M and 150M checkpoints are kept and not scored |
| Command | `launch.sh run` in this folder, from the job copy, under launchd |

Three of each recipe, because the comparison copies are three of each. So the recipe difference cancels out.

V3_CONF_1 and V3_CONF_2 are not touched.

## Verdict rule

Two numbers, each the mean of the six new copies minus the mean of the six comparison copies:

- **V3_DEV win rate.** Comparison mean 44.02%. Bar: **+4.0 points or more**.
- **Training win rate**, the plain mean of the logged `win_rate` rows after 190M steps. Comparison mean 43.21%. Bar:
  **+3.0 points or more**. It swings less between copies than V3_DEV does (1.5 points against 3.1).

| Result | Reading | Next |
|---|---|---|
| both bars met | smaller early steps help | propose it as the base for the next tuning runs. Calling it champion needs a held-out check that the owner approves first |
| exactly one met | unclear, no claim | the base stays at 3e-4 |
| neither met | failed: no gain of the size this test can see | the base stays at 3e-4, go to the next item in the audit's list |

Every copy counts in both means, whatever it scores. No copy is replaced. The rule reads the point values. The 95%
t intervals (8 degrees of freedom, spread taken within each recipe) are reported beside them and do not change the verdict.

**What the test can see.** With copies this different from each other, six against six gives an interval of about
4 points either way on V3_DEV and 2 on training. If the change does nothing, chance alone meets the V3_DEV bar about 1 time
in 40. If the true gain is exactly 4 points, the V3_DEV bar is met only about half the time.

## Known limits

- **s1-s3 were kept as champion because they scored high.** Part of their score is luck, so the comparison mean is likely
  a little high and the test a little too hard. The two recipes are also reported separately; s7-s9 were not picked by score.
- **Recipe A can fail to learn to sell jokers.** It did so in 1 of 6 earlier copies (300M, s4: 24.1%). None of the six
  comparison copies did. A new copy that fails this way counts in the verdict; the readout also names it.
- **A smaller rate also means less total change in 200M steps** (the average rate is 9e-5 against 16.5e-5). A failure
  cannot tell "smaller steps do not help" from "they need more steps". The readout compares the training curves at equal steps.
- The comparison copies trained on 27 and 29 Dec. The smoke shows that today's code still trains both recipes the same.

Also reported, never used to change the verdict: both numbers per recipe, loss rate against Violet Vessel, multiplying
jokers held at the Ante 5 boss, blinds skipped, joker sales and joker moves per game, training win rate at 50M, 100M and 150M.

## Stop rules

Early training wins nothing (under 2% until about 20M steps), so the tail's 30% rule does not fit. `watch.py` reads each
copy's training win rate in blocks of 5M steps:

| Rule | Trigger | Action |
|---|---|---|
| Broken numbers | the trainer's own check finds a non-finite value | that copy stops itself |
| It broke | at 50M or later, a block falls under half of the copy's own best earlier block | stop that copy by its checked process id |
| Machine | memory over 16 GB, Mac on battery, or under 30 GiB free disk | memory: stop this thread's other work first. Battery or disk: tell the owner at once |

None of the nine finished copies of these recipes would have tripped a rule. **A copy that learns slowly, or never learns
to sell, is not stopped:** a smaller rate may simply be slower, stopping it saves no time, and it would count at a worse
score than it deserves.

A stopped copy gets a `STOPPED` file and the launcher is started again for the rest. It stays in both means: its newest
checkpoint, whatever its step, is scored by hand on the same V3_DEV deals with the same command into
`eval/<run>_dev_stopped`, after its sha256 is matched to the run's `artifacts.jsonl`. `panel_valid.py` only accepts a
`final.zip`, so that panel gets its other checks by hand. Its training number is its own last 10M steps, or all of them if it
has fewer. It is reported as failed and never resumed.

A copy that crashed for another reason (a reboot, say) continues from its newest checkpoint: `launch.sh resume RECIPE
SEED...`, then `launch.sh run`. Checkpoints are 50M steps apart, so up to 50M steps are trained again. The readout and
the stop rule drop the abandoned rows. A run folder without `final.zip` stops `launch.sh run`, and nothing is overwritten.

## Checks before launch

1. Minimum test list (`notes/minimum_tests.md`), module pinned at sha256 `e1001479297e...`.
2. One smoke, `launch.sh smoke`. First a control: the parents' own recipes and seeds (3e-4, s1 and s7) for 1M steps must
   print the same numbers as the parents' logs. Then both half-rate recipes for 1M steps with seed 99, their settings
   compared with the parents' manifests (only the learning rate may differ), and 20 smoke deals each.
3. `launch.sh` refuses to start if `scripts/` or `native/` differ from `8d1d9a21`, the code whose champion replay gave
   481 / 429 / 434 today.
4. One fresh read-only blocker review.

## Cost

| Part | Expected | Basis |
|---|---|---|
| Training, recipe A | 2 h 25 min | parents: 144-146 min for three side by side |
| Training, recipe B | 2 h 57 min | parents: 175-177 min |
| Two panels | 3 min | today's tail panels: 1.5 min each |
| **Total** | **about 5 h 25 min** | |
| Memory | under 5 GB | 1.2 GB per copy in the parents |
| Disk | about 3 GB | 0.19 GB per run folder, two panels before compression |

## Pre-launch review and smoke

- **GPT-6.3-Astra** (`../../advisor/v3_half_lr_prelaunch_astra.md`): no blocker in the recipes, the learning rate reaching the
  GPU trainer, the thresholds or the three-and-three comparison. Two blockers on the paths for a crashed and a stopped copy, both fixed.
- **Advisor:** a rule that stopped copies under 5% at 100M could have stopped a copy that was only slower. Removed.
- **Smoke:** the control printed the parents' first million steps again with every logged value equal, for both recipes. One copy was killed on
  purpose, resumed and finished. Settings differ from the parents' in the learning rate only. 20 smoke deals per copy played
  and passed the joker-order check.
