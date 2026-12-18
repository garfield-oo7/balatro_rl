# No-AO baseline: pre-registration (approved by the owner, 17 Dec 2026)

**Approved, 17 Dec about 20:10 SGT** (owner: "I accept all T1 to T4"; T1 and T2 on
`~/scratch/visuals/balatro_rl/week-plan-and-night1.html`). It is frozen at launch: its sha256 and commit go in the
night-1 `launch_log.tsv` row (campaign protocol step 2). The items marked **Owner** record the owner's answers.

## Question

A2 won 408 of 3,000 V3_DEV games (13.6%). It trained and was scored with AO1, the scripted joker reorder at the shop
exits. AO is retired for all new work (owner, 16 Dec, AGENTS.md "Joker order"). Every card-order version (Tarot
targets, Play order, Hand moves, Joker moves) runs without AO. They need a baseline that also runs without AO.
This baseline answers two questions.

1. **How well does A2's recipe play when the network orders its jokers by purchase order only?** It runs on jackdaw
   1.3.0, the engine every card-order version will use. This is the reference every version is compared with.
2. **How much do bad joker orders cost when nothing can fix them?** The joker-order check measures this. After each
   hand the agent plays, a copy of the game replays the same cards under every joker order. The check never changes
   a game. Joker moves will later be read against this number.

## The recipe: A2's recipe minus AO, on jackdaw 1.3.0

The recipe is `NO_AO` in `tests/test_v3_trainer.py`, which is `ABLATION_A2` without `--joker-layer ao1`. The
run names are `v3_noao_s1`, `v3_noao_s2` and `v3_noao_s3`. The trainer test checks that `NO_AO` differs from A2 only
in the joker layer and the run name. `env.sh` `recipe_args` is the exact command. `prelaunch_check.sh` compares it
with `NO_AO` every night.

Compared with A2's own manifests (`jobs/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_sK/manifest.json`), four arguments
differ. Every other argument is equal. The check parsed `recipe_args K` with the trainer's own parser. The parser
also shows `honest_menu` False against A2's True, but the trainer sets it to True after parsing whenever
`--discard-menu` is given (`train_ppo_baseline.py:1011-1012`). Both manifests therefore record True.

| Argument | A2 | No-AO baseline | Why |
|---|---|---|---|
| `joker_layer` | `ao1` | absent | The one change (owner, 16 Dec) |
| `stop_at` | `07:40` | absent | "Don't bake the stop time" (owner, 14 Dec). Night 1 ends at the 07:50 backstop instead |
| `keep_ckpt_at` | `[500000]` | `[15000000]` | The 15M checkpoint is kept for an early look (owner, 16 Dec; build plan "Length of training") |
| `run_name` | `v3_0_short_sK` | `v3_noao_sK` | `tests/test_v3_trainer.py` `NO_AO` |

These stay equal to A2:
- the policy (V3Policy, obs v3, 2,304 actions) and the v3 reward;
- gamma 0.99 and GAE lambda 0.95;
- visit cap 30 and max_steps 1000;
- 8 envs × 1,024 steps, batch 2,048 and 5 epochs;
- the learning-rate and entropy schedules over 30M steps, and `--timesteps 30000000`;
- `--norm-reward`;
- training seeds 1, 2 and 3 with `--seed-in-prefix`, so copy K plays A2's deal stream `TRAIN<K>x<env>_<episode>`;
- `--keep-ckpt 2` (the newest two, plus one per million steps);
- 2 torch threads and 3 native threads per copy.

The `--keep-ckpt` rule keeps the first checkpoint at or past every million steps. So the curve points at 5, 10, 15,
20 and 25M survive whether or not `--keep-ckpt-at` is given: the 15M pick is checkpoint 15,040,512. This was
checked with `ckpt_to_prune` on a simulated 30M run: 31 of 610 saves are kept.

Code: the pushed head of `a2-two-step-tarot`. It contains:
- the native crate on jackdaw 8a26e59a (v1.3.0);
- v2 digest `ba50e1b7`;
- golden record `6a502b05`;
- the job copy's own build of `balatro_native`, with its sha256 recorded in the launch log.

## How it is read

**Deals.** V3_DEV, 1,000 deals per copy (1100000-1100999), greedy. These are the same deals as A2's, so games pair by
deal with A2's games. The evaluator is the native `scripts/v3_eval.py`:
- arm V3, chosen from the manifest because it has no joker layer;
- the joker-order check on;
- `ao_check.py` must pass: no AO firing and no scripted swap. The supervisor runs it right after the evaluation.

**Primary number.** Pooled wins out of 3,000. Beside it, each copy's wins out of 1,000, and the copy-level mean and
sample sd. A recipe is judged across its copies. The pooled Wilson 95% interval is descriptive only: it treats 3,000
games as independent and leaves out copy-to-copy variance.

**Usable as the reference** when both hold:
- **The panel is valid.** `scripts/panel_valid.py` checks it, and `ablation_a/export_rows.py` runs it before it
  writes any row, so an invalid panel cannot be recorded. It needs:
  - exactly the copies `v3_noao_s1`, `_s2` and `_s3`, each model its run folder's `final.zip`, with the sha256 the
    evaluation pinned and the run folder's `artifacts.jsonl` line (the exporter checks for one run's `_s1` to `_s3`;
    the supervisor's run of the gate names `v3_noao`);
  - the pinned identity: the native route, the joker-order check on, and every copy's engine and scoring code equal
    to the pin's;
  - 1,000 V3_DEV deals per copy, each played once;
  - no masked action taken, no dead end and no truncation (minimum tests item 4);
  - `ao_check` passes. The supervisor also runs it on each curve point before that point is reported.

  A2, A and v3.0 had no masked action, dead end or truncation in all 9,000 of their V3_DEV games
  (`ablation_a2/readout.json`). So a nonzero count makes the panel invalid. It is not read as normal.
- **No copy collapses.** A copy collapses below 33 of 1,000 wins. This is A2's floor: half of v3.0's weakest copy
  (65 wins). It is kept as a floor for a policy that did not learn, because the baseline's own mean is unknown.

Otherwise the baseline is not a reference, and the owner decides what follows.

**Outlier flag (owner review, not a stop rule).** A copy below 63 of 1,000 wins (half of A2's weakest copy, 126), or
below half the mean of the other two copies, is flagged in the readout. The owner decides whether the baseline stands.

**Reading against A2: descriptive only.** **Owner, 17 Dec:** confirmed (T1). The difference from A2 is not a one-change test,
because four things differ between them:
- **AO.** A2 had AO1 in training and in evaluation (arm V3AO1). The baseline has neither (arm V3).
- **Engine.** jackdaw 0.2.3 against 1.3.0. On A2's record, the engine change touches about 0.13% of game-copies
  through the #84 first-hand slices (measured). It also touches under 0.1% of decisions through the boss-round
  inputs (estimated; upper bound 3,036 decisions) (`upstream/jackdaw_130/plan.md` section 5). Small, but not
  measured on this agent.
- **Scoring route.** A2 was scored on the Python route (official 0.2.3 wheel, RunWrapper recorders). The baseline is
  scored on the native route through the adapter (unit 6), and its recorders read the same game. A2's models cannot
  be scored on this checkout (digest `72f24886` against `ba50e1b7`, and `v3_eval` refuses an `ao1` copy). So no
  same-route comparison exists.
- **New training runs.** Copies of one recipe vary a lot: A2's copies won 133, 149 and 126. The restarts differ too.
  A2 had a guard stop near 19M. The baseline is cut by the backstop near 21-23M and resumes the next night. A resume
  restores the training state but does not replay exactly.

None of the gap can be assigned to any one of the four.

**What the report gives.** `paired_noao.py` computes each number below. It reuses `ablation_a2/paired.py`, which
now takes each recipe's own arm (V3 for the baseline, V3AO1 for A2).
1. **The signed gap:** the baseline's pooled win rate minus A2's, in points, with a deal-clustered 95% bootstrap
   interval (all copies of a deal resampled together). This interval covers the deal sample for these six models
   only. It does not cover new training seeds.
2. **The three paired training-seed differences:** copy sK minus A2's copy sK, in points, with their mean and a
   t interval on 2 degrees of freedom. With 3 copies this interval is wide. For A2 against A, the three differences
   were +3.9, +2.0 and +0.2 points, and their interval was -2.6 to +6.6. The deal-clustered interval for the same six
   models was +0.2 to +3.9 (`ablation_a2/readout.md`).
3. **The noise line (practical, not a test).** A gap under 3 points either way is reported as "within 3-copy
   noise; unresolved from win rates alone". The copy sd of the win rate was 3.03 points for v3.0, 1.89 for A and
   1.18 for A2, 2.17 pooled. So the standard error of a difference of two 3-copy means is about 1.8 points, and
   3 points is about 1.7 standard errors. A gap of 3 to 5 points is still within about 3 standard errors, so it is
   reported with the same caution. The direct cost of bad joker orders comes from the joker-order check (Readout),
   not from this gap.
4. Every gap, of any size or sign, is reported with its direction and the four differences above. It is never read
   as "AO is worth X".

**Owner, 17 Dec:** the collapse floor, the outlier flag, the noise line and the truncation rule are accepted as written (T1).

## Readout

These are pre-registered from build plan "Readout". Each is reported per copy and pooled, from
`v3_eval --summary-only` and the run folders:

- **Wins** (primary, above), with a Wilson 95% interval that is descriptive only.
- **Mean blinds**, and mean distinct blinds.
- **Ante 5 Boss rate**: the share of games that beat Ante 5's Boss. Every ante's Boss rate is listed beside it.
- **Games played per 30M steps**: the `deals.jsonl` rows per copy, and the distinct deal IDs counted apart. A deal
  started again after a resume repeats its ID. A2 had 324,113, 319,638 and 330,340 rows, but 323,762, 319,548 and
  330,046 distinct IDs: 351, 90 and 294 IDs were started more than once. `paired_noao.py --runs` counts both, and
  checks that each copy's first 8 rows are the resets `TRAIN<K>x0_0` to `TRAIN<K>x7_0`.
- **Steps/s**: the median over the heartbeat lines, and the gate A6 windows. A2: 688 steps/s per copy on average over
  30M, with a median 736 in 5-minute windows.
- **Truncations** (`game_end` stream), **dead ends**, and **visit-cap exits** (`run/forced_exits`).
- **Joker-order check** (owner, 17 Dec). The headline is the number of blinds the agent lost after a hand where a
  best joker order would have beaten the blind and the agent's order did not. Every such hand is reported beside it.
  So are:
  - the share of searched hands that were already on a best order;
  - mean and total points lost;
  - the counts of skipped hands (above 40,320 orders), `premise_fail` and `premise_untested` hands, and incomplete
    hands;
  - `lost_blinds_with_incomplete`. The headline is a lower bound, because hands the check could not search are left
    out.

  A copy with any self-check mismatch is refused. Limits: the check sees only the score at the moment of play. It
  does not count order effects outside scoring, such as Blueprint copying an economy joker.
- Also from the evaluator, descriptive:
  - skips per game and the tag taken;
  - vouchers;
  - win rate by number of skips;
  - median dollars at the Ante 5 and Ante 8 shops;
  - Ceremonial Dagger kills (`dagger_destroyed`);
  - training dead ends.
- **Learning curve.** The first 200 V3_DEV deals at the first checkpoint at or past 5, 10, 15, 20 and 25M, and at
  30M (`final.zip`). These are A2's curve points, run by the supervisor after the evaluation, beside A2's curve.

**The 15M look.** The 15M curve point (checkpoint 15,040,512, first 200 deals, 600 games) is reported beside A2's
15M point (6.2%). It is a look, not a stop rule. A2 was still rising at 30M (15.7% at 30M on the same 200 deals), so
small differences at 15M say little. An earlier look, during night 1 or the day between the nights, would
be an extra evaluation run. That needs its own approval. None is planned.

## The first-deal record: accept the gap (recommended)

A run with the joker layer wrote each env's first deal into its manifest (`train_ppo_baseline.py:1199-1200`,
`joker_layer.first_deals_callback`). A run without the layer does not. **Recommendation: accept this, with no new
callback.** Every v3 run already writes the same fact to `deals.jsonl`. It gets one row per deal started, with the
8 `reset` rows of a launch first (`v3_train.RecordingNativeVecEnv._started`). A2's `v3_0_short_s1/deals.jsonl`
starts with `TRAIN1x0_0` to `TRAIN1x7_0`. The smoke checks those 8 rows (`smoke_check.py`, "first deals"). A callback
would change the trainer for a record that already exists on disk, and it would need its own review. **Owner, 17 Dec:**
accepted, no callback (T2).

## Stop rules and monitoring

A2's, unchanged (`guard_v3noao.sh`, `gate_a6.sh`, `night_plan.md`):
- **Night modes.** Each night runs only the jobs its approval lists (`night_plan.md`):
  - **Night 1** (`night1`): the smoke at 23:00, then the three copies fresh. A failed smoke means nothing trains that
    night. It runs no evaluation, and it refuses to start if any copy's run folder already exists.
  - **Night 2** (`night2`): resume only. No smoke: if the smoke PASS does not name the job copy's head and module,
    nothing is launched. A copy with no checkpoint whose zip and resume bundle both match `artifacts.jsonl` is
    reported and not started. Night 2 never starts a copy fresh. `night2_check.sh` finds these cases by day, and
    `install_night.sh night2` refuses the night when the check fails.
- **Guard stops.** The guard stops the copies, and the next night refuses to install until a human reads
  `logs/guard.log`, on any of:
  - 5-second RSS above 8 GB;
  - point RSS above 6.5 GB at 2 heartbeats in a row;
  - swap growing across 3 heartbeats;
  - free memory below 15%;
  - the job folder above 10 GB;
  - battery below 20% while on battery;
  - any reference overflow or subsample.
- **Tracebacks.** A copy whose newest log holds a Traceback is not restarted. A copy gets at most 4 launches a night.
- **Gate A6** is a report only. 450 steps/s per copy passes the gate. Below 500 steps/s, the run is at risk of
  needing a third night.
- **ao_check and the panel gate.** If `ao_check` or `panel_valid.py` fails after the evaluation, the evaluation is
  not a result, and no curve runs. `ao_check` also runs on each curve point; a point that fails it is not a result.
- **Seeds.** No seed is dropped or replaced quietly. A stopped seed is reported and counts against robustness.

Monitoring: a T3 heartbeat at 23:25 (gate A6: the copies start about 23:08, the gate runs 10 minutes later and
samples for 2 minutes), then every 2 hours until 07:55. Tell the owner at once when the
guard stops the run. On 14-15 Dec a guard stop went unreported for 75 minutes.

## Cost

Two nights, at A2's measured speed (`night_plan.md`):
- **Night 1.** The smoke at 23:00 takes about 5-10 minutes. Then the 3 copies train until the 07:50 backstop: about
  21.5-23M steps per copy at 688-736 steps/s.
- **Night 2.** The copies resume and reach 30,007,296 steps around 02:00-02:30. Then the evaluation and the curves
  run, done around 03:00. The joker-order check adds about 12% at up to 6 jokers (checkpoint 2 review). It costs
  more on 8-joker boards, bounded by the 40,320-order cap.

## Disk

From A2's job folder (`du`, 17 Dec). A2 used about 5.9 GB in all.

| Item | A2 | No-AO baseline (estimate) |
|---|---|---|
| 3 run folders (31-34 kept checkpoints each, about 27 MB per zip, plus bundles, `deals.jsonl` and TensorBoard) | 3.2 GB | about 3.0 GB (no `joker_layer.jsonl`, which was 88 MB per copy) |
| Smoke run folder and its evaluation | 85 MB | about 90 MB per smoke |
| V3_DEV evaluation, 3,000 games | 515 MB | about 0.6 GB (plus the joker-order stream) |
| Curves, 6 × 600 games | 553 MB | about 0.65 GB |
| `.git` clone, native build, logs | 0.95 GB | about 0.95 GB |
| **Total** | **5.9 GB** | **about 5.3 GB**; the guard stops at 10 GB |

The tracked-file clone shares blocks with the worktree until a file changes. The free disk is checked when the job
copy is made (`make_job_copy.md`).

## Not proven before launch

- `smoke.sh` has never run. The dry run uses a fake smoke. `smoke_check.py` has run only on a smoke-shaped folder
  built around the unit 6 driver model and a 2-deal test evaluation (`tests/test_noao_smoke_check.py`). The first
  real smoke is night 1's, with the owner's approval (`night_plan.md`).
- `install_night.sh`, `hb.sh`, `gate_a6.sh` and `rss_sampler.sh` got `bash -n` only. They are A2's scripts with new
  names and the night modes, and A2's ran without a script fault. The guard's deadline and `night2_check.sh` ran in
  the dry run only; the guard's resource rules are A2's, unrun here.
- `panel_valid.py` ran on the tiny test panel (`tests/test_v3_eval.py`) and on A2's, A's and v3.0's recorded panels
  (all valid). It has not seen a real No-AO panel.
- `make_job_copy.md` has never been run.
- Speed on 1.3.0 is not measured. The native crate changed little in the hot path, and gate A6 reports it 10
  minutes in.
- The job copy, `py-v3noao` and its module do not exist yet (`make_job_copy.md`). `prelaunch_check.sh` passed on
  this worktree with `py-j130` (17 Dec). The check that the loaded module lives under `jobs/v3noao/run` waits for the
  copy.
