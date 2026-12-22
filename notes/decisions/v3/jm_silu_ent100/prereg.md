# Pre-registration: Decoupled-entropy `jm_silu` gated 3×200M → 3×300M (`v3_jm_silu_ent100`, 22 Dec 2026)

**Status: STAGED for owner-approved Option 1 immediate launch (22 Dec 12:35 SGT, daytime launch override approved;
requires AC Power before each batch).** Freeze this file (sha256 in `launch_log.tsv`) before launch.

Follows `v3_jm_silu_disc` (31.67% at 100M) and `v3_jm_silu_200m` (35.93% pooled; `s1` 46.3%, `s2` 31.1%, `s3` 30.4%,
entry 84).

## Hypothesis

In `v3_jm_silu_200m`, stretching both `lr` and `ent_coef` over 200M caused **early move starvation** on `s2` and `s3`:
`ent_coef` stayed near `0.03` twice as long during steps 0–40M, driving `P(MoveJoker)` down to `~0.0001` by 25M so
both copies stopped sampling joker moves (`0.02` moves/game) and capped out around 30.8%. Meanwhile `s1` escaped
starvation, hit **46.3%** V3_DEV win rate (0 cap hits, 4.20 moves/game), and was still climbing steeply (+11.9 pp
from 150M to 200M, +2.54 pp in 190–200M alone).

Decoupling the entropy decay horizon (`--ent-schedule-steps 100000000`, reproducing the exact 0–100M entropy curve
where 3 of 3 copies unlocked moves in `jm_silu_100m`, then holding `ent_coef = 0.005`) from the learning-rate decay
horizon (`--schedule-steps 200000000` in Batch 0, `300000000` in Batch 1) tests:
1. **Batch 0 (3 × 200M):** Does decoupling `ent_coef` eliminate early move starvation so all 3 seeds unlock joker moves
   cleanly at 200M without late fidgeting, lifting the 3-seed mean well above 35.93%?
2. **Batch 1 (3 × 300M, strictly gated on Batch 0 PASS):** Does continuing the unlocked recipe to 300M real steps
   exploit the unflattened late-run slope to push the 3-seed mean toward the 50% Red Deck bar?

## Code and setup

- Code: pushed `main` head after merging `--ent-schedule-steps` + GPT-6.3-Astra blocker review, cloned cleanly to
  `jobs/v3_jm_silu_ent100/run`.
- Native module: unchanged `_native.abi3.so` (`sha256: 8226a97318d286a024665cc50135fa668bc85715e07e1328cc5c6684c97a0d51`,
  jackdaw `8eb474ef`) from wheel `7feed160`. No Rust rebuild.
- Stack: Run B Metal NA stack with **exact SiLU** (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`).
- Locked core recipe: 8 envs × 1,024 steps, batch 2,048, 5 epochs, lr `3e-4 -> 3e-5`, entropy `0.03 -> 0.005` over
  `--ent-schedule-steps 100000000`, gamma 0.99, gae_lambda 0.95, `--norm-reward`,
  `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`, `--keep-ckpt 2`, seeds `1 2 3`.

## Batches (`launchers/batches.tsv`, strictly gated)

| # | Batch | Arm, seeds | Steps & schedules | Milestones kept | Gate / guard |
| --- | --- | --- | --- | --- | --- |
| 0 | `jm_silu_200m_ent100` | `jm200`, s1–s3 | 200M (`--schedule-steps 200M --ent-schedule-steps 100M`) | 100M, 150M | AC power; guard stops if `substep_share > 0.50` × 3 checks past 15M, disk > 32 GB |
| 1 | `jm_silu_300m_ent100` | `jm300`, s1–s3 | 300M (`--schedule-steps 300M --ent-schedule-steps 100M`) | 100M, 200M, 250M | **Runs ONLY if Batch 0 `gate_200m.py` exits 0 (`PASS`)**; AC power; disk cap 48 GB |

## Batch 0 → Batch 1 Gate (`launchers/gate_200m.py`)

Reads ONLY the validated V3_DEV panel (`panel_valid.validated_summary`, requiring `.VALID` and zero guard stops) and
Batch 0 training logs:
- **G0 (Completeness):** All 3 copies wrote `final.zip`, no `guard.STOPPED`, V3_DEV panel is `.VALID`.
- **G1 (No fidgeting):** Every copy has V3_DEV `cap_hits_total / 1000 < 1.0` and last-5-window training
  `substep_share < 0.25`.
- **G2 (Starvation fixed):** At least 2 of 3 copies (target 3/3) have V3_DEV `moves_per_game >= 1.0`.
- **G3 (Performance & no collapse):** Pooled V3_DEV win rate `>= 36.0%` (beats `jm_silu_200m`'s 35.93%) and every copy
  `>= 20.0%`.

If Batch 0 returns `FAIL` (exit 1), `chain.sh` logs the gate JSON and stops cleanly without launching Batch 1.

## Evaluation

Exact-FP32 route (all `BALATRO_*` unset), V3_DEV (1,000 deals × 3 copies = 3,000 games), `--fast-amx`, joker-order
check on, followed by `ao_check.py`, `panel_valid.py`, `finalize_panel.py`, and `v3_eval.py --summary-only` (`.VALID`).
Intermediate checkpoints (`100M/150M` for Batch 0; `100M/200M/250M` for Batch 1) may be scored after completion for
learning-curve analysis.

## Disk & runtime estimate

Batch 0: ~17 GB, ~2 h 15 m. Batch 1 (if gated PASS): ~26 GB, ~3 h 20 m. Checkout + panels: ~2 GB. Total ~45 GB
(192 GiB free on SSD).
