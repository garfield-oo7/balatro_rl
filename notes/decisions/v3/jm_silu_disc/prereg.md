# Pre-registration: Joker-moves sub-step discounting canary + gated 100M `jm_silu` (22 Dec 2026)

**Status: STAGED for owner-approved extended window through 12:30 SGT (22 Dec 2026).** Approved by owner on 22 Dec
04:41 SGT ("Let's go with option A"). Freeze this file (sha256 in `launch_log.tsv`) before the first launch.

Follows `v3_silu_confirm` (entry 83, `../silu_confirm/readout.md`).

## Hypothesis

In `v3_silu_confirm`, `H_eff = (1 - p_M) * H_real` stopped move fidgeting on `s2` (0.077 sub-step share) and `s3`
(0.048), but `s1` still jumped to 0.390 sub-step share at 15M real steps. Root cause in `scripts/v3_buffer.py`:
joker-move sub-steps overrode PPO discounting to `gamma = 1.0, gae_lambda = 1.0` (17 Dec decision), letting any chain
of useless moves inherit 100% of the following committing action's positive advantage for free once entropy fell.

Adding gentle sub-step discounting (`--jm-substep-gamma 0.997 --jm-substep-lambda 0.95`, ~0.9% discount per 3-step
joker move, zero scripts, zero reward changes, keeping `H_eff` and the existing `max(10, 2 * n_jokers)` safety cap)
gives useless fidgeting a permanent negative TD advantage while leaving useful Blueprint/Dagger/+Mult-before-xMult
swaps strongly positive.

## Code and setup

- Code: pushed head of branch `v3-jm-substep-discount` (branched from `main` `8d2269cd`), cloned to
  `jobs/v3_jm_silu_disc/run`.
- Native module: unchanged `_native.abi3.so` (`sha256: 8226a97318d286a024665cc50135fa668bc85715e07e1328cc5c6684c97a0d51`,
  jackdaw `8eb474ef`) from wheel `7feed160`. No Rust rebuild.
- Stack: Run B's Metal NA stack with **exact SiLU** (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`), `--slot-act
  silu` (owner-approved default, 22 Dec 2026).
- Recipe: 8 envs x 1,024 steps, batch 2,048, 5 epochs, lr 3e-4 -> 3e-5, entropy 0.03 -> 0.005 over 100M, gamma 0.99,
  gae_lambda 0.95, `--norm-reward`, `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`,
  `--keep-ckpt 2 --keep-ckpt-at 30000000 60000000`.
- Window: owner-approved through 12:30 SGT on 22 Dec 2026 (`--stop-at 12:15 SGT`; no new 100M batch starts at or after
  10:30 SGT).

## Batches (`launchers/batches.tsv`, strictly gated)

| # | Batch | Arm, seeds | Steps | Gate / cap |
| --- | --- | --- | --- | --- |
| 0 | `canary_jm_silu` | `canary_jm_silu`, s1-s3 | 15M real each | 20-min wall cap; guard stops if `substep_share > 0.50` past 3M |
| 1 | `jm_silu_100m` | `jm_silu`, s1-s3 | 100M real each | **Runs ONLY if Batch 0 `canary_check.py` exits 0 (`PASS`)**; guard stops if `substep_share > 0.50` past 15M (3 consecutive checks) |

## Canary gates (`launchers/canary_check.py`; every gate, every copy)

Identical to `v3_silu_confirm` (calibrated in `../silu_confirm/canary_calibration.json`):
- **G1:** `move/substep_share` < 0.15 (mean of last 5 log windows)
- **G2:** `move/cap_hits` < 1.0 per episode (mean of last 5 log windows)
- **G4:** Mean `P(MoveJoker)` where a move is offered < 0.50 (4,000-step sampled probe from deal 1098950)
- **Completeness:** Every copy wrote its 15M `final.zip` and `guard.STOPPED` does not exist.

If Batch 0 returns `FAIL` (exit 1) or `INCOMPLETE` (exit 2), `chain.sh` records the canary result and stops cleanly
without launching Batch 1.

## Evaluation of Batch 1 (if launched and completed)

Exact-FP32 route (all `BALATRO_*` unset), V3_DEV (1,000 deals per copy = 3,000 games), `--fast-amx`, joker-order check
on, followed by `ao_check.py`, `panel_valid.py --run v3_jmsilu_jm_silu --seeds 1 2 3`, `finalize_panel.py`, and
`v3_eval.py --summary-only`. Primary comparison: `jm_silu` (3 copies) vs `noao_silu` (6 confirmation copies at 23.37%,
sd 1.64 pp) on V3_DEV win rate and joker-order `blinds_lost_after_rescue` / `on_best_order_share`. Collapse line: any
copy under 16% V3_DEV win rate.

## Disk estimate

3 canary copies (~1.2 GB) + 3 x 100M copies (~8.5 GB) + 1 V3_DEV panel (~0.1 GB) + checkout (~1.5 GB) = ~11.5 GB
(222 GiB free after `jobs/v3_silu_confirm/` cleanup).
