# Pre-registration: Higher entropy floor and softer early decay (`v3_jm_silu_ent_floor`, Option A)

**Status: DRAFT (owner selected Option A on 22 Dec 2026; NO launch until owner approves a compute window and fresh
GPT-6.3-Astra review passes).**

Follows `v3_jm_silu_ent100` (entry 85): Batch 0 (`jm_silu_200m_ent100`, 200M) reached a new 3-seed record of **39.90%**
V3_DEV (`s1` 41.5%, `s2` 36.9%, `s3` 41.3%, sd 2.60 pp), and Batch 1 (`jm_silu_300m_ent100`, 300M) scored **38.10%**
(`s1` 38.7%, `s2` 38.8%, `s3` 36.8%, sd 1.13 pp). Both batches cured early joker-move starvation (`6/6` seeds active),
yet fell short of `jm_silu_200m` copy `s1` (`46.3%`).

## Hypothesis

In `v3_jm_silu_200m` and `v3_jm_silu_ent100`, a single scalar `ent_coef` had two conflicting jobs:
1. **Early training (0 to 50M):** A high `ent_coef = 0.030` penalized `MoveJoker` through
   `H_eff = (1 - p_M) * H_real` before late-game `xMult` synergies existed, starving `s2` and `s3` when `ent_coef`
   decayed slowly over 200M.
2. **Late training (100M to 300M):** Dropping `ent_coef` to `0.005` by 100M collapsed policy entropy to `0.10` to `0.17`
   (3x to 4.5x lower than `jm_silu_200m` `s1`'s `0.47` to `0.78`), locking every `ent100` copy into a blind-skipping
   (`5.69` to `5.92/g`), low-pack (`5.50` to `6.06/g`), low-voucher (`0.71` to `0.72/g`) local optimum and driving
   `approx_kl` to `0.021` to `0.030` in Batch 1.

Changing only the entropy schedule endpoints to **`--ent-coef 0.020 --ent-final 0.012 --ent-schedule linear
--ent-schedule-steps 200000000`** (with `--schedule-steps 200000000` for Batch 0) tests both mechanisms at once:
- Lowering the starting penalty by one third (`0.030 -> 0.020`) prevents early `MoveJoker` starvation across all 3 seeds.
- Raising the late floor (`0.005 -> 0.012`) holds policy entropy in the `0.45` to `0.75` band through 200M, keeping
  booster-pack and voucher discovery alive without high-LR policy churn.

## Locked recipe (zero code changes needed)

- Code: pushed `main` head (no Rust rebuild, `_native.abi3.so` sha256 `8226a973`, wheel `7feed160`, jackdaw `8eb474ef`).
- Stack: Run B Metal NA stack with exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`).
- Training flags: 8 envs x 1,024 steps, batch 2,048, 5 epochs, `--lr 0.0003 --lr-schedule linear --lr-final 3e-05`,
  **`--ent-coef 0.020 --ent-schedule linear --ent-final 0.012 --ent-schedule-steps 200000000`**,
  `--gamma 0.99 --gae-lambda 0.95 --norm-reward`,
  `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`,
  `--keep-ckpt 2 --keep-ckpt-at 100000000 150000000`, seeds `1 2 3`.

## Batches and strict gate

| # | Batch | Steps & schedules | Milestones kept | Gate / guard |
| --- | --- | --- | --- | --- |
| 0 | `jm_silu_200m_ent020_012` | 200M (`lr 200M`, `ent 0.020 -> 0.012` over 200M) | 100M, 150M | AC power; guard stops if `substep_share > 0.50` x 3 past 15M, disk > 32 GB |
| 1 (optional, gated) | `jm_silu_300m_ent020_012` | 300M (`lr 300M`, `ent 0.020 -> 0.012` over 300M) | 100M, 200M, 250M | Launches **only if** Batch 0 passes: `.VALID`, 3/3 active moves (`>= 1.0/g`), every copy `cap_hits/g < 1.0` and `last5 substep_share < 0.25`, pooled V3_DEV `>= 42.0%` (beats `ent100_200m`'s `39.90%` by `+2.1 pp`), every copy `>= 30.0%` |

## Evaluation and success criteria

Exact-FP32 `--fast-amx` V3_DEV (1,000 deals x 3 copies = 3,000 games), `ao_check.py`, `panel_valid.py`,
`finalize_panel.py`, `v3_eval.py --summary-only` (`.VALID`).

Primary success test (paired on V3_DEV against `jm_silu_200m_ent100`'s `39.90%`):
- **HELPS:** Deal-clustered 95% CI strictly above `0` AND `3/3` copies unlock joker moves (`>= 1.0` moves/g) with late
  policy entropy between `0.35` and `0.85` at 200M and higher `OpenBooster` / lower `SkipBlind` than `ent100_200m`.
- **Red Deck consistency bar check:** If pooled V3_DEV reaches `>= 50.0%` across two consecutive evaluated recipes with
  no loopholes, report to the owner before any Blue Deck work (`AGENTS.md`).

## Disk and runtime estimate

Batch 0: ~17 GB, ~2 h 15 m. Batch 1 (if gated PASS): ~26 GB, ~3 h 25 m. Total ~45 GB (requires owner approval before
staging/launch).
