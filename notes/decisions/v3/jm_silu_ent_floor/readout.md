# Readout: Sharpened Option A (`v3_jm_silu_ent_floor`, `ent_coef 0.020 -> 0.005` over 200M)

Pre-registration: `prereg.md` (sha256 `b1b2a76f72bcbff644f288527b6e10ea98704b8954ca9b9b01d1b86382000e46`).
Launch, power, gate, and milestone log: `launch_log.tsv`.
Gate verdict: `gate_200m.json`.
Machine-readable tables, paired statistics, and trajectories: `readout.json`.
Code head: `0b729c22` on `origin/main` (`_native.abi3.so` sha256 `8226a973`, wheel `7feed160`, jackdaw `8eb474ef`).
Machine: MacBook M5 Pro (`Mac17,9`), 22–23 Dec 2026, 22:44 SGT to 01:04 SGT on AC power (exact SiLU with `BALATRO_METAL_FAST_SILU=0` and `BALATRO_AMX_FAST_SILU=0`).

## Result in one paragraph

Batch 0 (`jm_silu_200m_ent020_005`, 3 copies trained for 200M real steps with `--ent-coef 0.020 --ent-final 0.005 --schedule-steps 200M --ent-schedule-steps 200M`) finished cleanly in 134 minutes with zero crashes, zero guard stops, and a `.VALID` exact-FP32 V3_DEV panel (zero forced exits, truncations, dead ends, masked actions, AO1 firings, or joker-order self-check mismatches across all 3,000 final evaluation games and 6,000 milestone games).
Pooled V3_DEV win rate was **28.43%** (853 of 3,000 games, copy sd **13.92 pp**, Wilson 95% CI `[26.85%, 30.07%]`): **-11.47 pp below** the `ent100_200m` record (39.90%, deal-clustered 95% CI `[-13.40, -9.53]` pp, paired sign test `p = 1.92e-29`), **-9.67 pp below** `ent100_300m` (38.10%, `p = 5.77e-23`), **-7.50 pp below** `jm_silu_200m` (35.93%, `p = 9.29e-14`), and **+1.33 pp** above `v3_noao200m` (27.10%, `p = 0.181`).
`gate_200m.py` returned **`STOP`** (exit `1`), cleanly halting the chain before Batch 1 (300M) or Batch 2 (`0.010` fallback) and saving ~3.5 hours of compute: it failed both `G3` (pooled `28.43% < 42.0%`, `s3` `12.8% < 30.0%`) and `G1` (`s3` developed late-run joker-move fidgeting: `1.249` cap hits/game, `last5 substep_share = 0.2624`), while mean entropy at 150M was `0.539` (right inside the preregistered target window, ruling out the low-entropy fallback `G4`).
Even on the two healthy copies, `s1` (**39.5%**) and `s2` (**33.0%**) averaged **36.25%**, trailing `ent100_200m` (39.90%) and `jm_silu_200m` `s1` (46.3%).
The failure isolates a clear, actionable lesson: **lowering the starting entropy weight (`ent_coef`) from `0.030` to `0.020` starved early macro exploration in the first 20M steps**, cutting initial policy entropy from `~2.0` down to `1.46–1.60` and trapping `s3` (and delaying `s2` by ~40M steps) in a passive, low-reroll, low-joker-turnover local optimum.

## V3_DEV learning curves across baselines

Every milestone was scored on exact-FP32 `--fast-amx` (1,000 V3_DEV deals per copy = 3,000 games per milestone, `ao_check.py` PASS, finalized `.gz`; final 200M panel passed `panel_valid.py` `.VALID`).

| Recipe (`ent_coef` schedule / `ent_steps`) | 100M | 150M | 200M | 300M | Copy SD at final |
| --- | ---: | ---: | ---: | ---: | ---: |
| `v3_noao200m` (`tanh`, no moves, `0.030 -> 0.005` / 200M) | 16.30% | 23.43% | 27.10% | - | 0.98 pp |
| `jm_silu_200m` (`0.030 -> 0.005` / 200M; `s1` active, `s2`/`s3` starved) | 20.73% | 27.87% | 35.93% (`s1` 46.3%) | - | 8.98 pp |
| `ent100_200m` (`0.030 -> 0.005` / 100M; record) | 25.43% | 33.87% | **39.90%** | - | 2.60 pp |
| `ent100_300m` (`0.030 -> 0.005` / 100M) | 24.50% | - | 32.70% | 38.10% | 1.13 pp |
| **Batch 0: `jm_silu_200m_ent020_005` (`0.020 -> 0.005` / 200M)** | **16.93%** | **23.53%** | **28.43%** | *(STOP)* | **13.92 pp** |

Per-copy milestone progression for Batch 0 (`jm_silu_200m_ent020_005`, V3_DEV, 1,000 deals per copy):

- `100M`: `s1` **27.8%** (`5.00` mv/g), `s2` **17.7%** (`4.84` mv/g), `s3` **5.3%** (`0.25` mv/g) — pooled **16.93%** (sd 11.27 pp, mean blinds 13.12).
- `150M`: `s1` **36.3%** (`4.19` mv/g), `s2` **25.1%** (`4.83` mv/g), `s3` **9.2%** (`0.30` mv/g) — pooled **23.53%** (sd 13.62 pp, mean blinds 14.35).
- `200M`: `s1` **39.5%** (`5.44` mv/g), `s2` **33.0%** (`6.55` mv/g), `s3` **12.8%** (`20.20` mv/g, `1,249` cap hits) — pooled **28.43%** (sd 13.92 pp, mean blinds 14.52).

## Final per-copy V3_DEV breakdown (200M)

| Copy / Ref | Wins / 1,000 | Win rate (Wilson 95% CI) | Mean blinds | Skips / g | Packs / g (Cel / Buf) | Vouchers / g | Rerolls / g | Joker buys / g | Moves / g (cap hits) | Best joker order | Dagger kills |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `s1` | 395 | 39.50% `[36.52, 42.56]` | 15.33 | 4.90 | 6.38 (4.54 / 1.81) | 0.73 | 12.08 | 7.50 | 5.44 (6) | 74.1% | 0 |
| `s2` | 330 | 33.00% `[30.16, 35.97]` | 14.56 | 5.21 | 7.95 (5.92 / 1.94) | 0.44 | 10.39 | 7.25 | 6.55 (40) | 73.9% | 18 |
| `s3` | 128 | 12.80% `[10.87, 15.01]` | 13.66 | 4.08 | 8.28 (5.77 / 1.75) | 0.62 | 5.85 | 4.37 | 20.20 (1,249) | 75.6% | 34 |
| **Pooled** | **853 / 3,000** | **28.43%** `[26.85, 30.07]` | **14.52** | **4.73** | **7.54** (5.41 / 1.83) | **0.60** | **9.44** | **6.37** | **10.73** (1,295) | **74.5%** | **52** |
| *Ref: `ent100_200m` pooled* | *1,197 / 3,000* | *39.90%* `[38.16, 41.66]` | *14.57* | *5.69* | *6.06 (4.12 / 1.79)* | *0.72* | *11.13* | *7.51* | *5.38 (5)* | *75.1%* | *39* |
| *Ref: `jm_silu_200m` `s1`* | *463 / 1,000* | *46.30%* `[43.23, 49.40]` | *15.72* | *4.83* | *7.81 (5.75 / 2.03)* | *1.00* | *10.22* | *7.30* | *4.20 (0)* | *72.0%* | *2* |

## Head-to-head paired comparisons on V3_DEV (1,000 shared deals)

| Comparison | Pooled diff | Deal-clustered 95% CI | Copy-level Welch `t` (`df`) | Discordant sign test (`A` vs `B`) | Matched seeds (`s1` / `s2` / `s3`) |
| --- | ---: | --- | --- | --- | --- |
| **Batch 0 vs `ent100_200m` (39.90%)** | **-11.47 pp** | `[-13.40, -9.53]` pp | `-1.402` (`2.14`) | `302` vs `646` (`p = 1.92e-29`) | `-2.0` / `-3.9` / `-28.5` pp |
| **Batch 0 vs `ent100_300m` (38.10%)** | **-9.67 pp** | `[-11.60, -7.77]` pp | `-1.199` (`2.03`) | `292` vs `582` (`p = 5.77e-23`) | `+0.8` / `-5.8` / `-24.0` pp |
| **Batch 0 vs `jm_silu_200m` (35.93%)** | **-7.50 pp** | `[-9.47, -5.50]` pp | `-0.784` (`3.42`) | `344` vs `569` (`p = 9.29e-14`) | `-6.8` / `+1.9` / `-17.6` pp |
| **Batch 0 vs `v3_noao200m` (27.10%)** | **+1.33 pp** | `[-0.63, +3.37]` pp | `0.165` (`2.02`) | `444` vs `404` (`p = 0.181`) | `+12.1` / `+5.1` / `-13.2` pp |

Boss pass rate by ante on V3_DEV:

| Arm / Copy | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (win) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ent_floor` `s1` | .979 | .966 | .956 | .920 | .835 | .734 | .596 | .395 |
| `ent_floor` `s2` | .979 | .956 | .942 | .909 | .816 | .702 | .548 | .330 |
| `ent_floor` `s3` | .979 | .950 | .933 | .879 | .726 | .519 | .294 | .128 |
| **Batch 0 pooled** | .979 | .957 | .944 | .903 | .792 | .652 | .479 | .284 |
| *Ref: `ent100_200m` pooled* | *.978* | *.959* | *.950* | *.921* | *.842* | *.741* | *.600* | *.399* |
| *Ref: `jm_silu_200m` `s1`* | *.983* | *.965* | *.957* | *.927* | *.849* | *.748* | *.631* | *.463* |

## Plain-language diagnosis: what happened and what it proves

This experiment cleanly falsified our hypothesis that simply lowering starting `ent_coef` from `0.030` to `0.020` would combine `ent100`'s 3-of-3 move activation with `jm_silu_200m` `s1`'s 46.3% ceiling. Looking at the training logs and shop diagnostics reveals why:

1. **Lowering starting `ent_coef` from `0.030` to `0.020` starved early macro exploration (`0–20M` steps).**
   Policy entropy (`H`, how widely the agent tries different actions before settling on habits) averaged **`1.99–2.04`** during `0–20M` in every previous `0.030` run (`jm_silu_100m`, `jm_silu_200m`, `ent100`). Every single one of those **12 copies** escaped early traps and reached at least `29.5%` win rate (even the two starved copies in `jm_silu_200m` hit `30.4%` and `31.1%`).
   Starting at `0.020` dropped `0–20M` entropy down to **`1.46–1.60`**. With less early exploration:
   - **`s3` locked into a weak local optimum** (a comfortable but dead-end habit) right away: it beat Antes 1–3 normally (`.979 / .950 / .933`), then fell apart in Antes 5–8 (`.726 -> .519 -> .294 -> .128`). In the shop it rerolled half as often (`5.85/g` vs `10.7–12.1/g`), bought 40% fewer jokers (`4.37/g` vs `7.2–7.7/g`), hoarded cash (`$78` median at Ante 8), and ground through `68.4` hand decisions per game (vs `44–49` on healthy agents). Its critic's `explained_variance` sat unusually high (`0.83–0.86` vs `0.77`), confirming it was predicting its own repetitive, losing games accurately instead of exploring better lines.
   - **`s2` caught the same early trap from 20M to 60M** (`1.1%–1.6%` training win rate, `explained_variance = 0.855`), finally broke out around 60–80M, and finished ~40M steps behind `s1` (`33.0%`).
2. **Slow late decay DID restore healthier shop macro — showing the late-entropy hypothesis was half-right.**
   Compared with `ent100_200m` (`SkipBlind = 5.69/g`, `OpenBooster = 6.06/g`), keeping entropy higher past 100M (`H@150M = 0.45–0.68`, mean `0.539`) brought `SkipBlind` back down (`4.73/g`, with `s1` at `4.90/g`) and lifted `OpenBooster` back up (`7.54/g`, `5.41` Celestial packs/g) — matching `jm_silu_200m` `s1` (`4.83` skips, `7.81` packs). `s1` also beat every `ent100` copy in mean blinds (`15.33` vs `14.38–14.86`), led `ent100` and `jm_silu_200m` `s1` at both 100M (`27.8%`) and 150M (`36.3%`), and had **0** Ceremonial Dagger accidents. Yet `s1` gained only `+3.2 pp` from 150M to 200M (ending at `39.5%`, vs `+11.9 pp` on `jm_silu_200m` `s1`), because its `H@150M` (`0.448`) was still well below `jm_silu_200m` `s1`'s `0.756`.
3. **Why `s3` began fidgeting at 160M–200M.**
   `s3` stayed near-starved on joker moves through 150M (`0.30` moves/g), then woke up at 160M–200M while still stuck in its weak Ante 5–6 policy (`moves/g` jumped `0.30 -> 3.23 -> 8.25 -> 20.20`, `undos/g = 4.23`, `1,249` cap hits, `substep_share = 0.275`). When a policy cannot scale past Ante 6, the advantage of real moves is flat, so late low-entropy updates can turn `MoveJoker` into nervous shuffling. The guard did not trip (`substep_share` stayed below `0.50`), and `gate_200m.py` caught it cleanly via `G1_no_fidget`.

## Unified 4-experiment map of `ent_coef`

| Campaign | Start `ent_coef` | Decay horizon & floor | `0–20M` `H` | Early macro (`12/12`?) | Moves unlocked | `150M` `H` | Pooled 200M V3_DEV |
| --- | ---: | --- | ---: | --- | --- | ---: | ---: |
| `jm_silu_200m` | `0.030` | `200M -> 0.005` | `~2.04` | 3/3 healthy | 1/3 (`s2`/`s3` starved) | `0.76` (`s1`) | 35.93% (`s1` **46.3%**) |
| `ent100_200m` | `0.030` | `100M -> 0.005` | `~1.99` | 3/3 healthy | **3/3** (6/6 w/ 300M) | `0.17` (collapsed) | **39.90%** (record) |
| **`ent_floor` (tonight)** | **`0.020`** | **`200M -> 0.005`** | **`1.46–1.60`** | **1/3 clean (`s3` trapped, `s2` delayed)** | **2/3 clean (`s3` late fidget)** | **`0.54`** | **28.43%** (`s1` 39.5%) |

The pattern is now unmistakable:
- **Keep `ent_coef = 0.030` at step 0.** All 12 copies that started at `0.030` learned solid Balatro shop economy; starting at `0.020` broke 2 of 3 copies.
- **Keep late entropy near `0.50–0.75` through 150M**, then cool to `0.005` for the final polish (`jm_silu_200m` `s1`'s exact recipe for `+11.9 pp` from 150M to 200M).
- **Avoid holding `ent_coef > 0.024` past ~25M** so `H_eff = (1 - p_M) * H_real` never starves `MoveJoker`.

## System and runtime notes

- Training completed in 134 minutes (`24.8k–26.2k` real steps/s per copy, `~75.9k` combined), max RSS `1,050 MB`, max job disk `16.3 GB` (currently `17 GB` including evals, `152 GiB` free on SSD), swap flat (`1,546–1,562 MB`), AC Power throughout (`71% -> 84%`).
- `balatro.v3jmsiluentfloor.chain` unloaded cleanly and archived to `jobs/v3_jm_silu_ent_floor/balatro.v3jmsiluentfloor.chain.plist.unloaded`; zero processes remain.
- `jobs/v3_jm_silu_ent_floor` (`~17 GB`) and `v3-jm-silu-ent-floor-run` branch are held pending owner close-out / merge approval.

## Next-step proposals (pending owner decision)

Three clean, zero-script, zero-reward-term next steps follow directly from the 4-experiment map:

1. **Option 1 (Recommended — Two-stage / piecewise entropy schedule from `0.030`):** Keep `--ent-coef 0.030` at step 0, drop quickly from `0.030 -> 0.014` over `0–50M` (crossing `0.0238` by `~20M` to guarantee 3/3 move activation while keeping full `0.030` macro exploration at `0–20M`), then decay gently from `0.014 -> 0.005` over `50M–200M` (holding `ent_coef ≈ 0.008–0.011` at 150M like `jm_silu_200m` `s1`, followed by a crisp cooldown to `0.005` at 200M). Requires a small, clean piecewise schedule option in `train_ppo_baseline.py` + unit tests + GPT-6.3-Astra review.
2. **Option 2 (Zero code changes — High start + higher floor `0.030 -> 0.010` over `100M`):** Runs on current `main` with no code edits (`--ent-coef 0.030 --ent-final 0.010 --ent-schedule-steps 100000000 --schedule-steps 200000000`), preserving `0.030` early exploration and 100M move activation while doubling the late entropy floor (`0.010` vs `0.005`) to prevent `ent100`'s `H = 0.13–0.17` collapse. Trade-off: no final cooldown to `0.005` in the last 50M.
3. **Option 3 (Close-out + fresh GPT-6.3-Astra consultation first):** Close out `v3_jm_silu_ent_floor` (Entry 86, CSV export, results page rebuild, retention list for `jobs/v3_jm_silu_ent_floor`) and have GPT-6.3-Astra audit the full 4-experiment dataset (including whether separating `MoveJoker`'s `H_eff` weight from macro `ent_coef` is a deeper root-cause fix than shaping the schedule).
