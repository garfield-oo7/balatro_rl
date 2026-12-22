# Readout: Decoupled-entropy `jm_silu` gated 3x200M to 3x300M (`v3_jm_silu_ent100`)

Pre-registration: `prereg.md` (sha256 `5731232b11f81b1d19cb73e68dabc1fcde0259de5f71a68cd6f76ae9212f9b08`).
Launch, power, gate, and milestone log: `launch_log.tsv`.
Gate verdict: `gate_200m.json`.
Machine-readable tables and trajectories: `readout.json`.
Code head: `b407d365` on `origin/main` (`_native.abi3.so` sha256 `8226a973`, wheel `7feed160`, jackdaw `8eb474ef`).
Machine: MacBook M5 Pro (`Mac17,9`), 22 Dec 2026, 12:46 SGT to 18:49 SGT on AC power (exact SiLU with `BALATRO_METAL_FAST_SILU=0` and `BALATRO_AMX_FAST_SILU=0`).

## Result in one paragraph

Both batches finished cleanly on AC power with zero crashes, zero guard stops, and `.VALID` exact-FP32 V3_DEV panels (zero forced exits, truncations, dead ends, masked actions, AO1 firings, or joker-order self-check mismatches across all 6,000 final evaluation games and 15,000 intermediate milestone games).
Batch 0 (`jm_silu_200m_ent100`, 3 copies at 200M real steps) set a new 3-seed project record of **39.90% win rate** (1,197 of 3,000 games, copy sd 2.60 pp, Wilson 95% CI `[38.16%, 41.66%]`).
Batch 0 beat `jm_silu_200m` (35.93%) by **+3.97 pp** (deal-clustered 95% CI `[+1.83, +6.20]` pp; paired sign test `p = 9.89e-5`), beat `jm_silu_100m` (31.67%) by **+8.23 pp** (`[+6.20, +10.37]` pp; `p = 4.71e-16`), and beat `v3_noao200m` (27.10%) by **+12.80 pp** (`[+10.63, +15.03]` pp; `p = 2.16e-38`).
Every Batch 0 copy unlocked joker moves (`4.68` to `6.34` moves per game, 5 total cap hits in 3,000 games, 75.1% on best joker order), passing all four gates in `gate_200m.py` and launching Batch 1 (`jm_silu_300m_ent100`, 3 copies at 300M real steps).
Batch 1 also unlocked joker moves on all three copies (`6/6` across the campaign, confirming that `--ent-schedule-steps 100M` eliminated permanent move starvation), yet scored **38.10% win rate** (1,143 of 3,000, copy sd 1.13 pp, Wilson 95% CI `[36.38%, 39.85%]`), which is **-1.80 pp below Batch 0** (deal-clustered 95% CI `[-3.63, +0.07]` pp; `p = 0.0645`).
None of the six `ent100` copies matched `jm_silu_200m` copy `s1` (46.3%).
The training logs and V3_DEV mechanics point to one cause: flooring `ent_coef` at `0.005` by 100M collapsed policy entropy to `0.13` to `0.17` between 150M and 200M (down to `0.10` by 300M, compared with `0.78` at 150M and `0.47` at 200M on `jm_silu_200m` `s1`).
That early entropy drop locked all six `ent100` copies into a blind-skipping, low-pack, low-voucher strategy before late learning could discover stronger shop lines, and in Batch 1 high mid-run learning rates (`1.2e-4` to `2.1e-4`) against a near-deterministic policy drove `approx_kl` up to `0.021` to `0.030`.

## V3_DEV learning curves across batches and baselines

Every milestone was scored on exact-FP32 `--fast-amx` (1,000 V3_DEV deals per copy = 3,000 games per milestone, `ao_check.py` PASS, finalized `.gz`; final 200M and 300M panels also passed `panel_valid.py` `.VALID`).

| Recipe (`schedule_steps` / `ent_steps`) | 100M | 150M | 200M | 250M | 300M | Copy SD at final |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `v3_noao200m` (`tanh`, no moves, 200M / 200M) | 16.30% | 23.43% | 27.10% | - | - | 0.98 pp |
| `jm_silu_100m` (100M / 100M) | 31.67% | - | - | - | - | 2.20 pp |
| `jm_silu_200m` (200M / 200M; `s1` active, `s2`/`s3` starved) | 20.73% | 27.87% | 35.93% (`s1` 46.3%) | - | - | 8.98 pp |
| **Batch 0: `jm_silu_200m_ent100` (200M / 100M)** | **25.43%** | **33.87%** | **39.90%** | - | - | **2.60 pp** |
| **Batch 1: `jm_silu_300m_ent100` (300M / 100M)** | 24.50% | - | 32.70% | 37.07% | **38.10%** | **1.13 pp** |

Per-copy milestone win rates (V3_DEV, 1,000 deals per copy):

- Batch 0 (`jm_silu_200m_ent100`):
  - `100M`: `s1` 24.7%, `s2` 25.9%, `s3` 25.7% (pooled 25.43%, sd 0.64 pp).
  - `150M`: `s1` 32.4%, `s2` 32.4%, `s3` 36.8% (pooled 33.87%, sd 2.54 pp).
  - `200M`: `s1` 41.5%, `s2` 36.9%, `s3` 41.3% (pooled **39.90%**, sd 2.60 pp).
- Batch 1 (`jm_silu_300m_ent100`):
  - `100M`: `s1` 21.9% (`0.00` moves/g), `s2` 25.2% (`3.20` moves/g), `s3` 26.4% (`4.10` moves/g) (pooled 24.50%, sd 2.33 pp).
  - `200M`: `s1` 30.9% (`8.71` moves/g, woke up right after 100M), `s2` 35.6%, `s3` 31.6% (pooled 32.70%, sd 2.54 pp).
  - `250M`: `s1` 36.3%, `s2` 39.2%, `s3` 35.7% (pooled 37.07%, sd 1.87 pp).
  - `300M`: `s1` 38.7%, `s2` 38.8%, `s3` 36.8% (pooled **38.10%**, sd 1.13 pp).

## Final per-copy V3_DEV breakdown

| Batch / Copy | Wins / 1,000 | Win rate (Wilson 95% CI) | Mean blinds | Skips / g | Packs / g (Cel / Buf) | Vouchers / g | Moves / g (cap hits) | Best joker order | Blinds lost after rescue | Dagger kills |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B0 `s1` | 415 | 41.50% `[38.48, 44.58]` | 14.86 | 5.46 | 6.42 (4.59 / 1.78) | 0.72 | 5.12 (0) | 72.8% | 35 | 19 |
| B0 `s2` | 369 | 36.90% `[33.96, 39.94]` | 14.38 | 5.79 | 5.20 (3.42 / 1.74) | 0.65 | 4.68 (0) | 76.3% | 30 | 7 |
| B0 `s3` | 413 | 41.30% `[38.29, 44.38]` | 14.47 | 5.81 | 6.55 (4.34 / 1.86) | 0.79 | 6.34 (5) | 76.0% | 30 | 13 |
| **B0 Pooled** | **1,197 / 3,000** | **39.90%** `[38.16, 41.66]` | **14.57** | **5.69** | **6.06** (4.12 / 1.79) | **0.72** | **5.38** (5) | **75.1%** | **95** (31.7/1k) | **39** |
| B1 `s1` | 387 | 38.70% `[35.73, 41.76]` | 14.27 | 5.93 | 5.43 (3.69 / 1.72) | 0.68 | 6.98 (8) | 74.4% | 40 | 3 |
| B1 `s2` | 388 | 38.80% `[35.83, 41.86]` | 14.18 | 6.03 | 5.21 (3.24 / 1.97) | 0.71 | 5.64 (3) | 75.9% | 33 | 0 |
| B1 `s3` | 368 | 36.80% `[33.87, 39.83]` | 14.08 | 5.81 | 5.84 (3.78 / 1.76) | 0.74 | 4.23 (0) | 74.1% | 40 | 0 |
| **B1 Pooled** | **1,143 / 3,000** | **38.10%** `[36.38, 39.85]` | **14.18** | **5.92** | **5.50** (3.57 / 1.82) | **0.71** | **5.62** (11) | **74.8%** | **113** (37.7/1k) | **3** |
| *Ref: `jm_silu_200m` `s1`* | *463* | *46.30%* `[43.23, 49.40]` | *15.72* | *4.83* | *7.81 (5.75 / 2.03)* | *1.00* | *4.20 (0)* | *72.0%* | *48* | *2* |

## Head-to-head paired comparisons on V3_DEV (1,000 shared deals)

| Comparison | Pooled diff | Deal-clustered 95% CI | Copy-level Welch `t` (`df`) | Discordant sign test (`A` vs `B`) | Matched seeds (`s1` / `s2` / `s3`) |
| --- | ---: | --- | --- | --- | --- |
| **B0 (`ent100_200m`) vs `jm_silu_200m`** | **+3.97 pp** | `[+1.83, +6.20]` pp | `0.735` (`2.33`) | `520` vs `401` (`p = 9.89e-5`) | `-4.8` / `+5.8` / `+10.9` pp |
| **B0 (`ent100_200m`) vs `jm_silu_100m`** | **+8.23 pp** | `[+6.20, +10.37]` pp | `4.186` (`3.89`) | `588` vs `341` (`p = 4.71e-16`) | `+7.6` / `+7.4` / `+9.7` pp |
| **B0 (`ent100_200m`) vs `v3_noao200m`** | **+12.80 pp** | `[+10.63, +15.03]` pp | `7.974` (`2.56`) | `643` vs `259` (`p = 2.16e-38`) | `+14.1` / `+9.0` / `+15.3` pp |
| **B1 (`ent100_300m`) vs B0 (`ent100_200m`)** | **-1.80 pp** | `[-3.63, +0.07]` pp | `-1.100` (`2.73`) | `384` vs `438` (`p = 0.0645`) | `-2.8` / `+1.9` / `-4.5` pp |
| **B1 (`ent100_300m`) vs `jm_silu_200m`** | **+2.17 pp** | `[+0.03, +4.30]` pp | `0.414` (`2.06`) | `503` vs `438` (`p = 0.0369`) | `-7.6` / `+7.7` / `+6.4` pp |
| **B1 (`ent100_300m`) vs `v3_noao200m`** | **+11.00 pp** | `[+8.83, +13.13]` pp | `12.730` (`3.93`) | `619` vs `289` (`p = 2.38e-28`) | `+11.3` / `+10.9` / `+10.8` pp |

Boss pass rate by ante on V3_DEV (pooled across 3 copies):

| Arm | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (win) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `v3_noao200m` (200M `tanh`) | .973 | .955 | .942 | .903 | .797 | .644 | .449 | .271 |
| `jm_silu_100m` (100M) | .977 | .957 | .942 | .911 | .817 | .690 | .515 | .317 |
| `jm_silu_200m` (200M, `ent=200M`) | .985 | .965 | .953 | .920 | .835 | .709 | .553 | .359 |
| `jm_silu_200m` `s1` only (active) | .983 | .965 | .957 | .927 | .849 | .748 | .631 | .463 |
| **B0 `jm_silu_200m_ent100`** | **.981** | **.963** | **.950** | **.920** | **.846** | **.743** | **.592** | **.399** |
| **B1 `jm_silu_300m_ent100`** | .976 | .957 | .941 | .914 | .842 | .733 | .572 | .381 |

## What worked and what did not: the entropy-schedule tradeoff

### What worked: early move starvation is gone

In `jm_silu_200m`, stretching `ent_coef` from `0.03` to `0.005` over 200M left `s2` and `s3` starved at `0.02` moves per game.
Setting `--ent-schedule-steps 100000000` fixed that mechanism on **6 out of 6 seeds**:
- All three Batch 0 copies activated moves between 30M and 50M steps and stayed clean to 200M (`substep_share` 0.098 to 0.128, 5 total cap hits in 3,000 games, `75.1%` best joker order).
- In Batch 1, `s2` activated at 30M, `s3` at 40M, and `s1` activated right after `ent_coef` hit `0.005` at 100M (moving from `0.00` moves/g at 100M to `8.71` moves/g at 200M and `6.98` moves/g at 300M).
- Seed-to-seed variance dropped sharply: copy SD fell from `8.98 pp` in `jm_silu_200m` to `2.60 pp` in Batch 0 and `1.13 pp` in Batch 1.

### What did not work: premature entropy collapse capped the ceiling and hurt 300M

Comparing the training logs of `jm_silu_200m` `s1` (`46.3%`, `ent_schedule = 200M`) against Batch 0 (`39.9%`) and Batch 1 (`38.1%`) isolates why 300M failed to beat 200M and why no `ent100` copy reached `46%`:

| Step | `jm_silu_200m` `s1` (`ent=200M`, 46.3%) | Batch 0 mean (`ent=100M`, 39.9%) | Batch 1 mean (`ent=100M`, 38.1%) |
| --- | --- | --- | --- |
| 50M | `ent -1.565` / `kl 0.0154` / `lr 2.35e-4` | `ent -1.341` / `kl 0.0159` / `lr 2.35e-4` | `ent -1.247` / `kl 0.0191` / `lr 2.57e-4` |
| 100M | `ent -1.095` / `kl 0.0153` / `lr 1.68e-4` | `ent -0.351` / `kl 0.0198` / `lr 1.68e-4` | `ent -0.368` / `kl 0.0253` / `lr 2.12e-4` |
| 150M | `ent -0.776` / `kl 0.0106` / `lr 1.00e-4` | `ent -0.170` / `kl 0.0136` / `lr 1.00e-4` | `ent -0.169` / `kl 0.0264` / `lr 1.67e-4` |
| 200M | `ent -0.474` / `kl 0.0036` / `lr 3.33e-5` | `ent -0.140` / `kl 0.0036` / `lr 3.34e-5` | `ent -0.134` / `kl 0.0212` / `lr 1.22e-4` |
| 250M | - | - | `ent -0.113` / `kl 0.0127` / `lr 7.68e-5` |
| 300M | - | - | `ent -0.099` / `kl 0.0047` / `lr 3.23e-5` |

Two coupled effects show up directly in the numbers:
1. **Entropy fell 3x to 4.5x lower after 100M.** On `jm_silu_200m` `s1`, `ent_coef` kept decaying gently through 200M, holding policy entropy at `1.10` (100M), `0.78` (150M), and `0.47` (200M). On every `ent100` copy, flooring `ent_coef` at `0.005` by 100M drove entropy down to `0.35` (100M), `0.17` (150M), `0.13` (200M), and `0.10` (300M).
2. **In Batch 1, high LR met a frozen policy.** Between 100M and 200M, Batch 1 still had `lr` at `1.22e-4` to `2.12e-4` while entropy was already `0.13` to `0.17`. `approx_kl` jumped to `0.021` to `0.030` (nearly double Batch 0 and `jm_silu_200m` `s1`), causing policy churn instead of discovery. At 200M, Batch 1 scored only `32.70%` (7.20 pp behind Batch 0 at 200M) and only recovered to `38.10%` as LR cooled from 200M to 300M.
3. **The Balatro macro difference is visible in V3_DEV mechanics.** Every `ent100` copy beat `jm_silu_200m` `s1` on joker ordering (`75.1%` and `74.8%` on best order vs `72.0%`, and `31.7` to `37.7` order-lost blinds per 1,000 games vs `48`), yet lost to `s1` by `4.8` to `7.6 pp` because `ent100` locked into a skip-heavy, low-pack shop strategy:
   - `SkipBlind`: `5.69/g` (Batch 0) and `5.92/g` (Batch 1), rising with training (`4.92 -> 5.57 -> 5.68 -> 5.92` in Batch 1), compared with `4.83/g` on `jm_silu_200m` `s1`.
   - `OpenBooster`: `6.06/g` (Batch 0) and `5.50/g` (Batch 1), falling with training (`7.10 -> 6.97 -> 6.06` in Batch 0), compared with `7.81/g` on `s1` (`5.75` Celestial packs vs `3.57` to `4.12`).
   - `RedeemVoucher`: `0.71` to `0.72/g` on `ent100` vs `1.00/g` on `s1`.
   - `BuyAndUse`: `4.10` to `4.12/g` (mostly single shop Planets) vs `3.31/g` on `s1`.

## System and runtime notes

- Batch 0 trained in 133 minutes (`~25.4k` real steps/s per copy, `~76.2k` combined, `~83k` raw env steps/s), max RSS `908 MB`, disk `17.4 GB`.
- Batch 1 trained in 211 minutes (`~23.8k` real steps/s per copy, `~71.5k` combined, `~79k` raw env steps/s), max RSS `967 MB`, Batch 1 disk `25.5 GB`, total job folder `44 GB`.
- Thermal status recorded zero warnings throughout.
- `balatro.v3jmsiluent100.chain` unloaded cleanly and archived to `jobs/v3_jm_silu_ent100/balatro.v3jmsiluent100.chain.plist.unloaded`; zero processes remain.

## Next-step proposals (pending owner decision)

The single scalar `ent_coef` is doing two jobs that pull in opposite directions: keeping `ent_coef` high early (`0.03`) starves `MoveJoker` through `H_eff = (1 - p_M) * H_real`, while dropping `ent_coef` too low (`0.005`) at 100M collapses macro shop exploration. Two clean, zero-script, zero-reward-term experiments directly test the fix:

1. **Option A (Recommended): Higher entropy floor + softer start (`ent_coef 0.020 -> 0.012` over 200M, or `0.025 -> 0.012` over 200M).** Lowering the early peak (`0.03 -> 0.020`) reduces the early `H_eff` penalty on `MoveJoker` so all 3 seeds still wake up, while raising `--ent-final` from `0.005` to `0.012` keeps late-run policy entropy around `0.45` to `0.75` (matching `jm_silu_200m` `s1`) so the agent keeps discovering packs, vouchers, and fewer blind skips through 200M and 300M.
2. **Option B: Two-phase warm-start from `jm_silu_100m` (already unlocked 3/3) into a 200M run with `ent_coef 0.015 -> 0.008` and fresh LR decay `2e-4 -> 2e-5`.** Bypasses early move starvation entirely and spends all 200M steps with active joker moves and healthy macro entropy.
