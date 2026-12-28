# Design: `v3_synergy_compact_300m` (`3 × 300M` Compact 3-Way Pure-RL Stack + One-Sided Floor Move Prior)

**Date:** 28 Dec 2026
**Branch / Base Commit:** `v3-synergy-compact-300m` (branched cleanly from `origin/main` `4379011b`; zero changes to `scripts/` or `native/`)
**Pinned `_native.abi3.so` SHA-256:** `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592` (`jackdaw 1.3.0`, `native_tree = dc4244bc`)

---

## 1. Plain-Language Takeaway

`v3_synergy_compact` (`3 × 200M`, seeds `1, 2, 3`, merged on `origin/main` at `4379011b`) set a new confirmed pure-RL record with all three core Balatro mechanics active (`--joker-moves`, `--tarot-steps`, `--hand-moves`) and zero scripted play:

- **`V3_DEV` (`200M`, `3 × 1,000`):** **`44.80%`** pooled (`s1 = 48.10%`, `s2 = 42.90%`, `s3 = 43.40%`, SD `2.87 pp`), `+4.90 pp` vs `ent100_200m` (`39.90%`, paired `p = 1.03e-6`), `+5.03 pp` vs `arm_t_200m` (`39.77%`, paired `p = 7.46e-7`), `+6.70 pp` vs `ent100_300m` (`38.10%`, paired `p = 1.36e-10`), `+10.73 pp` vs `v3_synergy_prior` (`34.07%`), and `+12.77 pp` vs `v3_synergy_stack` (`32.03%`).
- **`V3_CONF_1` (`200M`, `3 × 1,000` fresh deals, audited by two independent Opus 5.6 reviewers):** **`44.53%`** pooled (`s1 = 47.00%`, `s2 = 41.90%`, `s3 = 44.70%`, SD `2.55 pp`, `-0.27 pp` vs `V3_DEV`), beating `ent100_200m` (`38.10%`), `arm_t_200m` (`37.97%`), and `fork50m_200m` (`38.17%`) by **`+6.37` to `+6.57 pp`** (`p < 2.1e-9` paired, uncorrected Welch `p = 0.0289–0.0351`).
- **Why scale cleanly to `3 × 300M` on fresh training seeds (`4, 5, 6`) next:**
  1. **Still climbing at `200M` with ample optimization headroom:** `v3_synergy_compact` gained `+4.53 pp` from `150M` (`40.27%`) to `200M` (`44.80%`) with low `approx_kl` (`0.0026–0.0032`) and healthy entropy (`-0.188` to `-0.226`), and `s1` already reached `48.10%` on `V3_DEV` (`47.00%` on `V3_CONF_1`).
  2. **Fresh independent training seeds (`4, 5, 6`):** Both `V3_DEV` and `V3_CONF_1` for `v3_synergy_compact` evaluated the same three copies (`s1, s2, s3`), leaving across-seed significance on `V3_DEV` inconclusive (`n = 3`, Welch `p = 0.083–0.094` vs `ent100_200m` / `arm_t_200m`). Running fresh seeds `4, 5, 6` (`TRAIN4x`, `TRAIN5x`, `TRAIN6x`) tests `300M` duration scaling AND provides three completely independent trained copies.
  3. **Fixed-hyperparameter `300M` scaling design:** Keeping every architecture, prior, sub-step discount, entropy schedule (`--ent-schedule-steps 100000000`, matching `ent100_300m`), and exact-FP32 setting identical to `v3_synergy_compact` changes only the training horizon (`--timesteps 300000000 --schedule-steps 300000000`), checkpoint list, and fresh seed set (`4, 5, 6`). Note two design caveats explicitly: (a) comparing `300M` (`s4–s6`) against `200M` (`s1–s3`) changes both horizon and training-seed set together, so any claim that `300M` beats `200M` requires the across-copy Welch 95% CI to exclude zero; and (b) stretching the linear LR schedule to `300M` keeps LR at `1.2e-4` at the `200M` checkpoint (vs `3e-5` at the end of the `200M` run), so intermediate checkpoints can read lower than a completed `200M` run (just as `ent100_300m` read `32.70%` at `200M` before climbing to `38.10%` at `300M`).

---

## 2. Exact Recipe Diff vs `v3_synergy_compact` (`200M`) and `ent100_300m` (`300M`)

| Parameter | `ent100_300m` (Archived 300M JM) | `v3_synergy_compact` (`200M`, `4379011b`) | `v3_synergy_compact_300m` (This Campaign) |
|---|---|---|---|
| Training seeds & copy names | `1, 2, 3` (`v3_ent100_jm300_s{1,2,3}`) | `1, 2, 3` (`v3_synergy_compact_s{1,2,3}`) | **`4, 5, 6` (`v3_synergy_compact_300m_s{4,5,6}`)** |
| Training deal prefixes | `TRAIN{1,2,3}x` | `TRAIN{1,2,3}x` | **`TRAIN{4,5,6}x`** |
| Total timesteps (`--timesteps`) | `300,000,000` | `200,000,000` | **`300,000,000`** |
| LR linear schedule (`--schedule-steps`) | `300,000,000` (`3e-4 -> 3e-5`) | `200,000,000` (`3e-4 -> 3e-5`) | **`300,000,000` (`3e-4 -> 3e-5`)** |
| Entropy schedule (`--ent-schedule-steps`) | `100,000,000` (`0.03 -> 0.005`, then flat) | `100,000,000` (`0.03 -> 0.005`, then flat) | `100,000,000` (`0.03 -> 0.005`, then flat) |
| Active mechanics | `--joker-moves` only | `--joker-moves --tarot-steps --hand-moves` | `--joker-moves --tarot-steps --hand-moves` |
| Policy / representation | Full actor (`2.20M` params) | `--compact-actor --slot-act silu --slot-center --move-phase-bias` (`727k` params) | Identical (`727k` params) |
| Move prior | None | `--move-prior-mode floor --move-prior-coef 0.04 --jm-prior 0.01 --hm-prior 0.005` | Identical |
| Sub-step discount | `--jm-substep-gamma 0.997 --jm-substep-lambda 0.95` | `--jm-substep-gamma 0.997 --jm-substep-lambda 0.95` | Identical |
| Precision env vars | `METAL_NA=1`, `FAST_SILU=0`, `FAST_TANH=1` | `METAL_NA=1`, `FAST_SILU=0`, `FAST_TANH=0` | Identical (`FAST_SILU=0`, `FAST_TANH=0`) |
| Native module `_native.abi3.so` | `8226a973...` (`jackdaw 1.3.0`) | `e1001479...` (`jackdaw 1.3.0`) | Identical (`e1001479...`) |
| Checkpoints kept (`--keep-ckpt*`) | `keep-ckpt 2`, `keep-ckpt-at 100M 200M 250M` | `keep-ckpt 2`, `every 50M`, `at 100M 150M` | **`keep-ckpt 2`, `every 50M`, `at 150M 200M 250M`** |
| Evaluated `V3_DEV` milestones | `100M, 200M, 250M, 300M` | `100M, 150M, 200M` | **`150M, 200M, 250M, 300M (final)`** |

---

## 3. Why `--jm-substep-gamma` Stays `0.997` and How H3 Is Calibrated

- **Pure-duration scaling:** Changing `--jm-substep-gamma` to `0.995` simultaneously with `200M -> 300M` would confound horizon scaling with discount tuning. Keeping `0.997` directly answers whether `v3_synergy_compact` scales past `45%` toward `50%` on a `300M` budget.
- **Why `.VALID` is scoped to integrity gates from Day 1:** In `v3_synergy_compact`, `s3` produced `lost_blind_extra = 2.4134` at `200M` (`94.5%` exact multiples of 3, `max = 18` = 6 joker moves, `0` cap hits, `0` forced exits), while `s1` (`0.4027`) and `s2` (`1.1524`) stayed well below `2.0` (pooled mean `1.3228`). That highlighted a governance lesson: `.VALID` must certify **panel integrity** (`0` forced exits, `0` truncations, `0` dead ends, `0` masked actions, `0` AO1 firings, `0` move-family ref overflows, `0` self-check mismatches, `ao_check`, `panel_valid` on `300M` `final.zip`, exact `3 × 1,000` deals, SHA-256 disk/ledger pins), whereas behavioural stalling metrics (`lost_blind_extra`, cap hits) belong under **H3** (`pooled lost_blind_extra < 2.0` and `per-copy < 3.0`, while transparently reporting the strict `< 2.0` per-copy count and multiples-of-3 diagnostic beside it).

---

## 4. Code Verification Status

No files in `scripts/` or `native/` are modified by this campaign. The training, Metal 4 NA, AMX, and evaluation code at `origin/main` (`4379011b`) is identical to the code already audited with zero code blockers by Claude Opus 5.6 and GPT-6.3 Astra ([v3_synergy_compact_prelaunch_opus56.md](../../advisor/v3_synergy_compact_prelaunch_opus56.md), [v3_synergy_compact_prelaunch_astra63.md](../../advisor/v3_synergy_compact_prelaunch_astra63.md)) and validated end-to-end across `3 × 200M` training + `V3_DEV` + `V3_CONF_1`. Before launching `3 × 300M`, the staged APFS job copy will run the minimum test checks, a `16,384`-step staging smoke with `--seed 4`, a 3-deal `V3_SMOKE` evaluation, and `scripts/ao_check.py`.
