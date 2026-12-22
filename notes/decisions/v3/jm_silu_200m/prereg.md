# Pre-registration: 3×200M `jm_silu` scaling (`v3_jm_silu_200m`, 22 Dec 2026)

**Status: STAGED under owner's standing overnight authorization (22 Dec 05:13 SGT) within the approved window through
12:30 SGT (`--stop-at 12:15 SGT`).** Triggered automatically after `jm_silu_100m` cleared every condition of the
sharpened overnight gate (`../jm_silu_disc/readout.md`). Freeze this file (sha256 in `launch_log.tsv`) before launch.

## Hypothesis

In `v3_jm_silu_disc` (`../jm_silu_disc/readout.md`), `jm_silu_100m` reached **31.67%** V3_DEV win rate (950/3,000,
`s1` 33.9%, `s2` 29.5%, `s3` 31.6%), beating 100M `noao_silu` (23.37%) by +8.30 pp (`p = 0.0089`) and 200M
`v3_noao200m` (`tanh`, 27.10%) by +4.57 pp in half the steps. Across 90–100M, training win rate was still climbing
+2.7 to +3.6 pp per 10M steps while `substep_share` stayed controlled (0.072–0.124, `cap_hits <= 0.019`).

Training the exact same `jm_silu` recipe fresh to **200M real steps** with `--schedule-steps 200000000` (matching
`v3_noao200m`'s schedule and 100M/150M milestones) tests:
1. Whether `jm_silu` gains another +3 to +6+ pp from 100M to 200M (as `noao_tanh` gained +5.0 pp from 22.1% to 27.1%).
2. Whether `--jm-substep-gamma 0.997 --jm-substep-lambda 0.95` keeps move fidgeting suppressed across a full 200M
   schedule where `ent_coef` spends twice as long at low values.

## Code and setup

- Code: unchanged pushed commit `1416f548` (`v3-jm-substep-discount`), cloned cleanly to `jobs/v3_jm_silu_200m/run`.
- Native module: unchanged `_native.abi3.so` (`sha256: 8226a97318d286a024665cc50135fa668bc85715e07e1328cc5c6684c97a0d51`,
  jackdaw `8eb474ef`) from wheel `7feed160`. No code or Rust changes.
- Stack: Run B Metal NA stack with **exact SiLU** (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`).
- Recipe: 8 envs × 1,024 steps, batch 2,048, 5 epochs, lr `3e-4 -> 3e-5`, entropy `0.03 -> 0.005` over **200M**
  (`--timesteps 200000000 --schedule-steps 200000000`), gamma 0.99, gae_lambda 0.95, `--norm-reward`,
  `--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`,
  `--keep-ckpt 2 --keep-ckpt-at 100000000 150000000`, seeds `1 2 3`.
- Window: `--stop-at 12:15 SGT`, start cutoff `09:30 SGT` (~2 h 15 m expected training + ~10 m evals).
- Guard (`guard.sh`): stops on non-finite metric, stall, RSS > 8 GB, swap growth, memory free < 15%, battery < 20% on
  battery, disk > 32 GB (`33554432` KB; 3 × 200M takes ~17 GB), or `substep_share > 0.50` across 3 consecutive 30s
  checks past 15M.

## Evaluation and comparisons

Exact-FP32 route (all `BALATRO_*` unset), V3_DEV (1,000 deals × 3 copies = 3,000 games), `--fast-amx`, joker-order
check on:
- **Primary:** 200M `final.zip` panel with `ao_check.py`, `panel_valid.py --run v3_jmsilu200_jm_silu --seeds 1 2 3`,
  `finalize_panel.py`, and `v3_eval.py --summary-only` (`.VALID`), compared paired on seeds `1–3` against
  `jm_silu_100m` (31.67%) and `v3_noao200m` (27.10%).
- **Secondary (learning curve, if time permits before 12:15 SGT):** V3_DEV eval of the `100M` and `150M` checkpoints
  (`ao_check.py` + `finalize_panel.py`) for a direct 100M / 150M / 200M curve against `v3_noao200m` (16.30% / 23.43% /
  27.10%).

## Disk estimate

3 × 200M copies (~17 GB) + V3_DEV panels (~0.1 GB) + checkout (~1.5 GB) = ~18.6 GB (210 GiB free on SSD).
