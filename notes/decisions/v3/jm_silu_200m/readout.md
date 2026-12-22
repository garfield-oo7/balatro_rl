# Readout: 3×200M `jm_silu` scaling (`v3_jm_silu_200m`)

Pre-registration: `prereg.md` (sha256 `fef4ef68392c464a018a1792b90bb853ca538c77bdc2c3fda08509e739ccc0fa`). Every launch,
power check, and exit status: `launch_log.tsv`. Machine-readable output: `readout.json`.
Code head: `1416f548` on branch `v3-jm-substep-discount` (`_native.abi3.so` sha256 `8226a973`, wheel `7feed160`,
jackdaw `8eb474ef`). Machine: MacBook M5 Pro (`Mac17,9`), 22 Dec 06:12 SGT to 08:19 SGT (2 h 07 min total on AC power;
exact SiLU with `BALATRO_METAL_FAST_SILU=0` and `BALATRO_AMX_FAST_SILU=0`).

## Result in one paragraph

All three copies completed 200M real steps in 125 minutes with zero crashes, zero guard stops, and a `.VALID` V3_DEV
panel (0 forced exits, 0 truncations, 0 dead ends, 0 masked actions, 0 AO1 firings, 0 duplicate training deals). Across
all 3 copies, `jm_silu_200m` scored **35.93% win rate** (1,078 of 3,000 games, copy sd 8.98 pp, Wilson 95% CI
`[34.24%, 37.67%]`) — beating 200M `v3_noao200m` (`tanh`, 27.10%) by **+8.83 percentage points** (deal-clustered 95%
CI `[+6.93, +10.73]` pp; paired sign test `p = 2.04e-20`) and 100M `jm_silu_100m` (31.67%) by **+4.27 pp**
(deal-clustered 95% CI `[+2.20, +6.30]` pp; sign test `p = 2.19e-5`). The huge copy-to-copy spread (sd 8.98 pp) reveals
a critical mechanism: **`s1` unlocked joker moves cleanly and rocketed to 46.3% V3_DEV win rate** (463 of 1,000, 0 cap
hits, 4.20 moves/game, accelerating +11.9 pp from 150M to 200M), whereas **`s2` (31.1%) and `s3` (30.4%) starved
`MoveJoker` down to ~0.02 moves/game by 25M** under the slower 200M entropy schedule and effectively trained as
200M `noao_silu`. Because only 1 of 3 copies activated joker moves on the 200M schedule, `46.3%` is a proof of ceiling,
not yet a 3-seed recipe mean.

## V3_DEV learning curve (100M / 150M / 200M) vs `v3_noao200m`

All three milestones were scored on the exact-FP32 `--fast-amx` route (1,000 deals per copy = 3,000 games per milestone,
all `ao_check.py` PASS, finalized `.gz`; 200M panel passed `panel_valid.py` `.VALID`):

| Checkpoint | `v3_noao200m` (`tanh`, no moves) | `jm_silu_200m` `s1` (moves ON) | `jm_silu_200m` `s2` (moves starved) | `jm_silu_200m` `s3` (moves starved) | `jm_silu_200m` Pooled (3 copies) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **100M** | 16.30% (`17.9 / 12.8 / 18.2`) | **24.5%** (`1.58` mv/g) | 16.5% (`0.00` mv/g) | 21.2% (`0.01` mv/g) | **20.73%** (sd 4.02 pp) |
| **150M** | 23.43% (`22.1 / 23.8 / 24.4`) | **34.4%** (`3.79` mv/g) | 24.4% (`0.01` mv/g) | 24.8% (`0.00` mv/g) | **27.87%** (sd 5.66 pp) |
| **200M** | 27.10% (`27.4 / 27.9 / 26.0`) | **46.3%** (`4.20` mv/g) | **31.1%** (`0.02` mv/g) | **30.4%** (`0.03` mv/g) | **35.93%** (sd 8.98 pp) |

### Per-copy 200M V3_DEV breakdown

| Copy | Wins / 1,000 | Win rate (Wilson 95% CI) | Mean blinds (skips) | Moves / game (undos) | Cap hits (total) | On best order | Blinds lost after rescue | Dagger destroyed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `s1` | **463** | **46.30%** `[43.23, 49.40]` | 15.715 (4.833) | **4.20** (0.10) | **0** | **71.98%** | **48** | **2** |
| `s2` | 311 | 31.10% `[28.31, 34.04]` | 14.427 (5.253) | 0.02 (0.00) | 1 | 68.38% | 92 | 7 |
| `s3` | 304 | 30.40% `[27.63, 33.32]` | 14.172 (5.611) | 0.03 (0.01) | 1 | 67.30% | 84 | 13 |
| **Pooled / Mean** | **1,078 / 3,000** | **35.93%** (sd 8.98 pp) | **14.771** (5.232) | 1.42 (0.04) | 2 | 69.25% | 224 (74.7/1k) | 22 |

### Head-to-head paired comparisons at 200M

- **vs `v3_noao200m` (200M `tanh`, 27.10%, matched seeds `s1–s3`):**
  - Pooled diff **+8.83 pp** (deal-clustered 95% CI `[+6.93, +10.73]` pp; copy-level Welch `t = 1.693`, `df = 2.05`,
    `p = 0.230` due to `s1` vs `s2`/`s3` bimodal spread; pooled discordant sign test 546 vs 281, `p = 2.04e-20`).
  - Beat `v3_noao200m` on **every matched seed**:
    - `s1`: **463 vs 274** (**+18.9 pp**, `p = 3.57e-27`)
    - `s2`: **311 vs 279** (**+3.2 pp**, `p = 0.0497`) — even with moves off!
    - `s3`: **304 vs 260** (**+4.4 pp**, `p = 0.0069`) — even with moves off!
- **vs `jm_silu_100m` (100M `jm_silu`, 31.67%, matched seeds `s1–s3`):**
  - Pooled diff **+4.27 pp** (deal-clustered 95% CI `[+2.20, +6.30]` pp; sign test 513 vs 385, `p = 2.19e-5`).
  - `s1`: **463 vs 339** (**+12.4 pp**, `p = 5.79e-13`); `s2`: 311 vs 295 (+1.6 pp); `s3`: 304 vs 316 (-1.2 pp).

Boss pass rate by ante on V3_DEV:

| Arm / Copy | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (win) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `v3_noao200m` 200M (`tanh`, 3 copies) | .973 | .955 | .942 | .903 | .797 | .644 | .449 | .271 |
| `jm_silu_100m` 100M (3 copies) | .977 | .957 | .942 | .911 | .817 | .690 | .515 | .317 |
| `jm_silu_200m` `s2`+`s3` mean (moves starved) | .987 | .965 | .951 | .916 | .828 | .690 | .514 | .308 |
| **`jm_silu_200m` `s1` (moves active)** | **.983** | **.965** | **.957** | **.927** | **.849** | **.748** | **.631** | **.463** |
| `jm_silu_200m` pooled (3 copies) | .985 | .965 | .953 | .920 | .835 | .709 | .553 | .359 |

## Raw 20M-bucket training trajectories (0 → 200M real steps)

| Real steps | `s1` share / moves / `cap` / train WR | `s2` share / moves / `cap` / train WR | `s3` share / moves / `cap` / train WR |
| --- | --- | --- | --- |
| 0–20M | .008 / 0.18 / .002 / 0.5% | .005 / 0.12 / .001 / 0.3% | .006 / 0.13 / .001 / 0.3% |
| 20–40M | .006 / 0.21 / .001 / 3.1% | **.000 / 0.00 / .000** / 2.4% | **.000 / 0.00 / .000** / 2.3% |
| 40–60M | **.075 / 3.04 / .048** / 7.0% | .000 / 0.00 / .000 / 5.0% | .000 / 0.00 / .000 / 5.0% |
| 60–80M | .119 / 5.28 / .029 / 13.6% | .000 / 0.00 / .000 / 7.3% | .000 / 0.01 / .000 / 7.5% |
| 80–100M | .090 / 4.08 / .004 / 19.2% | .000 / 0.02 / .001 / 10.1% | .000 / 0.01 / .000 / 11.5% |
| 100–120M | .095 / 4.43 / .004 / 24.1% | .000 / 0.00 / .000 / 14.4% | .000 / 0.01 / .000 / 17.2% |
| 120–140M | .109 / 5.33 / .001 / 28.3% | .001 / 0.02 / .000 / 18.1% | .000 / 0.00 / .000 / 21.0% |
| 140–160M | .093 / 4.60 / .000 / 32.0% | .000 / 0.01 / .000 / 22.6% | .001 / 0.03 / .001 / 23.4% |
| 160–180M | .093 / 4.61 / .001 / 36.1% | .001 / 0.02 / .001 / 27.1% | .001 / 0.02 / .000 / 26.3% |
| 180–200M | **.095 / 4.76 / .000 / 40.5%** | .001 / 0.03 / .000 / 30.8% | .000 / 0.01 / .000 / 29.4% |

Training ran at 26.6k (`s1`) to 28.3k (`s2`, `s3`) real steps/s per copy (~83k aggregate), RSS max 1.13 GB, swap flat
at 566 MB, and zero duplicate training deals (`1,759,692` / `1,788,699` / `1,772,707` distinct deals).

## Plain-language explanation: why `s1` hit 46.3% while `s2`/`s3` stayed at ~31%

This run uncovered two huge findings at once:

1. **Why `s2` and `s3` turned off joker moves under the 200M schedule ("early move starvation").**
   During early training (0–40M steps), the agent does not yet know how to build late-game `xMult` / `Blueprint`
   combos, so moving jokers has almost no immediate payoff. At the same time, two forces push the agent *away* from
   moving jokers: sub-step discounting (`gamma = 0.997`) and the `H_eff = (1 - p_M) * H_real` entropy bonus (which
   penalizes putting probability `p_M` on moves in proportion to `ent_coef`).
   - On the **100M schedule**, `ent_coef` fell fast enough that all 3 copies (`s1`, `s2`, `s3`) broke through and
     learned joker moves by 25–40M (`31.67%` mean, zero starved copies).
   - On the **200M schedule**, `ent_coef` stayed near its high starting value (`0.03`) for twice as long. On `s2` and
     `s3`, that extra 20M of downward pressure pushed the joker-move probability all the way down to `~0.0001` by 25M.
     Once an action's probability drops near zero, PPO almost never tries it again, so `s2` and `s3` never discovered
     how valuable joker moves become in late-game runs.
2. **What this accidental natural experiment proves.**
   - **SiLU widens its lead over `tanh` at 200M even without moves:** `s2` (31.1%) and `s3` (30.4%) averaged **30.75%**
     with moves silent, beating matched `v3_noao200m` `tanh` copies (`27.9%` / `26.0%`, avg 26.95%) by **+3.8 pp**.
   - **Active joker moves at 200M unlock 46%+ play:** `s1` kept `substep_share` rock-steady at 0.09–0.11 from 60M to
     200M (**0 cap hits** across 1,000 V3_DEV games, only 4.2 moves/game, only 2 jokers eaten by Ceremonial Dagger vs
     7–13 on `s2`/`s3`, and `blinds_lost_after_rescue` cut almost in half from 84–92 down to 48) and jumped to
     **46.3% V3_DEV win rate** — still climbing +11.9 pp between 150M and 200M and within striking distance of the
     project's **50% Red Deck goal**!

## Next-step recommendation (for owner decision)

To fix early move starvation on 200M+ runs so **all 3 seeds** unlock joker moves reliably like `s1` did, two clean
options (zero scripts, zero reward terms) stand out:
- **Option A (Recommended):** Decouple the `ent_coef` decay from `--timesteps` — e.g. keep `ent_coef` decaying over
  the first **100M** (or warm-start / resume `jm_silu_200m` from the 3 already-unlocked `jm_silu_100m` policies with a
  fresh LR decay, or add a small `--ent-schedule-steps 100000000` flag while keeping `--lr-schedule-steps 200000000`).
  Decoupling `ent_schedule_steps = 100M` from `lr_schedule_steps = 200M` is a tiny, principled change that reproduces
  `jm_silu_100m`'s 3-of-3 move activation while keeping full 200M learning-rate headroom.
- **Option B:** Test a gentle `--jm-substep-gamma 0.9985` or warm-start `s1–s3` from `jm_silu_100m` for +100M–200M more
  steps (re-annealing LR from `1.5e-4 → 1.5e-5` and entropy at `0.005`).
