# Pre-registration: Sharpened Option A (`v3_jm_silu_ent_floor`, 22 Dec 2026)

**Status: APPROVED BY OWNER (22 Dec 2026, ~22:37 SGT — immediate launch override approved in a new campaign thread,
subject to fresh GPT-6.3-Astra read-only blocker review and AC Power check before each batch).** Freeze this file
(sha256 in `launch_log.tsv`) before launch.

Follows `v3_jm_silu_ent100` (entry 85): Batch 0 (`jm_silu_200m_ent100`, 200M) set a 3-seed record of **39.90%**
(`s1` 41.5%, `s2` 36.9%, `s3` 41.3%, sd 2.60 pp), and Batch 1 (`jm_silu_300m_ent100`, 300M) scored **38.10%**
(`s1` 38.7%, `s2` 38.8%, `s3` 36.8%, sd 1.13 pp). Both cured early move starvation (`6/6` seeds active), yet neither
matched earlier coupled `jm_silu_200m` copy `s1` (**46.3%**).

## Hypothesis (calibrated to raw logs)

Raw per-update training logs from `v3_jm_silu_200m` and `v3_jm_silu_ent100` revealed the exact `ent_coef` values
behind both failure modes:
1. **Early move starvation (`0–50M`):** Old coupled `jm_silu_200m` held `ent_coef = 0.0269` at 25M and starved 2/3
   seeds (`s2`, `s3`). Every `ent100` seed woke up once `ent_coef` fell below `0.0238` (actual wake-up `ent_coef`:
   `0.0233`, `0.0218`, `0.0217`, `0.0173`, `0.0152`).
2. **Late entropy collapse & cooldown (`100M–300M`):** Our 46.3% ceiling copy (`jm_silu_200m s1`) held
   `ent_coef = 0.0112` at 150M (`H = 0.744`, V3_DEV `34.4%`) and gained its final **`+11.9 pp` (`34.4% -> 46.3%`)**
   as `ent_coef` cooled from `0.0112` down to `0.0050` at 200M (`H = 0.452`). By contrast, `ent100` hit `0.0050` at
   100M, collapsing entropy to `H = 0.13–0.17` (`3x–4.5x` lower), locking all 6 copies into heavier blind-skipping
   (`5.69–5.92/g` vs `4.83/g`) and fewer packs (`5.50–6.06/g` vs `7.81/g`), and spiking Batch 1 `approx_kl` to
   `0.021–0.030`.

Lowering ONLY the starting penalty (`--ent-coef 0.020`) while decaying linearly to `--ent-final 0.005` over the full
run horizon (`200M` in Batch 0; `300M` in Batch 1):
- Keeps `@25M` `ent_coef = 0.0181` (200M) / `0.0188` (300M), strictly below `ent100`'s `0.0238` wake-up level so
  3/3 seeds unlock joker moves without early starvation.
- Preserves late-run exploration (`ent_coef = 0.0088` at 150M in Batch 0; `0.0125` at 150M and `0.0100` at 200M in
  Batch 1) while still cooling cleanly to `0.0050` at the finish for final policy polish.

## Code and setup (zero code changes, no Rust rebuild)

- Code: pushed `main` head after merging launchers + Astra blocker review, cloned cleanly to
  `jobs/v3_jm_silu_ent_floor/run`.
- Native module: unchanged `_native.abi3.so` (`sha256: 8226a97318d286a024665cc50135fa668bc85715e07e1328cc5c6684c97a0d51`,
  jackdaw `8eb474ef`) from wheel `7feed160`.
- Stack: Run B Metal NA stack with exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`).
- Core recipe: 8 envs x 1,024 steps, batch 2,048, 5 epochs, `lr 3e-4 -> 3e-5` linear, `ent` linear over full batch
  steps, `gamma 0.99`, `gae_lambda 0.95`, `--norm-reward`,
  `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`, `--keep-ckpt 2`, seeds `1 2 3`.

## Batches (`launchers/batches.tsv`, smart branching gate)

| # | Batch | Arm, seeds | Steps & schedules | Milestones kept | Routing / guard |
| --- | --- | --- | --- | --- | --- |
| 0 | `jm_silu_200m_ent020_005` | `jm200_e020_005`, s1–s3 | 200M (`lr 200M`, `ent 0.020 -> 0.005` over 200M) | 100M, 150M | Always runs first; AC power; guard stops if `substep_share > 0.50` x 3 past 15M, disk > 32 GB |
| 1 | `jm_silu_300m_ent020_005` | `jm300_e020_005`, s1–s3 | 300M (`lr 300M`, `ent 0.020 -> 0.005` over 300M) | 100M, 200M, 250M | Runs **ONLY IF** `gate_200m.py` exits `0` (`PASS_300M`); AC power; disk cap 48 GB |
| 2 | `jm_silu_200m_ent020_010` | `jm200_e020_010`, s1–s3 | 200M (`lr 200M`, `ent 0.020 -> 0.010` over 200M) | 100M, 150M | Fallback branch: runs **ONLY IF** `gate_200m.py` exits `2` (`FALLBACK_ENT010`); AC power; disk cap 32 GB |

## Smart branching gate (`launchers/gate_200m.py`)

Reads ONLY the validated V3_DEV panel (`panel_valid.validated_summary`, requiring `.VALID` and zero guard stops) and
Batch 0 training logs:
- **G0 (Completeness):** All 3 copies wrote `final.zip`, no `guard.STOPPED`, V3_DEV panel is `.VALID`.
- **G1 (No fidgeting):** Every copy has V3_DEV `cap_hits_total / 1000 < 1.0` and last-5-window training
  `substep_share < 0.25`.
- **G2 (Starvation fixed):** All 3 of 3 copies have V3_DEV `moves_per_game >= 1.0`.
- **G3 (Clear gain over 39.90% record):** Pooled V3_DEV win rate `>= 42.0%` and every copy `>= 30.0%`.
- **Branch routing:**
  - **`PASS_300M` (exit `0`):** `G0 & G1 & G2 & G3` -> launch Batch 1 (`3x300M`, `ent 0.020 -> 0.005`).
  - **`FALLBACK_ENT010` (exit `2`):** `G0 & G1 & G2`, every copy `>= 30.0%`, `38.0% <= pooled < 42.0%`, AND mean
    training policy entropy across `145M–155M` (`mean_h150`) `< 0.40` -> launch Batch 2 (`3x200M`,
    `ent 0.020 -> 0.010`) to settle the late-entropy floor experimentally instead of scaling a low-entropy curve.
  - **`STOP` (exit `1`):** Any other outcome (starvation, collapse, fidgeting, or `< 42%` despite healthy entropy) ->
    stop cleanly without launching Batch 1 or Batch 2.

## Evaluation & Disk/Runtime Estimate

Exact-FP32 `--fast-amx` V3_DEV (1,000 deals x 3 copies = 3,000 games), `ao_check.py`, `panel_valid.py`,
`finalize_panel.py`, `v3_eval.py --summary-only` (`.VALID`). Intermediate checkpoints (`100M/150M` for 200M batches;
`100M/200M/250M` for 300M batch) scored after completion for learning-curve analysis.

Batch 0: ~17 GB, ~2 h 20 m. Batch 1 (`PASS_300M`): ~26 GB, ~3 h 35 m (or Batch 2 fallback: ~17 GB, ~2 h 20 m).
Total ~43 GB max (152 GiB free on SSD), total ~6 h max.
