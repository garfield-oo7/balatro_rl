# Readout: Sharpened Option A (`v3_jm_silu_ent_floor`, `ent_coef 0.020 -> 0.005` over 200M)

*Revised after independent raw-data pre-build reviews by GPT-6.3-Astra (`notes/decisions/advisor/v3_jm_silu_ent_floor_prebuild_astra.md`) and Claude Opus 5.6 (`notes/decisions/advisor/v3_jm_silu_ent_floor_prebuild_opus.md`).*

Pre-registration: `prereg.md` (sha256 `b1b2a76f72bcbff644f288527b6e10ea98704b8954ca9b9b01d1b86382000e46`).
Launch, power, gate, and milestone log: `launch_log.tsv`.
Gate verdict: `gate_200m.json`.
Machine-readable tables, paired statistics, and trajectories: `readout.json`.
Code head: `0b729c22` on `origin/main` (`_native.abi3.so` sha256 `8226a973`, wheel `7feed160`, jackdaw `8eb474ef`).
Machine: MacBook M5 Pro (`Mac17,9`), 22–23 Dec 2026, 22:44 SGT to 01:04 SGT (AC power verified at every recorded check; exact SiLU with `BALATRO_METAL_FAST_SILU=0` and `BALATRO_AMX_FAST_SILU=0`).

## Result in one paragraph

**Two copies nearly stopped selling jokers early. One recovered and climbed to 33.0%. The other kept its early board into Ante 8, finished at 12.8%, and later spent dozens of moves per losing blind stalling before defeat.**
Batch 0 (`jm_silu_200m_ent020_005`, 3 copies trained to 200M real steps — final checkpoints at `200,004,394` / `200,007,000` / `200,005,243` steps — with `--ent-coef 0.020 --ent-final 0.005 --schedule-steps 200M --ent-schedule-steps 200M`) finished cleanly in 134 min 41 s with zero crashes, zero guard stops, and a `.VALID` exact-FP32 V3_DEV panel (zero forced exits, truncations, dead ends, masked actions, AO1 firings, or joker-order self-check mismatches across all 3,000 final evaluation games and 6,000 milestone games; `s3` logged 2 training `pack_opening` dead ends at 77.95M and 184.42M steps, ~1.1 per million episodes, preserved for simulator inspection).
Pooled V3_DEV win rate was **28.43%** (853 of 3,000 games, copy sd **13.92 pp**, range **26.7 pp**, Wilson 95% CI `[26.85%, 30.07%]`): **-11.47 pp** below the `ent100_200m` record (39.90%; deal-clustered 95% CI `[-13.40, -9.53]` pp; paired copy-vs-copy sign test `p = 1.91e-29`; **recipe-level Welch `t = -1.402`, `df = 2.14`, `p = 0.29`**, not statistically separated at N=3 training seeds because of the spread across `s1` 39.5% / `s2` 33.0% / `s3` 12.8%).
`gate_200m.py` returned **`STOP`** (exit `1`), cleanly halting the chain before Batch 1 (300M) or Batch 2 (`0.010` fallback) and saving ~3.5 hours of compute: it failed `G1_no_fidget` (`s3`: `1.249` cap hits/game, `last5 substep_share = 0.2624`) and `G3` (pooled `28.43% < 42.0%`, `s3` `12.8% < 30.0%`), while `G4` (the `0.010` fallback routing rule) did not fire because both the win-rate window (`38–42%`) and mean 145–155M entropy (`0.539 >= 0.40`) fell outside it. Note a gate defect to tighten next time: `G2` (`moves/g >= 1.0`) passed on `s3` (`20.2` moves/g, of which up to ~14.1 came in lost blinds and at least ~6.1 remained outside them), so a **required losing-blind extra-step ceiling** is needed alongside `G1`/`G2` (caught here by `G1`).

## V3_DEV learning curves across baselines

Every milestone was scored on exact-FP32 `--fast-amx` (1,000 V3_DEV deals per copy = 3,000 games per milestone, `ao_check.py` PASS, finalized `.gz`; final 200M panel passed `panel_valid.py` `.VALID`).

| Recipe (`ent_coef` schedule / `ent_steps`) | 100M | 150M | 200M | 300M | Copy SD at final |
| --- | ---: | ---: | ---: | ---: | ---: |
| `v3_noao200m` (`tanh`, no moves, `0.030 -> 0.005` / 200M) | 16.30% | 23.43% | 27.10% | - | 0.98 pp |
| `jm_silu_100m` (`0.030 -> 0.005` / 100M, 100M horizon) | 31.67% | - | - | - | 2.20 pp |
| `jm_silu_200m` (`0.030 -> 0.005` / 200M; `s1` active, `s2`/`s3` starved) | 20.73% | 27.87% | 35.93% (`s1` 46.3%) | - | 8.98 pp |
| `ent100_200m` (`0.030 -> 0.005` / 100M; record) | 25.43% | 33.87% | **39.90%** | - | 2.60 pp |
| `ent100_300m` (`0.030 -> 0.005` / 100M) | 24.50% | - | 32.70% | 38.10% | 1.13 pp |
| **Batch 0: `jm_silu_200m_ent020_005` (`0.020 -> 0.005` / 200M)** | **16.93%** | **23.53%** | **28.43%** | *(STOP)* | **13.92 pp** |

Per-copy milestone progression for Batch 0 (`jm_silu_200m_ent020_005`, V3_DEV, 1,000 deals per copy):

- `100M`: `s1` **27.8%** (`5.00` mv/g), `s2` **17.7%** (`4.84` mv/g), `s3` **5.3%** (`0.25` mv/g) — pooled **16.93%** (sd 11.27 pp, mean blinds 13.12).
- `150M`: `s1` **36.3%** (`4.19` mv/g; trailing `ent100` `s3`'s 36.8%), `s2` **25.1%** (`4.83` mv/g), `s3` **9.2%** (`0.30` mv/g) — pooled **23.53%** (sd 13.62 pp, mean blinds 14.35).
- `200M`: `s1` **39.5%** (`5.44` mv/g), `s2` **33.0%** (`6.55` mv/g), `s3` **12.8%** (`20.20` mv/g, `1,249` cap hits) — pooled **28.43%** (sd 13.92 pp, mean blinds 14.52).

## Final per-copy V3_DEV breakdown (200M)

| Copy / Ref | Wins / 1,000 | Win rate (Wilson 95% CI) | Mean blinds | Shop joker sales / 1k | Rerolls / g | Joker buys / g | Packs / g (Cel / Buf) | Skips / g | Moves / g (cap hits) | Best joker order | Dagger kills |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `s1` | 395 | 39.50% `[36.52, 42.56]` | 15.33 | 4,240 | 12.08 | 7.50 | 6.38 (4.54 / 1.81) | 4.90 | 5.44 (6) | 74.1% | 0 |
| `s2` | 330 | 33.00% `[30.16, 35.97]` | 14.56 | 3,695 | 10.39 | 7.25 | 7.95 (5.92 / 1.94) | 5.21 | 6.55 (40) | 73.9% | 18 |
| `s3` | 128 | 12.80% `[10.87, 15.01]` | 13.66 | **1** | 5.85 | 4.37 | 8.28 (5.77 / 1.75) | 4.08 | 20.20 (1,249) | 75.6% | 34 |
| **Pooled** | **853 / 3,000** | **28.43%** `[26.85, 30.07]` | **14.52** | **2,645/1k** | **9.44** | **6.37** | **7.54** (5.41 / 1.83) | **4.73** | **10.73** (1,295) | **74.5%** | **52** |
| *Ref: `ent100_200m` pooled* | *1,197 / 3,000* | *39.90%* `[38.16, 41.66]` | *14.57* | *4,112/1k (`s3` 4,292)* | *11.13* | *7.51* | *6.06 (4.12 / 1.79)* | *5.69* | *5.38 (5)* | *75.1%* | *39* |
| *Ref: `jm_silu_200m` `s1`* | *463 / 1,000* | *46.30%* `[43.23, 49.40]` | *15.72* | *4,390* | *10.22* | *7.30* | *7.81 (5.75 / 2.03)* | *4.83* | *4.20 (0)* | *72.0%* | *2* |

## Head-to-head paired comparisons on V3_DEV (1,000 shared deals)

*Important statistical distinction:* Deal-clustered CIs and discordant sign tests measure whether **these 3 trained copies** beat **those 3 trained copies** on the 1,000 shared deals. Copy-level Welch `t` and `p` measure uncertainty across **future training seeds** (`N = 3` per arm): because `ent_floor` had a 13.92 pp spread across seeds (`39.5% / 33.0% / 12.8%`), none of the recipe-level Welch tests reaches `p < 0.05`.

| Comparison | Pooled diff | Deal-clustered 95% CI | Copy-level Welch `t` (`df`, `p`) | Discordant sign test (`A` vs `B`) | Matched seeds (`s1` / `s2` / `s3`) |
| --- | ---: | --- | --- | --- | --- |
| **Batch 0 vs `ent100_200m` (39.90%)** | **-11.47 pp** | `[-13.40, -9.53]` pp | `-1.402` (`2.14`, `p = 0.29`) | `302` vs `646` (`p = 1.91e-29`) | `-2.0` / `-3.9` / `-28.5` pp |
| **Batch 0 vs `ent100_300m` (38.10%)** | **-9.67 pp** | `[-11.60, -7.77]` pp | `-1.199` (`2.03`, `p = 0.35`) | `292` vs `582` (`p = 5.77e-23`) | `+0.8` / `-5.8` / `-24.0` pp |
| **Batch 0 vs `jm_silu_200m` (35.93%)** | **-7.50 pp** | `[-9.47, -5.50]` pp | `-0.784` (`3.42`, `p = 0.48`) | `344` vs `569` (`p = 9.29e-14`) | `-6.8` / `+1.9` / `-17.6` pp |
| **Batch 0 vs `v3_noao200m` (27.10%)** | **+1.33 pp** | `[-0.63, +3.37]` pp | `0.165` (`2.02`, `p = 0.88`) | `444` vs `404` (`p = 0.181`) | `+12.1` / `+5.1` / `-13.2` pp |

Boss pass rate by ante on V3_DEV:

| Arm / Copy | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (win) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ent_floor` `s1` | .979 | .966 | .956 | .920 | .835 | .734 | .596 | .395 |
| `ent_floor` `s2` | .979 | .956 | .942 | .909 | .816 | .702 | .548 | .330 |
| `ent_floor` `s3` | .979 | .950 | .933 | .879 | .726 | .519 | .294 | .128 |
| **Batch 0 pooled** | .979 | .957 | .944 | .903 | .792 | .652 | .479 | .284 |
| *Ref: `ent100_200m` pooled* | *.978* | *.959* | *.950* | *.921* | *.842* | *.741* | *.600* | *.399* |
| *Ref: `jm_silu_200m` `s1`* | *.983* | *.965* | *.957* | *.927* | *.849* | *.748* | *.631* | *.463* |

## Plain-language diagnosis: what actually went wrong

Independent raw-log and per-game audits by GPT-6.3-Astra and Claude Opus 5.6 converged on a much sharper story than aggregate entropy alone:

1. **Primary early failure: `s2` and `s3` stopped selling jokers in the shop ("the frozen board").**
   - In the first `0–20M` steps, `SellJoker` averaged `2.071%` of logged actions across all 9 historical `0.030` copies (`jm_silu_100m`, `jm_silu_200m`, `ent100_200m`). On `ent_floor`, `s2` (`0.123%`) and `s3` (`0.126%`) collapsed to roughly **1/16th** that rate (`0.05–0.08` sells/game across `7–50M` vs `2.46–3.23` on all 12 SiLU `0.030` copies).
   - **`s2` is the strongest evidence that selling caused the stall:** its selling recovered FIRST around `55–65M` (`0.08 -> 0.57 -> 1.34 -> 2.10` sells/game; share `0.160% -> 0.611% -> 1.506%`), and ONLY THEN did its training win rate take off (`1.66% -> 4.40% -> 10.9%` by 71M), climbing to `33.0%` at 200M (still rising `+7.9 pp` from 150M→200M).
   - **`s3` never recovered:** across 1,000 final V3_DEV games, it made **exactly 1 shop-phase joker sale** (deal `1100814`, Ante 6, selling Bootstraps with $5) versus **4,292** across 955 games for `ent100 s3`. On 404 matched deals where both `s3` copies entered Ante 4 boss with `>= 5` jokers and reached Ante 6 boss, `ent_floor s3` kept the exact same 5-joker board **55.7%** of the time (`225/404`) vs **10.1%** (`41/404`) for `ent100 s3`. In games reaching Ante 6+, `66%` of `s3`'s final jokers were bought by Ante 3 (vs `39–41%` on healthy copies). Unable to upgrade its board, it collapsed from Ante 5 onward (only 128 of 294 games beating Ante 7 won Ante 8).
   - **Why aggregate entropy hid it:** `s3` actually had the *highest* `0–20M` average entropy of the three copies (`1.60` vs `1.51` on `s1` and `1.47` on `s2`). An agent can look curious on average while one critical action (`SellJoker`) has nearly vanished and generates zero experience to learn from. Starting at `0.030` appears safer (`0/12` SiLU JM copies stuck vs `2/3` at `0.020`, one-sided `p = 0.029`), though not immune (`v3_noao_s1` stopped selling from `0.030`, and 3 other `0.030` copies dipped and recovered).
2. **Separate late failure on `s3`: losing-blind stalling (a symptom, not the cause of 12.8%).**
   - `s3` was already at `5.3%` (100M) and `9.2%` (150M) while averaging `0.25–0.30` moves/game. Its late move explosion (`140–200M`, reaching `20,204` greedy eval moves, `4,227` undos, `1,249` cap hits across 545 games) happened **after** the low win rate was established.
   - `74%` of `s3`'s extra non-play, non-discard steps occurred inside blinds it was about to lose (`48.5` extra steps per lost blind, max `299`, vs `1.06` per beaten blind; `505/872` lost blinds had `>= 30` extra env steps vs `201/13,664` beaten blinds). Note that `hand_decisions = 68.44` counted top-level `MoveJoker` actions during hand selection (`v3_play.py:220`); actual plays + discards were `49.36` vs `45.53` on `s1`.
   - **Why the training setup permits late stalling:** A loss pays `-1` and steps cost `0` (`obscompat.rs:91`). Each 3-substep joker move discounts the coming `-1` loss by `0.997^3 ≈ 0.9%` (`v3_buffer.py:393`), and the move cap resets after every real action (`joker_moves.rs:118`). The `H_eff = (1 - p_M) * H_real` entropy tax is the counterweight, and it weakens as `ent_coef` and `H_real` fall late in training.
   - **Worked example — Deal `1100768`:** Both `s3` copies held the exact same 5 jokers (`Onyx Agate, Crafty, Runner, Constellation, Bootstraps`) through Ante 5. `ent100 s3` replaced 3 of them (`Ice Cream, Blue Joker, Banner`) and beat Crimson Heart `109,531 / 100,000` in steps `148–151`. `ent_floor s3` kept all 5 into Crimson Heart with `$162`, played 3 hands at steps `164–166`, then spent **55 three-step joker moves** before playing its final losing hand at step `337` (`81,424 / 100,000`).
3. **Why `s1` (39.5%) slowed from 150M to 200M — and what we still do not know about late entropy.**
   - `s1` reached `36.3%` at 150M (just behind `ent100 s3`'s `36.8%`) and gained `+3.2 pp` to `39.5%` (still level with `ent100 s1`'s `41.5%`, diff `-2.0 ± 3.4 pp`), with `0` Ceremonial Dagger accidents. Its median Ante 5+ Pair score stayed flat (`13,904 -> 13,990`; `48.1%` Pair share, `2,008` Mercury picks, `0` Telescope) whereas `jm_silu_200m s1` (46.3%, best single copy) scaled Pair scoring (`14,057 -> 15,216`; `69.4%` Pair share, `3,189` Mercury picks, `300` Telescope — illustrated by **Deal `1100451`**, `99,258` vs `141,594` on Amber Acorn).
   - **Late entropy is NOT yet proven as the ceiling lever:** Across all nine 200M copies, `H@150M` correlates `-0.40` with final win rate; `ent100 s1` gained `+9.1 ± 3.2 pp` from 150M→200M at `H@150M = 0.16`! Also, pooled `OpenBooster = 7.54/g` on `ent_floor` was pulled up by `s2` (`7.95`) and `s3` (`8.28`), while `s1` (`6.38`) sat slightly below `ent100 s1` (`6.42`) and `s3` (`6.55`). And the `0.0238` move wake-up threshold fails across the broader dataset (sustained moves began from `ent_coef = 0.025` down to `0.005`).

## System and runtime notes

- Training completed in 134 min 41 s (`24.8k–26.2k` real steps/s per copy, `~75.9k` combined), max RSS `1,050 MB`, max job disk `16.3 GB` (`17 GB` with evals, `152 GiB` free on SSD), swap flat (`1,546–1,562 MB`), AC power confirmed at every logged check (`71% -> 84%`).
- `s3` logged 2 training `pack_opening` dead ends (`77,950,012` at Ante 7 `$86`, `184,421,641` at Ante 6 `$77`; ~1.1 per million episodes), preserved in `dead_ends.jsonl` for simulator review; 0 eval dead ends across 9,000 games.
- `balatro.v3jmsiluentfloor.chain` unloaded and archived to `jobs/v3_jm_silu_ent_floor/balatro.v3jmsiluentfloor.chain.plist.unloaded`; zero processes remain.

## Next-step recommendations (synthesized from Astra & Opus 5.6 reviews, pending owner decision)

**Monitoring / gate hygiene for every future run (zero scripts, zero reward terms):**
- Add a **`SellJoker` early-warning alarm** (flag copies below `1.0` sells/game or `< 1.0%` `SellJoker` share at `20–25M`; if restarted, report restarts as part of the recipe).
- Add a **required losing-blind extra-step ceiling** alongside `G1`/`G2` in `gate_200m.py` (dropping lost-blind moves from `G2` alone would still leave `>= 6.1` moves/g on `s3`, so the ceiling is what actually catches late stalling).
- Log per-phase committing-action entropy (shop / hand / blind) separately from zero-entropy move sub-steps.

**Candidate next experiments (zero scripts, zero strategy reward terms):**
1. **Option A (Astra #1 — Zero code changes, cleanest late-floor test): `--ent-coef 0.030 --ent-final 0.010 --ent-schedule-steps 80000000 --schedule-steps 200000000`.** Matches the `39.90%` `ent100` record's exact `-0.00025/M` decay slope through `0–80M` (where all 3 `ent100` copies had `2.68–2.86%` selling and `3.22–5.54` moves/g), then holds `0.010` from `80M–200M` to cleanly test whether a higher late entropy floor helps or hurts. Zero trainer/Rust changes; ~2.25 h training.
2. **Option B (Opus #1 — Paired fork from `ent100`'s saved 50M checkpoints with final cooldown):** Resume the 3 already-healthy `ent100` 200M 50M checkpoints (`ent_coef = 0.0175`, all 3 selling normally) and decay gently `0.0175 -> 0.005` over `50M–200M` (150M steps/copy, paired copy-for-copy against finished `ent100`, keeps a final `0.005` cooldown). Requires a small piecewise schedule + narrow resume override + Astra review.
3. **Option C (Structural follow-up pass):** Decouple the `MoveJoker` anti-stalling counterweight from macro `ent_coef` (touching CPU + Metal loss code), and decide whether to address the `-1` loss / `0.997` substep discount stalling incentive.
4. **Avoid:** Another `0.020` start, the originally proposed `0.030 -> 0.014 @ 50M -> 0.005` piecewise knot (drops too fast by 20M and sits below `ent_floor` at 150M), and any scripted rule or reward bonus for selling.
