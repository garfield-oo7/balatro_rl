# Pre-registration: slot-activation and joker-moves screen (`v3-act-jm-sweep`)

Date: 2026-12-21, written about 03:05 SGT, before any training. Owner approval: Option B (the full 9-batch grid), "extend
till 130 PM SGT for the whole thing", given in the parent T3 thread (Perf 100k+ Neon Swarm) at about 02:24 SGT on 21 Dec
2026, and relayed to this thread with the brief. This approval extends tonight's machine window past the usual 08:00 SGT,
to 13:30 SGT, for this sweep only. MacBook (Apple M5 Pro, `Mac17,9`), on AC power.

## Question

1. **Activation screen (No-AO).** Does replacing `tanh` in `slot_head` with `softsign`, `leaky_relu` (0.1),
   `hardtanh` or `silu` change the 100M V3_DEV win rate against Run B (`tanh`, 21.73%,
   `notes/decisions/v3/noao100m_metal_na/readout.md`)? `shop_head` and `move_head` keep `tanh`.
2. **Joker moves after the fidget-tax fix.** Arm J (`--joker-moves`, the network orders its own jokers) with
   Fix A/B (`4704d762`) on the NA stack: how does it compare with Run B, and with the pre-fix `v3-jm-100m` (17.00%,
   `notes/decisions/v3/joker_moves/readout.json`)?
3. **Joker moves × activation.** The same four activations with `--joker-moves`, against `jm_tanh`.

This is a **screen** at 3 copies. It picks which stacks earn a 6-copy confirmation. It does not declare a winner.

## Batches (priority order; one change each against the named reference)

| # | Batch (`v3_actjm_<batch>_s1-s3`) | Extra flags | Reference |
| --- | --- | --- | --- |
| 1 | `jm_tanh` | `--joker-moves --slot-act tanh` | Run B; `v3-jm-100m` (pre-fix, older stack) |
| 2 | `noao_softsign` | `--slot-act softsign` | Run B |
| 3 | `noao_leaky_relu` | `--slot-act leaky_relu` | Run B |
| 4 | `noao_hardtanh` | `--slot-act hardtanh` | Run B |
| 5 | `noao_silu` | `--slot-act silu` | Run B |
| 6-9 | `jm_softsign`, `jm_leaky_relu`, `jm_hardtanh`, `jm_silu` | `--joker-moves --slot-act <act>` | `jm_tanh`; the No-AO batch with the same activation |

**What each comparison isolates, stated honestly.** Run B trained at `902c860f` with the venv's own `balatro_native`
(module `018a9c…`). Every batch here trains at `d05902b1` (the 24-hunk merge of `origin/main` with joker moves and Fix
A/B, plus the `--slot-act` code) with the isolated module `8226a973…`. So each batch against Run B measures its
activation or JM change **plus** the merged stack, as Run A did against the FP32 baseline. No batch trains No-AO `tanh`
at `d05902b1`; that control (`noao_tanh`) is missing from the grid and is listed as a follow-up for the owner. The
merge is not claimed to be game-identical or bit-identical to `902c860f`. `jm_tanh` against `v3-jm-100m` also changes
the trainer stack and the engine build (jackdaw `8eb474ef` vs `02635fb9`), so that comparison is descriptive only. The
JM activation batches against `jm_tanh` share code, module and switches and differ only in `--slot-act`.

## Recipe (frozen)

Run B's recipe plus `--log-interval 10` (the V3 default, printed explicitly), the batch's flags, and `--stop-at`
(local time equal to 13:20 SGT; no effect on a batch that finishes earlier):

`--policy v3 --obs-version v3 --reward v3 --native --discard-menu --shop-actions --actions 2304 --max-steps 1000
--shop-visit-cap 30 --timesteps 100000000 --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 --lr 0.0003
--lr-schedule linear --lr-final 3e-05 --ent-coef 0.03 --ent-schedule linear --ent-final 0.005 --schedule-steps
100000000 --gamma 0.99 --gae-lambda 0.95 --norm-reward --seed-in-prefix --torch-threads 2 --native-threads 3
--log-interval 10 --keep-ckpt 2 --keep-ckpt-at 30000000 60000000 --seed K --run-name v3_actjm_<batch>_sK`,
K = 1, 2, 3, three copies at once.

Switches: `BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2
BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1` (Run B's set).

Code and setup: commit `d05902b1` (local branch `v3-act-jm-sweep`, from `perf-100k-neon`; GPT-6.3-Astra review
`notes/decisions/advisor/perf_jm_slot_act_astra_review.md`, PASS, 0 blockers). Python `.venvs/py-j130-fast`, with
`PYTHONPATH=<job>/run/native/python` so that `balatro_native` loads the isolated module `_native.abi3.so` (sha256
`8226a973…`), extracted from wheel `7feed160…` (joker_moves + mimalloc + jackdaw `8eb474ef`). The venv's own
`balatro_native` predates `joker_moves` and is not touched.

The import check before launch: `import jackdaw, balatro_native` clean; `balatro_native.JACKDAW_SHA` is the full
40-character hash `8eb474efd23f…`, checked by prefix; `NativeEnv(..., joker_moves=True)` exposes `move_refs` (32, 5),
`pending` (16,) and `move_jokers` (16, 15).

## Evaluation

After each batch: its three `final.zip` on `V3_DEV` (deals 1100000-1100999, 1,000 per copy, 3,000 games),
`scripts/v3_eval.py --fast-amx`, joker-order check on, with **no `BALATRO_*` switch set** (exact-FP32 play route, as
Run B was scored), then `ao_check.py`, `panel_valid.py`, `finalize_panel.py` and `v3_eval.py --summary-only` (holds the
joker-order readout, `joker_order_check.readout`). The 30M and 60M checkpoints are scored at the end if time is left
before 13:15 SGT.

## Verdict rule (proposed by the agent, frozen before results; the owner may amend it)

Per batch against its reference: pool the 3,000 games, pair them by deal and copy index (s1 with s1, and so on), and
report the win-rate difference with a 95% interval clustered by deal and the sign test on discordant games, as the NA
readout did (`launchers/readout.py`).

- **Collapse**: a copy under 16.0% (No-AO) or under 12.0% (JM; the pre-fix JM copies were 15.5-19.1%).
- **Worse**: the interval lies wholly below 0.
- **Advance to 6-copy confirmation**: no collapse, no guard stop, and the point estimate at least -1.0 point from its
  reference. Among the activations that advance, rank by point estimate, then by real 100M aggregate steps/s.
- Anything else is reported as **inconclusive** or **not advanced**, with its numbers.

**Resolution limit.** Three copies with copy sd of 0.4-2.4 points cannot separate recipes that differ by less than
about 3 points. Nine batches against one reference also inflate the chance that one batch looks better by luck (about
one false "better" in 20 at the 95% level per comparison). The 6-copy confirmation is what decides.

Secondary, descriptive: copy mean ± sample sd of win rate and blinds beaten; Ante 1-8 boss pass rates; joker-order
lost blinds and best-order share; JM moves and undos per game; training curves (mean ante, entropy, approx KL, clip
fraction, value loss, explained variance) at 10M, 30M, 60M and 100M; wall time and real aggregate steps/s.

## Stop rules and monitoring

Guard (`jobs/v3_act_jm_sweep/guard.sh`, from the NA validation's): a non-finite training metric, RSS over 8 GB (or
6.5 GB at two heartbeats), swap growth over three heartbeats, free memory under 15%, the batch's runs and logs over
16 GB, a non-zero `ref_overflow`/`subsampled`, battery under 20% on battery, or a live copy with no step progress
across two 5-minute heartbeats. **A guard stop or crash stops only that batch**: the chain records the reason in
`launch_log.tsv` and starts the next batch. The unbounded activations (`leaky_relu`, `silu`) are the likely cases.

Chain (`jobs/v3_act_jm_sweep/chain.sh`, launchd `balatro.v3actjm.chain`, under `caffeinate -i`): before each batch,
on AC power (otherwise the chain aborts) and the SGT clock before 12:45 (otherwise no further batch starts). Every
copy carries `--stop-at` = 13:20 SGT; a copy stopped by it writes no `final.zip` and is not scored at 100M.

## Expected cost

- Wall time: No-AO batches about 56 min (Run B: 55.7 min) and JM batches about 60-100 min (the pre-fix JM run took
  97 min on the older stack), plus 1-3 min of evaluation each. Total about 9.5-11 h from about 03:10 SGT. The last
  batch (`jm_silu`) or two may not fit before the 12:45 SGT start cutoff.
- Disk: about 8.5 GB per batch before `finalize_panel` (Run B: 8.4 GB of runs), about 75 GB for all nine against
  228 GB free.

## Deviations from the protocol

- The machine window runs past 08:00 SGT, to 13:30 SGT, by the owner's explicit approval for this sweep.
- `d05902b1` is on no remote. The job copy is an APFS clone of the clean local head (own `.git` from a local clone,
  `git status` empty); pushing is left to the owner.
- The chain runs unattended; this thread checks it during the night and writes one readout for all batches at the end.
- Missing control: no `noao_tanh` batch at `d05902b1` (see "What each comparison isolates").

## Amendment 1 (owner, 21 Dec 2026 about 03:04 SGT, after batch 1 started)

Owner, in the parent thread: "till it not stop until all 9 finish tonight". The parent relayed: no 12:45, 13:20 or 13:30
SGT cutoff; run all nine batches, their V3_DEV evaluations and the 30M/60M milestone evaluations to the end. Safety
gates stay: AC power before every batch, the guard (a failed batch is logged and the chain moves on), and `ao_check`,
`panel_valid`, the joker-order readout and `finalize_panel` after every batch.

How it was applied without touching the running batch:
- `train_batch.sh` no longer passes `--stop-at`, from batch 2 onward. Batch 1 (`jm_tanh`) keeps its `--stop-at` of
  13:20 SGT, about 10 hours after it finishes.
- `chain.sh` no longer has the 12:45 SGT start cutoff or the 13:25 SGT milestone cutoff. Both files were replaced
  with `mv`, so the running processes keep reading their old, open copies.
- The first chain process still holds the old cutoffs in memory. A second launchd job (`balatro.v3actjm.chain2`,
  `chain_next.sh`) waits for that process to exit, then runs the amended `chain.sh`. The amended chain skips every
  batch with a `status/` marker and runs what is left: unstarted batches and missing milestone evaluations.
  If the old chain finishes everything, the amended chain finds nothing to do.
- Expected end: about 13:30-13:45 SGT for the last 100M batch and its evaluation, plus about 20 min of milestone
  evaluations (JM batches about 77 min each at 21.8k timesteps/s per copy; No-AO about 56 min).

## Amendment 2 (owner, 21 Dec 2026 03:39 SGT)

Batch 1 (`jm_tanh`) fidgeted with its jokers (at 03:38 SGT: 70-86% of env steps were move sub-steps, 73-148 moves per
episode against 4-11 in the pre-fix run, real steps 35.1M/17.9M/21.5M of 100M). The owner chose to stop it, run the four
No-AO activation batches, and hold the four JM batches until the fidgeting is diagnosed. `jm_tanh` is stopped with its
files kept; `jm_softsign`, `jm_leaky_relu`, `jm_hardtanh` and `jm_silu` carry "held by owner" status markers and are
not run tonight. Questions 2 and 3 of this pre-registration get no 100M answer from this sweep; the fidgeting is
written up as a finding.

## Amendment 3 (owner, 21 Dec 2026 about 04:05 SGT)

Owner: "once the ao runs finish overnight then go ahead and do the jm runs till the deadline proposed above". So after
the four No-AO batches and their milestone evaluations, the four held JM batches (`jm_softsign`, `jm_leaky_relu`,
`jm_hardtanh`, `jm_silu`, in that order) run until the 13:30 SGT deadline. `jm_tanh` stays stopped.
- The amended `chain.sh` (run by `chain_next.sh` after the first chain exits) releases the hold markers, starts no JM
  batch after 12:45 SGT, and `train_batch.sh` gives every JM copy `--stop-at` = 13:20 SGT.
- Expectation, stated before the runs: with the batch-1 fidgeting rates (4-9k real steps/s per copy), one JM batch
  starting about 08:00 SGT reaches roughly 70-100M real steps by 13:20, so it may stop short of 100M; a second JM batch
  is unlikely to start. A copy stopped by `--stop-at` writes no `final.zip` and is not scored at 100M; it is reported
  from its training curves (moves, sub-step share, mean ante) against `jm_tanh` and the pre-fix run.
