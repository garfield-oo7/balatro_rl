# No-AO baseline: pre-registration (DRAFT for the owner, 17 Dec 2026)

**DRAFT.** Not frozen. The owner approves it or changes it. Then it is frozen: its sha256 and commit go in a
`launch_log.tsv` row (campaign protocol step 2). The items marked **Owner** are open decisions.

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

**Primary number.** Pooled wins out of 3,000 with a Wilson 95% interval. Beside it, each copy's wins out of 1,000,
and the copy-level mean and sample sd. A recipe is judged across its copies.

**Usable as the reference** when both hold:
- the panel is valid: 1,000 deals per copy once each, no masked action taken, no dead end, no truncation, identity
  as pinned (minimum tests item 4);
- no copy collapses. A2's rule: a copy collapses below 33 of 1,000 wins.

Otherwise the baseline is not a reference, and the owner decides what follows.

**Reading against A2: descriptive only.** **Owner:** confirm. The difference from A2 is not a one-change test,
because four things differ between them:
- **AO.** A2 had AO1 in training and in evaluation (arm V3AO1). This is the change being measured.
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

So the report gives the difference (baseline minus A2) per training seed and pooled, with A2's deal-clustered
interval method (`ablation_a2/paired.py`). **Owner:** a gap under 3 points is read as "no measurable cost of
switching AO off". A2's pre-registration put the standard error of a difference of two 3-copy means at 2.2 to 2.5
points (`ablation_a2/hypothesis.md`), so 3 points is about 1.2 to 1.4 standard errors. A larger gap is reported with
its direction and the four caveats. It is never read as "AO is worth X". The 3-point line and the collapse line
above are this draft's proposals.

## Readout

These are pre-registered from build plan "Readout". Each is reported per copy and pooled, from
`v3_eval --summary-only` and the run folders:

- **Wins**, with a Wilson 95% interval (primary, above).
- **Mean blinds**, and mean distinct blinds.
- **Ante 5 Boss rate**: the share of games that beat Ante 5's Boss. Every ante's Boss rate is listed beside it.
- **Games played per 30M steps**: the `deals.jsonl` rows per copy. A2 had about 320,000-330,000 per copy (324,113,
  319,638 and 330,340 rows, which include the 8 resets of each launch).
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
small differences at 15M say little. **Owner:** an earlier look, during night 1 or the day between the nights, would
be an extra evaluation run. That needs its own approval. This draft has none.

## The first-deal record: accept the gap (recommended)

A run with the joker layer wrote each env's first deal into its manifest (`train_ppo_baseline.py:1199-1200`,
`joker_layer.first_deals_callback`). A run without the layer does not. **Recommendation: accept this, with no new
callback.** Every v3 run already writes the same fact to `deals.jsonl`. It gets one row per deal started, with the
8 `reset` rows of a launch first (`v3_train.RecordingNativeVecEnv._started`). A2's `v3_0_short_s1/deals.jsonl`
starts with `TRAIN1x0_0` to `TRAIN1x7_0`. The smoke checks those 8 rows (`smoke_check.py`, "first deals"). A callback
would change the trainer for a record that already exists on disk, and it would need its own review. **Owner:**
accept, or ask for the callback.

## Stop rules and monitoring

A2's, unchanged (`guard_v3noao.sh`, `gate_a6.sh`, `night_plan.md`):
- **Smoke.** It runs first, at 23:00. A failed smoke means nothing trains that night.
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
- **ao_check.** If it fails after the evaluation, the evaluation is not a result, and no curve runs.
- **Seeds.** No seed is dropped or replaced quietly. A stopped seed is reported and counts against robustness.

Monitoring: a T3 heartbeat at 23:15 (gate A6), then every 2 hours until 07:55. Tell the owner at once when the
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
- `install_night.sh`, `guard_v3noao.sh`, `hb.sh`, `gate_a6.sh` and `rss_sampler.sh` got `bash -n` only. They are
  A2's scripts with new names, and those ran A2 without a script fault.
- `make_job_copy.md` has never been run.
- Speed on 1.3.0 is not measured. The native crate changed little in the hot path, and gate A6 reports it 10
  minutes in.
- The job copy, `py-v3noao` and its module do not exist yet (`make_job_copy.md`). `prelaunch_check.sh` passed on
  this worktree with `py-j130` (17 Dec). The check that the loaded module lives under `jobs/v3noao/run` waits for the
  copy.
