# Readout: Joker-moves sub-step discounting canary and 3×100M `jm_silu` (`v3_jm_silu_disc`)

Pre-registration: `prereg.md` (sha256 `4bd13f4b518844d1680828910ace7dae24edaca2632f3ff03ea9ba72116f045a`). Every launch,
power check, and exit status: `launch_log.tsv`. Machine-readable outputs: `canary_check.json` and `readout.json`.
Code head: `1416f548` on branch `v3-jm-substep-discount` (`_native.abi3.so` sha256 `8226a973`, wheel `7feed160`,
jackdaw `8eb474ef`). Machine: MacBook M5 Pro (`Mac17,9`), 22 Dec 04:51 SGT to 06:07 SGT (1 h 16 min total on AC power;
exact SiLU with `BALATRO_METAL_FAST_SILU=0` and `BALATRO_AMX_FAST_SILU=0`).

## Result in one paragraph

Sub-step discounting (`--jm-substep-gamma 0.997 --jm-substep-lambda 0.95`) solved joker-move fidgeting and delivered
the project's largest single-recipe jump in v3. First, Batch 0 (`canary_jm_silu`, 3 copies × 15M real steps, seeds
1–3) **PASSED** every gate on every copy in 10 minutes (`substep_share` 0.0013–0.0317 vs `< 0.15`, `cap_hits`
0.000–0.003 vs `< 1.0`, `P(MoveJoker)` 0.0002–0.0106 vs `< 0.50`), eliminating the `s1` runaway (`0.390`) seen in
`canary_jm_tanh`. Second, Batch 1 (`jm_silu_100m`, 3 copies × 100M real steps, seeds 1–3) finished cleanly in 64
minutes with zero guard stops and scored **31.67% win rate** on V3_DEV (950 of 3,000 games; `s1` 33.9%, `s2` 29.5%,
`s3` 31.6%, copy sd 2.20 pp, Wilson 95% CI `[30.03%, 33.35%]`, `.VALID`). That beats the 6-copy `noao_silu` 100M
baseline (23.37%, sd 1.64 pp) by **+8.30 percentage points** (copy-level Welch `t = 5.779`, `df = 3.17`, two-sided
`p = 0.0089`; deal-clustered 95% CI `[+6.52, +10.08]` pp) and beats the 200M `v3_noao200m` `tanh` record (27.10%,
matched seeds 1–3) by **+4.57 percentage points** in half the training steps (deal-clustered 95% CI `[+2.40, +6.73]`
pp; paired sign test `p = 3.89e-6`).

## Part 1: Batch 0 canary (`canary_jm_silu`, 15M real steps)

All three copies completed 15M real steps in 10 minutes (~24.8k steps/s per copy) and wrote `final.zip` with no guard
stop. Every copy cleared all three pre-registered gates (`G1`, `G2`, `G4`):

| Copy | Real steps | G1 `substep_share` (< 0.15) | G2 `cap_hits` (< 1.0/ep) | G4 `P(MoveJoker)` (< 0.50) | Moves/ep | `canary_jm_tanh` `substep_share` | Result |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `s1` | 14.95M | **0.0013** | **0.000** | **0.00022** | 0.024 | 0.3896 (FAIL) | **PASS** |
| `s2` | 14.97M | **0.0317** | **0.003** | **0.01064** | 0.917 | 0.0771 (PASS) | **PASS** |
| `s3` | 14.95M | **0.0036** | **0.000** | **0.00058** | 0.090 | 0.0478 (PASS) | **PASS** |

Diagnostics (recorded, not deciding): `reroll_vs_run_b` was 0.78 (`s1`), 0.93 (`s2`), and 1.09 (`s3`). The `h_real_gap`
between move-offered and no-move states was 0.98 (`s1`), 0.96 (`s2`), and 0.86 (`s3`) nats.

## Part 2: Batch 1 (`jm_silu_100m`, 3 × 100M real steps)

### Per-copy V3_DEV results (exact-FP32 `--fast-amx`, 1,000 deals per copy)

All 3,000 games recorded 0 forced exits, 0 truncations, 0 dead ends, 0 masked actions, 0 AO1 firings, 0 scripted
reorders, and 0 duplicate training deals (`935,163` / `944,218` / `927,205` distinct deals across `s1`–`s3`). The panel
passed `ao_check.py`, `panel_valid.py`, `finalize_panel.py`, and `v3_eval.py --summary-only` (`.VALID`).

| Copy | Wins / 1,000 | Win rate (Wilson 95% CI) | Mean blinds (skips) | Moves / game (undos) | Cap hits (total) | On best order | Blinds lost after rescue |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `s1` | **339** | **33.90%** `[31.03, 36.89]` | 15.116 (4.650) | 4.98 (0.12) | 10 | 75.41% | 47 |
| `s2` | **295** | **29.50%** `[26.76, 32.40]` | 13.825 (5.655) | 8.36 (0.56) | 33 | 75.37% | 39 |
| `s3` | **316** | **31.60%** `[28.79, 34.55]` | 14.875 (4.641) | 4.72 (0.09) | 3 | 74.25% | 43 |
| **Pooled / Mean** | **950 / 3,000** | **31.67%** (sd 2.20 pp) | **14.605** (4.982) | **6.02** (0.26) | **46** (0.015/g) | **75.01%** | **129** (43.0/1k) |

### Head-to-head comparisons on V3_DEV

| Baseline | Baseline win rate (copies) | `jm_silu_100m` diff | Copy-level Welch `t` (`df`, `p`) | Deal-clustered 95% CI | On best order | Blinds lost after rescue (/1k) |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| `noao_silu` 100M (confirmation, `s7–s12`) | 23.37% (6, sd 1.64 pp) | **+8.30 pp** | `t = 5.779` (`df = 3.17`, `p = 0.0089`) | `[+6.52, +10.08]` pp | 66.8% → **75.0%** | 75.2 → **43.0** (-43%) |
| `v3_noao200m` 200M (`tanh`, `s1–s3`) | 27.10% (3, sd 0.98 pp) | **+4.57 pp** | `t = 3.281` (`df = 2.77`, `p = 0.0520`) | `[+2.40, +6.73]` pp | 67.4% → **75.0%** | 78.0 → **43.0** (-45%) |

Matched-seed breakdown against `v3_noao200m` (200M `tanh`): `jm_silu_100m` beat `v3_noao200m` on all three seeds:
`s1` 339 vs 274 (+6.5 pp, `p = 8.3e-5`), `s2` 295 vs 279 (+1.6 pp, `p = 0.39`), `s3` 316 vs 260 (+5.6 pp,
`p = 0.0015`). Pooled discordant deals: 504 won only by `jm_silu_100m` vs 367 won only by `v3_noao200m` (sign-test
`p = 3.89e-6`).

Boss pass rate by ante (share of games beating that ante's Boss Blind):

| Arm | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (win) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `noao_silu` 100M (6 copies) | .982 | .962 | .946 | .906 | .800 | .625 | .426 | .234 |
| `v3_noao200m` 200M (`tanh`, 3 copies) | .973 | .955 | .942 | .903 | .797 | .644 | .449 | .271 |
| **`jm_silu_100m` 100M (3 copies)** | **.977** | **.957** | **.942** | **.911** | **.817** | **.690** | **.515** | **.317** |
| Diff vs `noao_silu` 100M | -0.5 pp | -0.5 pp | -0.4 pp | +0.5 pp | +1.7 pp | **+6.5 pp** | **+8.9 pp** | **+8.3 pp** |

### Raw 10M-bucket training trajectories (0 → 100M real steps)

Every copy kept `substep_share` well controlled all the way to 100M even as `ent_coef` annealed 6× from 0.03 to 0.005,
and training win rate was still climbing sharply (+2.7 to +3.6 pp) in the final 10M bucket:

| Real steps | `s1` share / moves / `cap` / train WR | `s2` share / moves / `cap` / train WR | `s3` share / moves / `cap` / train WR |
| --- | --- | --- | --- |
| 0–10M | .011 / 0.27 / .002 / 0.1% | .016 / 0.37 / .002 / 0.0% | .011 / 0.25 / .001 / 0.1% |
| 10–20M | .003 / 0.09 / .000 / 0.7% | .022 / 0.63 / .008 / 0.7% | .002 / 0.06 / .000 / 0.7% |
| 20–30M | .016 / 0.55 / .021 / 2.9% | .068 / 2.60 / .037 / 2.9% | .005 / 0.17 / .005 / 2.1% |
| 30–40M | .052 / 2.15 / .046 / 6.6% | .106 / 4.46 / .071 / 5.9% | .084 / 3.64 / .132 / 4.8% |
| 40–50M | .106 / 4.66 / .076 / 11.0% | .098 / 4.15 / .007 / 9.0% | .127 / 5.75 / .131 / 8.8% |
| 50–60M | .085 / 3.81 / .029 / 15.5% | .111 / 5.24 / .019 / 12.1% | .110 / 5.14 / .041 / 13.8% |
| 60–70M | .096 / 4.55 / .025 / 20.6% | .105 / 4.98 / .013 / 16.7% | .088 / 4.18 / .017 / 17.9% |
| 70–80M | .084 / 4.05 / .013 / 25.8% | .124 / 6.13 / .011 / 21.1% | .135 / 7.07 / .058 / 22.3% |
| 80–90M | .077 / 3.74 / .015 / 28.8% | .113 / 5.62 / .010 / 24.6% | .110 / 5.50 / .010 / 23.9% |
| 90–100M | **.072 / 3.53 / .019 / 32.1%** | **.124 / 6.50 / .011 / 27.3%** | **.104 / 5.17 / .001 / 27.5%** |

Peak single-window `substep_share` across the entire 100M run was `0.200` (`s1`, at 49M), `0.271` (`s2`, at 33M), and
`0.256` (`s3`, at 43M). Training ran at 25.9k–26.5k real steps/s per copy (~78.5k aggregate), RSS stayed under 1.2 GB,
and swap stayed flat at 566 MB.

## Plain-language explanation

Previously, joker moves were treated as free sub-steps with `gamma = 1.0` and `gae_lambda = 1.0`. In PPO (Proximal
Policy Optimization), that meant shuffling jokers back and forth inherited 100% of the credit from the next real
action, so once exploration fell, policies drifted into endless pointless swapping. Adding a tiny 0.3% discount per
sub-step (`--jm-substep-gamma 0.997 --jm-substep-lambda 0.95`, roughly 0.9% over a 3-step move) flips that math:
pointless shuffling now slightly shrinks future value, while genuinely useful moves (putting `+Mult` before `xMult`,
moving `Blueprint` next to a strong joker, or positioning `Ceremonial Dagger`) gain far more than 0.9% and get
reinforced cleanly.

Two things stand out in the V3_DEV evaluation:
1. **The network genuinely learned joker ordering.** Without any script or rule, `on_best_order_share` rose from 66.8%
   to **75.0%**, `points_lost_mean` fell from ~1,700–1,965 down to **1,081**, and blinds lost specifically because of a
   bad joker order fell by **43%** (from 75.2 to 43.0 per 1,000 games), using only 6.0 moves per game (and only 0.26
   undos per game).
2. **The gain compounds in late antes.** Through Ante 4, `jm_silu_100m` and `noao_silu` pass bosses at almost identical
   rates (~91%). Starting at Ante 6 (+6.5 pp), Ante 7 (+8.9 pp), and Ante 8 (+8.3 pp), the gap blows wide open — right
   where multiplicative joker builds (`xMult`, `Blueprint`, scaling jokers) decide whether a run beats the Boss Blind.
   Being able to buy jokers in any order and arrange them later unlocks builds that a fixed-order agent cannot use well.

## Decision on optional overnight 200M scaling

All conditions of the owner-approved sharpened overnight gate are met:
- Every copy stayed clean through 100M (90–100M `substep_share` 0.072–0.124, `cap_hits` ≤ 0.019, zero collapses).
- `jm_silu_100m` beat `noao_silu` by +8.30 pp (`p = 0.0089`), improved joker ordering sharply, and was still climbing
  +2.7 to +3.6 pp in its final 10M steps.
- Clock is ~06:10 SGT on AC power with ~6 hours left before the 12:30 SGT cutoff (a fresh 3 × 200M batch needs ~2 h 20 m).

Per the owner's standing overnight authorization, proceeding to stage and launch **`jm_silu_200m`** (3 × 200M fresh with
`--schedule-steps 200000000 --keep-ckpt-at 100000000 150000000`) in `jobs/v3_jm_silu_200m/`.

## Open decisions for the owner (upon waking)

1. **Adopt `jm_silu` (`--joker-moves --slot-act silu --jm-substep-gamma 0.997 --jm-substep-lambda 0.95`) as the new v3 default** and merge `v3-jm-substep-discount` + readout into `main`.
2. **Close-out & publication:** Export `jm_silu_100m` (and `jm_silu_200m` once finished) to `data/jackdaw_1.3.0/v3_dev_eval.csv`, write the lab notebook entry, rebuild/publish the results page, and approve archiving/removing `jobs/v3_jm_silu_disc/` (and `jobs/v3_jm_silu_200m/`).
