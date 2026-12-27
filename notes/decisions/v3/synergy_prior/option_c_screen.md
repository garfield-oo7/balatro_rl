# Option C Ceiling-Breaker Screen (`20M` Steps, Unified 3-Way Pure-RL Stack)

**Date:** 27 Dec 2026
**Git Commit:** `dde60a51` (Option C code at `46c9c98c`, `v3_eval.py` allowlist at `dde60a51`)
**Isolated `_native.abi3.so` SHA-256:** `e1001479297e28a14b0738d09daafc873ae4138e670d75cf0c21e004b5a91592`
**Backbone (`C0`):** `v3_synergy_prior_s1` at `20M` (`--joker-moves --jmove-anchor --tarot-steps --hand-moves --hmove-anchor --slot-act silu --slot-center --move-phase-bias --move-prior-coef 0.04 --jm-prior 0.01 --hm-prior 0.005 --jm-substep-gamma 1.0`, `seed 1`, Metal 4 NA, exact FP32 SiLU).
**Evaluation Panel:** `V3_DEV` (`1100000–1100999`, `1,000` paired deals per arm, greedy exact-FP32 `--fast-amx`, `ao_check` PASS, finalized `.gz`). **`V3_CONF_1` and `V3_CONF_2` strictly untouched.**

---

## 1. Plain-Language Takeaway

1. **Both `C1` (Representation: stripping `11,520` dead `MENU_KEYS` from the actor + adding positional `8×8` held-joker embeddings to actor and critic) and `C3` (30% Ante 5–8 late-ante starts) nearly doubled the `20M` `V3_DEV` win rate with high statistical significance (`p < 0.004` on `1,000` paired deals):**
   - **`C1` (`--compact-actor`):** **`4.90%`** vs `C0`'s `2.50%` (**`+2.40 pp`**, paired 95% CI `[+0.86, +3.94]`, `p = 0.0022`). It cut actor trunk parameters by **>80%** (`1,023` vs `12,479` input width), raised critic explained variance to the highest in the screen (`0.757` vs `0.731`), cut `approx_kl` by **42%** (`0.0096` vs `0.0165`), raised Ante 6–8 boss survival by `+6.7 / +6.4 / +2.4 pp`, raised shop economy (`$27/$27` vs `$22/$22`), raised Tarot activity (`0.374/g` vs `0.228/g`), and ran at **full Metal 4 NA speed (`12m 58s`)**.
   - **`C3` (Late-Ante Starts, Antes 5–8, `14.84%` late-step exposure):** **`4.80%`** vs `C0`'s `2.50%` (**`+2.30 pp`**, paired 95% CI `[+0.75, +3.85]`, `p = 0.0036`) with a massive **`+1.284` blinds beaten** gain (`11.61` vs `10.32`, `p = 7.9e-14`) and strong late economy (`$35` Ante 5 / `$92` Ante 8). Tradeoff: `2.5×` slower wall clock (`32m 15s` vs `12m 58s`) due to deterministic Rust replay of Ante 5–8 prefixes and bypassing the direct-step shortcut.
2. **`C2` (Horizon: `--gamma 0.995 --n-steps 2048`) lagged on early `20M` win rate (`1.80%`, `-0.70 pp`, `p = 0.250`) because doubling `n_steps` halved the number of PPO updates by `20M`,** even though it produced the strongest early economy (`$36` Ante 5 / `$34` Ante 8) and the earliest greedy joker moves (`0.238/g`, `78.7%` best order). Testing `--gamma 0.995` at standard `--n-steps 1024` (without halving updates) remains an option if combined later.
3. **Strongest candidate for the `40% -> 50%+` `3 × 200M` push:** Stack **`C1` (`--compact-actor` + positional held-joker embeddings)** with the **one-sided (floor-only) or annealed Reverse-KL move prior** (removing the upper pull identified in the audited `v3_synergy_prior` run), and optionally add a lighter `15–20%` Ante 5–8 late-start curriculum (`C3`) or `--gamma 0.995` (at `n_steps = 1024`).

---

## 2. Side-by-Side `20M` Ceiling-Breaker Table (`V3_DEV`, `1,000` Paired Deals Each)

| Arm | Single Change vs `C0` | Wall Clock | Train Win % (18–20M) | Greedy `V3_DEV` Win % | Paired Win Δ vs `C0` | Paired 95% CI | Paired p-value | Mean Blinds | Ante 6 Survival | Ante 7 Survival | Ante 8 Survival | Critic EV (18–20M) | Approx KL (18–20M) | Ante 5 Shop $ | Ante 8 Shop $ | Greedy JM / Game | Greedy Tarot / Game | Greedy HM / Game | Skips / Game | Forced / AO1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`C0`** | Baseline (`v3_synergy_prior_s1 @ 20M`) | ~16m | 1.71% | 2.50% | +0.00 pp | — | — | 10.32 | 29.5% | 10.9% | 2.5% | 0.731 | 0.0165 | $22 | $22 | 0.009 | 0.228 | 0.000 | 4.28 | 0 / 0 |
| **`C1`** | `--compact-actor` (strip `MENU_KEYS` + pos `8×8` joker emb) | **12m 58s** | 2.44% | **4.90%** | **+2.40 pp** | `[+0.86, +3.94]` | **0.0022** | 9.94 | **36.2%** | **17.3%** | **4.9%** | **0.757** | **0.0096** | $27 | $27 | 0.000 | **0.374** | 0.000 | 5.72 | 0 / 0 |
| **`C2`** | `--gamma 0.995 --n-steps 2048` | 12m 44s | 0.42% | 1.80% | -0.70 pp | `[-1.89, +0.49]` | 0.250 | 9.77 | 18.3% | 5.9% | 1.8% | 0.733 | 0.0210 | **$36** | $34 | **0.238** | 0.326 | 0.000 | 3.27 | 0 / 0 |
| **`C3`** | 30% Ante 5–8 late starts (`14.84%` late-step share) | 32m 15s | 6.82%* | **4.80%** | **+2.30 pp** | `[+0.75, +3.85]` | **0.0036** | **11.61** | 34.7% | 13.1% | 4.8% | 0.743 | 0.0142 | $35 | **$92** | 0.000 | 0.187 | 0.000 | 4.29 | 0 / 0 |

*\*Note on `C3` `Train Win %`: `6.82%` includes episodes started in Antes 5–8 and is not directly comparable to full-game `Train Win %`; `V3_DEV` (`4.80%`, `+2.30 pp`) is evaluated purely from Ante 1 on identical deals.*
*\*\*Note on `C1` Mean Blinds (`9.94` vs `10.32`): `C1` beat more bosses at every single Ante 1–8 (`96.2% / 91.5% / 87.0% / 77.8% / 58.4% / 36.2% / 17.3% / 4.9%` vs `C0`'s `92.8% / 88.6% / 84.3% / 73.8% / 52.1% / 29.5% / 10.9% / 2.5%`); its lower raw blind count reflects skipping `1.44` more Small/Big blinds per game (`5.72` vs `4.28`).*

### Exploration Health Across All Four Arms (`18M`–`20M` TensorBoard Means)

| Arm | Shop JM Prob | Blind JM Prob | Hand JM Prob | Hand HM Prob | Hand LSE | JM Sub-Step Share | HM Sub-Step Share | Tarot Sub-Step Share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `C0` | 0.0045 | 0.0231 | 0.0025 | 0.0013 | 11.02 | 1.33% | 0.17% | 0.68% |
| `C1` | 0.0051 | 0.0149 | 0.0027 | 0.0011 | 10.38 | 1.20% | 0.14% | 0.86% |
| `C2` | 0.0048 | 0.0358 | 0.0021 | 0.0013 | 10.19 | 2.20% | 0.17% | 0.70% |
| `C3` | 0.0103 | 0.0115 | 0.0027 | 0.0012 | 9.72 | 1.48% | 0.14% | 0.66% |

---

## 3. Verification & Provenance

- **C1 Parity (`tests/test_option_c_compact_actor.py` + `tests/test_v3_synergy_prior.py` + `tests/test_v3_amx.py` + `tests/test_v3_mps.py`):** `82/82` passed — Metal FP32 vs PyTorch `< 5e-6` across all 52 slices (`target_kl=None` & `100.0`), Metal 4 NA finite, `AMXRolloutActor` & `AMXEvalActor(fast_amx=False/True)` `0` mismatches & `0` fallbacks, save/load exact parity, actor trunk parameter reduction `>80%`.
- **C3 Exact Replay (`scripts/late_starts.py replaytest`):** `10/10` deals reached Ante 5+ with `0` hash/obs/reward/mask mismatches; bank `c3_bank_a58_m1000` has `2,753` Ante 5–8 entries (`A5: 994`, `A6: 755`, `A7: 576`, `A8: 428`, SHA-256 `77c9538f...`) on disjoint deals `13,100,000–13,102,999`.
- **All 4 Option C Eval Panels (`V3_DEV`, `1,000` deals each):** `ao_check` PASS, `0` forced exits / truncations / dead ends / masked actions / AO1 firings, finalized `.gz` via `scripts/finalize_panel.py`.
- **Artifacts:**
  - Launch log: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/option_c/logs/launch_log.tsv`
  - Evals: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/eval/option_c/{c0_20m_dev_v1,c1_20m_dev,c2_20m_dev,c3_20m_dev}`
  - C3 replaytest & bank: `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/eval/option_c/c3_replaytest.json`, `/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_prior/option_c/c3_bank_a58_m1000`
