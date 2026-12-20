# Pre-registration: 3×100M No-AO validation of Metal 4 Neural Accelerators (`v3_noao100m_na_*`)

Date: 2026-12-20, written 23:40 SGT before any training. Owner approval: both runs tonight, in sequence (relayed by the
parent T3 thread, given about 23:25 SGT on 20 Dec 2026). Machine window: MacBook, 23:00-08:00 SGT, on AC power.

## Question

Does the opt-in Metal 4 Neural Accelerator trainer (`BALATRO_METAL_NA=1`, B-NA1 v2: FP16 forward and BF16 backward
matrix multiplies with FP32 accumulation) train agents that play as well as the exact-FP32 trainer? And does adding
the B1+B2 fast `tanh` on top of it keep that quality while reaching the 100,000 steps/s production speed?

## Arms (one change each, against a named baseline)

| Arm | Run name | Switches | Compared with |
| --- | --- | --- | --- |
| Baseline (done 19 Dec) | `v3_noao100m` | none set (exact FP32), `da53f784`, `py-j130`, jackdaw `02635fb9` | |
| Run A | `v3_noao100m_na_exact` | `BALATRO_METAL_NA=1`, `BALATRO_METAL_FAST_TANH=0`, `BALATRO_AMX_FAST_TANH=0` | baseline |
| Run B | `v3_noao100m_na_b1b2` | `BALATRO_METAL_NA=1`, `BALATRO_METAL_FAST_TANH=1`, `BALATRO_AMX_FAST_TANH=1` | Run A, and baseline |

Both arms also set `BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1
BALATRO_AMX_THREADS=2 BALATRO_GPU_FLOCK=1`.

**What Run A isolates, stated honestly.** Run A differs from the baseline by more than NA. It also runs on the newer
code (`902c860f`: Tier A `3453cff3` and the fast-scorer merge `d0edf3ec`, jackdaw fork `8eb474ef`) and with the
scheduling switches above. The fast scorer is proven game-identical (0 of 9,000 eval game diffs and bit-identical
training losses, `notes/decisions/v3/perf_jackdaw/results.md`). Tier A's exact mode changes the order of some float
reductions (`3453cff3` commit message: coalesced 2-stage reductions, single-pass fp64 LayerNorm, pairwise sums), so
it is not claimed bit-identical to `da53f784`. Run A therefore measures "the whole new stack with NA and exact tanh"
against the FP32 baseline. Run B against Run A isolates the B1+B2 fast tanh alone: the code, venv and every other
switch are identical.

## Recipe (frozen)

The `args` block of `v3_noao100m_s1/manifest.json`, unchanged. Checked on the smoke runs: the manifests' `args` differ
from the baseline's only in `run_name` and `timesteps`, and their `effective.v3` blocks are identical.

`--policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304 --max-steps 1000
--shop-visit-cap 30 --timesteps 100000000 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --lr 0.0003
--lr-schedule linear --lr-final 3e-05 --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --schedule-steps
100000000 --gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix --torch-threads 2 --native-threads 3
--keep-ckpt 2 --keep-ckpt-at 30000000 60000000 --seed K --run-name <run>_sK`, K = 1, 2, 3, three copies at once,
started 0.4 s apart.

Code and setup: commit `902c860f` (local branch `perf-100k-neon`; not on any remote, see Deviations),
`.venvs/py-j130-fast` (module sha256 `018a9c032b52…`, jackdaw `8eb474ef`, v2 digest `9eb6bf3b23…`).

## Evaluation

Each arm's three `final.zip` on `V3_DEV` (deals 1100000-1100999, 1,000 per copy, 3,000 games), `scripts/v3_eval.py
--fast-amx`, joker-order check on, then `panel_valid.py`, `ao_check.py` and `finalize_panel.py`. The evaluation runs
with no `BALATRO_*` switch set, so all three arms are scored by the same exact-FP32 play route as the baseline. A
Run B model trained with fast tanh is therefore played with exact tanh. The 30M and 60M checkpoints are kept but not
evaluated tonight (only the final evaluation is approved); evaluating them is an owner decision.

## Verdict rule (proposed by the agent, frozen before results; the owner may amend it)

Primary, per comparison (A vs baseline, B vs baseline, B vs A): pool the 3,000 games and pair them by deal and copy
index (s1 with s1 and so on), as `notes/decisions/v3/noao_100m/readout.json` did. Report the win-rate difference with a
95% confidence interval clustered by deal, and the sign test on discordant games.

- **Parity holds** when the interval's lower bound is above −3.0 points and no copy collapses.
- **Collapse**: a copy's V3_DEV win rate under 16.0% (the baseline's copies are 21.4%, 21.5% and 23.4%).
- **Worse**: the interval lies wholly below 0 and its lower bound is under −3.0 points.
- Anything else is **inconclusive**, reported as such.

Secondary, descriptive: copy-level mean ± sample sd of win rate and mean blinds beaten (a recipe is judged across its
copies); Ante 1-8 boss pass rates; mechanics per game; joker-order lost blinds; the training curves at 30M, 60M and
100M (mean ante reached, mean rounds reached, training win rate, entropy, approx KL, clip fraction, value loss,
explained variance); wall time and aggregate steps/s.

**Resolution limit.** Three copies with a copy-level sd near 1.1 points cannot separate recipes that differ by less
than about 3 points. The deal-paired interval is narrower, but it treats the three copies as fixed and so understates
the seed-to-seed spread. A parity verdict means "no loss larger than about 3 points", not "identical".

## Stop rules and monitoring

Automatic (`jobs/v3noao100m_na/guard.sh`, copied from the baseline's `guard_100m.sh`): any non-finite training
metric, RSS over 8 GB (or 6.5 GB at two heartbeats), swap growth over three heartbeats, free memory under 15%, the job
folder over 16 GB, a non-zero `ref_overflow`/`subsampled`, battery under 20% on battery power, and (new) a live copy
that makes no step progress across two 5-minute heartbeats.

At about 10M steps the agent compares each copy's log with the baseline's at the same step (approx KL, clip fraction,
entropy, value loss, explained variance, mean ante reached, training steps/s). Abort line: a copy's mean ante or mean
rounds reached under half of the baseline's at the same step, or a non-finite value. The arm is then stopped, its
folders kept, and the owner gets a diagnosis.

Chain gate (`jobs/v3noao100m_na/chain.sh`, under launchd `balatro.v3noao100m_na.chain`): before each launch, AC power
and at least 60 minutes left in the 23:00-08:00 SGT window. Before Run B also: Run A's three copies exited 0, no
guard stop, and Run A's evaluation and checks passed.

## Expected cost

- Wall time: about 50-52 min per arm at 96-100k aggregate steps/s (baseline: 106.8 min at 15.6k steps/s per copy),
  plus about 1-2 min for each evaluation. Whole night about 1 h 50 min: end near 01:35 SGT.
- Disk: the baseline's job folder ended at 10.3 GB (3 copies, `--keep-ckpt 2` plus 30M and 60M). Expect about 10-11
  GB per arm, about 21 GB in total, against 241 GB free. Guard cap 16 GB per arm.

## Deviations from the protocol

- `902c860f` is on no remote branch. The protocol asks for job copies of a pushed head, and pushing needs the owner's
  request, so the job copies are APFS clones of the local commit (self-contained `.git`, HEAD detached at
  `902c860f`, `git status` empty). Pushing is left to the owner.
- The heartbeat is a background wait in this thread plus a T3 scheduled task.

## Follow-up (not tonight)

`--slot-act softsign` (`x / (1 + |x|)` in place of `tanh` in `slot_head`) as a one-variable follow-up, after Run A and
Run B are compared, with its own design, review and owner approval.
