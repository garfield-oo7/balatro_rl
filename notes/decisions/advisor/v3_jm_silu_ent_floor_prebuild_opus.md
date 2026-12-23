# Pre-build Review (Claude Opus 5.6): `v3_jm_silu_ent_floor`

Thread: [Opus 5.6 pre-build scientific & pedagogical review of v3_jm_silu_ent_...](t3-thread://v2/577113d0-e720-42ff-9257-38decc4b23bc/thread:delegated-task:command%3Amcp%3Afdf8120f-dc47-4a6e-8131-3ff803423b7f%3Adelegate-task%3A61ac81d7-eb26-423f-b75d-af9cd7daefd6)

## Verdict

- **The run is sound.** The headline results all reproduce, and the `STOP` was correct.
- **Do not build the page on the readout's diagnosis yet.** It misses the most concrete failure in the data: **`s2` and `s3` stopped selling jokers.** `s2` relearned it around 57M steps and its win rate then took off. `s3` never did.
- **`s3`'s late "fidgeting" is a second, separate problem.** Most of it is stalling inside blinds it is about to lose.
- **Two of the three "unmistakable" rules** (`readout.md:89-92`) are not supported by the raw logs.

## 1. Audit

- **Reproduces:** Final wins `395 / 330 / 128 = 853/3,000` (`28.43%`, sd `13.92 pp`, Wilson `[26.85, 30.07]`), milestones (`100M`: `27.8 / 17.7 / 5.3`; `150M`: `36.3 / 25.1 / 9.2`), boss pass rates, moves, cap hits (`6 / 40 / 1,249`), paired diffs (`-11.47`, `-9.67`, `-7.50`, `+1.33 pp`), Welch `t` and `df`, panel integrity (0 dead ends, masked actions, forced exits, truncations, or unexplained score mismatches across all 9,000 games), and manifest (`ent_coef` 0.02 vs 0.03 is the only training-setting diff vs `jm_silu_200m`).
- **Overstated statistics:** Recipe-level Welch p-values are `0.29` (vs `ent100_200m`), `0.35` (vs `ent100_300m`), `0.48` (vs `jm_silu_200m`), and `0.88` (vs `v3_noao200m`). The `p = 1.9e-29` sign test compares these 3 trained copies on these deals, not future training seeds (`s1` alone is `-2.0 ± 3.4 pp` vs `ent100 s1`).
- **Factual corrections:** `s1` did not lead `ent100` at 150M (`ent100 s3` had `36.8%` vs `36.3%`); `68.44` `hand_decisions` includes joker moves (`v3_play.py:220`), while plays + discards are `49.4` vs `43.9–46.3`; `$78` at Ante 8 is not distinctive (`ent100` had `$76`, `$67`, `$80.50`); pooled `7.54` packs/g is driven by `s2` (`7.95`) and `s3` (`8.28`), while `s1` opened `6.38` (below `ent100 s1` `6.42` and `s3` `6.55`); `s3`'s moves were already rising from ~140–150M.
- **Gate note:** `G2` (`moves >= 1.0`, `gate_200m.py:115`) counted `s3`'s 20.2 stalling moves as "starvation fixed, 3 of 3" (`G1` caught it).

## 2. Root cause

- **Selling jokers died out early:** `s2` and `s3` fell to `0.05–0.08` sells/game by `7–50M` vs `2.46–3.23` on all 12 SiLU copies starting from `0.030`. On `s2`, selling recovered FIRST (`50M: 0.08 -> 57M: 0.57 -> 60M: 1.34 -> 64M: 2.10`), and training win rate followed (`2.0% -> 3.1% -> 5.7% -> 10.9%` at 71M). `s3` never recovered (`1` shop sale in 1,000 games; `66%` of its final jokers in Ante 6+ games were acquired by Ante 3 vs `39–41%` on healthy copies; first 5-joker board at Ante `4.05` vs `3.06`).
- **Hypothesis A ("0.020 starved exploration"):** Plausible (`2/3` stuck at `0.020` vs `0/12` SiLU JM at `0.030`, one-sided `p = 0.029`, `0/51` broader), but average entropy is the wrong evidence (`s3` had the *highest* `0–20M` entropy at `1.60` vs `1.52` / `1.47`; `s2` escaped while `ent_coef` was falling at `~0.016`; `0.030` is not immune — `v3_noao_s1` stopped selling from `0.030`, and 3 other `0.030` copies dipped and recovered).
- **Hypothesis B ("MoveJoker fired too early"):** Not supported as the main cause (`s1` had the same early burst and stayed healthy; `s2`'s selling was already low before its burst; `v3_noao_s1` failed without MoveJoker).
- **Late stalling before a loss:** 74% of `s3`'s extra steps fall in lost blinds (`48.5` extra steps per lost blind, max `299`, vs `1.06` per beaten blind; `230/242` hand-phase sales in the ante it died, `0/130` games with a sale won). Structurally, loss pays `-1`, steps cost `0` (`obscompat.rs:91`), each 3-substep move discounts the coming `-1` by `0.997^3 ≈ 0.9%` (`v3_buffer.py:393`), and the move cap resets after every real action (`joker_moves.rs:118`). Stalling did not cause `12.8%` (`s3` was already `9.2%` at 150M).
- **`s1` slowdown & late entropy:** Across the nine 200M copies, `H@150M` correlates `-0.40` with final win rate; `ent100 s1` gained `+9.1 ± 3.2 pp` from 150M→200M with `H@150M = 0.16`. The `0.0238` wake-up threshold also fails (sustained moves began from `0.025` down to `0.005`).

## 3. Ranked next steps

- **Monitoring first (every future run):** Add a "stopped selling" alarm (`< 1.0` sells/game at `20–25M`, monitoring only) and tighten `G2` to exclude moves made in lost blinds.
- **1 (Recommended):** Fork `ent100` 200M's saved 50M checkpoints (`ent_coef = 0.0175`, all 3 selling normally) with a gentle `0.0175 -> 0.005` decay over `50M–200M` (paired copy-for-copy against finished `ent100`, 150M steps, needs piecewise schedule + narrow resume exception).
- **2:** Zero-code `0.030 -> 0.010` over `100M` (changes three things at once; never goes below `0.010`).
- **3:** Separate `MoveJoker` tax from macro `ent_coef` (best structural idea; touches CPU + Metal loss code).
- **4:** Warm-start from `jm_silu_100m`.
- **Avoid:** Another `0.020` start; any script or reward bonus for selling.

## 4. Guardrails for the webpage

1. Lead with the frozen board ("Two copies stopped selling jokers. One relearned it and took off; the other played Ante 8 with Ante 3 jokers"), framing it as strong post-hoc evidence, not proof.
2. Explain why average entropy hid the collapse (`s3` had the highest early entropy while one vital action vanished).
3. Keep `s3`'s two problems separate (no selling came first; stalling came late as a symptom).
4. Be honest about `N = 3` copies (show all 3 dots per recipe; pair `p = 1.9e-29` with recipe-level Welch `p = 0.29`; frame `46.3%` as best single copy).
5. Drop "unmistakable", "proves", and threshold rules.
