# Independent 5M Evaluation of Arm L (`v3_1L`, Latent LayerNorm)

## 10-Line Summary

1. **Overall 5M Gate (`hypothesis.md`): PASS.** Both pre-registered bars were met cleanly with zero code, simulator, or evaluation defects.
2. **Bar 1 (Training mean ante in 4.5M–5.0M, bar ≥ 3.65 in ≥ 2/3 copies): CLEAR PASS (3/3 copies)** — recomputed at **3.82 / 3.95 / 3.81** (mean **3.86 ± 0.08**), beating plain v3.1 (**3.45**, +0.41) and matching A2 (**3.84**).
3. **Bar 2 (Ante 5 Boss beaten on 600 curve games, bar ≥ 30.0% pooled): PASS with spread** — recomputed at **204/600 = 34.0%** (Wilson 95% CI 30.3–37.9%, deal-clustered 95% CI 29.5–38.5%; copies **34.5% / 44.0% / 23.5%**), matching A2 (**35.3%**) and far ahead of plain v3.1 (**24.3%**, +9.7 pts, sign test `p = 3.8e-5`).
4. **Finding 1 — Latent bounded & saturation fixed, KL stabilized halfway:** The actor's trunk output ("latent") stayed flat at norm **17.3–17.9** (plain v3.1 grew to **40.0–49.8**), cutting shop-head `tanh` saturation in half (**36–55%** vs **71–78%**) and stopping KL from climbing — yet `approx_kl` plateaued at **0.0223** (still 1.7× A2's **0.0133**) because all shop context still flows through the shared trunk.
5. **Finding 2 — 2× sample-efficiency jump, skip collapse gone:** At 5M, `v3_1L` matches plain v3.1's **10M** curve (`34.0%` vs `34.3%` Ante 5 Boss; `12.8%` vs `12.7%` Ante 6 Boss), and all 3 copies skip blinds (`2.54–3.58`/game vs plain v3.1's `0.00 / 0.00 / 3.15`).
6. **Finding 3 — Two of three copies collapsed on shop selling:** `s1` (**2/1,028**) and `s3` (**2/877**) almost never sell jokers in Ante 4–6 shops (5-joker SellJoker margin **-6.68 / -7.92** logits) and remain nearly blind to `global` cash, whereas `s2` sells actively (**578/1,086 = 0.53/visit**) and crushed Ante 5 Boss at **44.0%** (beating every A2 copy).
7. **Remaining v3.1 flaws:** Skipping is still uniform across all 24 tags (entropy **3.14/3.18** vs A2 **2.98**; `v3` skip tags still get only **0.4%** of trunk first-layer energy), Eye/Mouth Boss clear rates lag A2, and training speed stays **~430 steps/s** (58% of A2's **740**).
8. **What 5M cannot settle:** Wins at 5M are noise (**1/600** vs A2 **2/600**), and even A2 has not learned The Needle discarding by 5M (**0.50** vs `v3_1L` **0.51** discards at Ante 4+).
9. **Recommendation:** **Wait ~3 hours for Arm S's 5M gate before launching tonight's compute.** Then, if S passes (or fixes shop selling), **test `L + S` combined** rather than spending 6.4h continuing `L` alone with 2 of 3 copies already shop-sell-collapsed.
10. **Fallback if S fails:** Resume `v3_1L` from 5M to 15M (~6.4h, pre-registered bar ≥ 30/600 wins), adding a 10M curve check to catch early whether `s1` and `s3` recover shop selling.

---

## Plain-Language Terms (Explained on First Use)

- **Latent:** The vector of 256 numbers leaving the actor's shared middle layers (the **trunk**) before each decision **head** (hand play, shop, blind select) scores individual actions.
- **LayerNorm (Layer Normalization):** Rescales a vector to mean 0 and spread 1, then multiplies by a learned per-element gain (`weight`) and adds a learned `bias`. Arm L adds `LayerNorm(256)` to the actor latent only (`scripts/v31_policy.py:229-230,288-289`).
- **`approx_kl` (KL divergence per update):** How far one PPO training update shifts the policy's action probabilities. Smaller values (`~0.01`) mean steady steps inside PPO's safe region; higher values (`>0.03`) mean abrupt swings.
- **`clip_fraction`:** Share of training decisions where one update changed the chosen action's probability by more than 20%, triggering PPO's safety brake.
- **`tanh` saturation:** The `tanh` squashing function flattens near `-1` and `+1` (`|h| > 0.95`). Saturated neurons stop reacting to differences between shop items or cards.
- **Logit:** The raw, unnormalized score a network gives an action before converting scores into probabilities (`softmax`). A difference of `+1.0` logit multiplies an action's odds by `e ≈ 2.7×`.
- **Wilson 95% CI / deal-clustered bootstrap CI:** Confidence intervals for a win or clear rate. Wilson assumes independent games; deal-clustered resampling resamples the 200 shared deals with replacement (4,000 draws), accounting for correlations when all 3 copies face the same deal.
- **Counterfactual probe:** Editing one input feature (such as dollars in `global`) while holding all other inputs fixed, then measuring how the model's action logits move.

---

## 1. Pre-Registered 5M Gate (Recomputed From Raw Files)

All numbers below were recomputed directly from raw SB3 training logs (`jobs/v31t/run/logs/v3_1L_s{1,2,3}.1216_171453.n1.log`, plus A2 and v3.1 reference logs) and raw per-game records (`eval/v3_1L_5M_dev200/results.json` and the 5M curve `results.json` files for A2 and v3.1) using `analyze_gate_and_logs.py` and `analyze_eval_600.py` in this folder.

### Bar 1 — Training Mean Ante Reached in `(4.5M, 5.0M]`

Pre-registered bar (`notes/decisions/v3/v31_tests/hypothesis.md:40,63`): **≥ 3.65 in at least 2 of 3 copies** over the 0.5M window `(4.5M, 5.0M]` (61 logged updates per copy).

| Recipe | s1 (mean ± SEM) | s2 (mean ± SEM) | s3 (mean ± SEM) | 3-Copy Mean ± SD | Copies ≥ 3.65 | Verdict |
|---|---:|---:|---:|---:|---:|---|
| **Arm L (`v3_1L`)** | **3.8239 ± 0.0137** | **3.9484 ± 0.0156** | **3.8123 ± 0.0173** | **3.8615 ± 0.0754** | **3 / 3** | **PASS** |
| Plain `v3.1` | 3.4608 ± 0.0153 | 3.4698 ± 0.0150 | 3.4213 ± 0.0143 | 3.4507 ± 0.0258 | 0 / 3 | FAIL |
| `A2` | 3.7516 ± 0.0161 | 3.8859 ± 0.0203 | 3.8713 ± 0.0165 | 3.8363 ± 0.0737 | 3 / 3 | PASS |

*Source: `gate_bar1_recomputed.csv` (recomputed from raw logs; matches `gate_5m_v3_1L.txt` to 2 decimals).*

- **Margin & certainty:** Even `v3_1L`'s lowest copy (`s3 = 3.8123`) sits **+0.1623** above the 3.65 bar (>9 SEMs above the bar); the mean margin is **+0.2115**. Paired by training seed against plain v3.1, every twin gained strongly (`+0.363 / +0.479 / +0.391`, mean **+0.4109 ± 0.0602**, paired `t(2) = +11.82`, 95% CI `[+0.261, +0.561]`). Against A2, `v3_1L` is statistically tied (`+0.072 / +0.063 / -0.059`, mean **+0.0252**, `t(2) = +0.60`, 95% CI `[-0.156, +0.207]`).
- **Window stability:** `v3_1L` clears 3.65 in **3 of 3 copies** across every checked window near 5M: `(4.0M, 4.5M]` (`3.67 / 4.03 / 3.66`), `(4.25M, 4.75M]` (`3.73 / 4.04 / 3.74`), `(4.5M, 5.006M]` including the final 5,005,312 update (`3.82 / 3.95 / 3.81`), and `(4.75M, 5.0M]` (`3.87 / 3.91 / 3.84`). Bar 1 is completely insensitive to window noise.

### Bar 2 — Ante 5 Boss Beaten on 600 Curve Games (200 V3_DEV Deals × 3 Copies)

Pre-registered bar (`hypothesis.md:41`): **≥ 30.0% pooled** across the first 200 V3_DEV deals (`1100000..1100199`, verified exact match across all 9 copy evaluations).

| Recipe | Pooled A5 Boss Beaten | Wilson 95% CI | Deal-Clustered 95% CI | Per Copy (s1 / s2 / s3) | Copy SD | Top Boss Ante | Wins (/600) | Verdict |
|---|---:|---:|---:|---|---:|---:|---:|---|
| **Arm L (`v3_1L`)** | **204 / 600 (34.00%)** | 30.3–37.9% | 29.5–38.5% | **34.5% / 44.0% / 23.5%** | 10.3% | **4.038** | 1 (0/1/0) | **PASS** |
| Plain `v3.1` | 146 / 600 (24.33%) | 21.1–27.9% | 20.3–28.5% | 26.0% / 28.5% / 18.5% | 5.2% | 3.768 | 1 (0/1/0) | FAIL |
| `A2` | 212 / 600 (35.33%) | 31.6–39.2% | 30.7–40.0% | 28.5% / 39.0% / 38.5% | 5.9% | 3.955 | 2 (0/2/0) | PASS |

*Source: `gate_bar2_recomputed.csv` (recomputed directly from `results.json`; matches `summary.json` and `gate_5m_v3_1L.txt`).*

- **Margin & certainty:** `v3_1L` clears the 30.0% bar by **+4.00 percentage points** (+24 games). On paired deals against plain v3.1, the gain is **+9.67 points** (`126` deals beaten only by `v3_1L` vs `68` only by v3.1, two-sided sign test `p = 3.77e-5`, deal-clustered 95% CI `[+5.0%, +14.3%]`; all three twins improved: `+8.5% / +15.5% / +5.0%`, paired `t(2) = +3.13`). Against A2, `v3_1L` is statistically indistinguishable pooled (`-1.33` points, `93` vs `101`, `p = 0.615`, deal-clustered 95% CI `[-6.0%, +3.2%]`).
- **Caveat — large copy spread:** Unlike Bar 1, Bar 2 carries real uncertainty across training seeds. The deal-clustered 95% CI (`29.5–38.5%`) just touches 30%, and `v3_1L`'s copy-to-copy SD (**10.3%**) is nearly twice A2's (**5.9%**). `s2` (**44.0%**, 88/200) outperforms every A2 copy, while `s3` (**23.5%**, 47/200) falls below the 30% bar (`-15.0%` vs A2 `s3`, `p = 1.35e-4`). Section 3 shows *why*: `s2` learned shop selling while `s1` and `s3` collapsed on it.

### Audit: Bugs, Confounds, and Provenance

Checked in `analyze_gate_and_logs.py` and `analyze_eval_600.py`:
- **Clean provenance:** All three `manifest.json` files confirm `policy: V31Policy`, `latent_norm: true`, `shop_direct: false`, `hand_cap: 32`, `schedule_steps: 30000000`, clean git commit `e7d009e4`, and identical native engine `module_sha256` (`49fed63f...`) and `joker_layer` (`ao1`) to plain v3.1. All three `final.zip` and `manifest.json` sha256 hashes match `eval/v3_1L_5M_dev200/v3_eval.json`.
- **Clean training & evaluation health:** Zero NaN/Inf/Traceback lines across all three logs; zero `ref_overflow`, `subsampled`, `hand_ref_overflow`, `dead_ends`, `forced_exits`, `truncations`, or `masked_taken` in both training and the 600 eval games. `ao_check` passed (`6,347` firings, `396` reorder changes — 2× plain v3.1's `195`, near A2's `450`). Active RSS stayed safe (median `2,175–2,217 MB`, peak `3,537–3,699 MB`, under the 4 GB launch limit).
- **Schedules & timing:** Logged `lr` at 5M is `0.000255` across `v3_1L`, plain v3.1, and A2 (exact match to the 30M linear schedule `0.0002550`). One tiny offset: `v3_1L` evaluated `final.zip` at **5,005,312 steps**, whereas A2 and v3.1 5M curve checkpoints sit at **5,013,504 steps** (1 update / 0.16% earlier; negligible). The 6h33m pause at ~0.97M steps (17:57–00:31 SGT, `SIGSTOP`/`SIGCONT`) changed wall time only — no restart, no lost steps, and no anomaly at 1M in the SB3 logs.
- **Unseparated bundle confound (inherited from v3.1):** `v3_1L` uses `hand_cap=32` (`742` hand decisions >8 cards, `0` >32) while A2 uses `hand_cap=8`; comparisons vs plain v3.1 isolate `latent_norm` cleanly.

---

## 2. Did the Change Do What It Was Meant To? (Directly Measured)

Using `probe_internals.py` and `probe_followup.py` (CPU forward passes on fixed real observations from 16 V3_DEV deals with `hand_len ≤ 8`, so all three architectures score the exact same states: 180 hand-play, 160 shop, 80 pack, 80 blind-select states).

### 2.1 Actor Latent Norm & LayerNorm Affine Gain

| Step (s1) | Run | Hand `‖z_raw‖` | Hand `‖z_post‖` | Shop `‖z_post‖` | Critic `‖z_vf‖` | `LN.weight` RMS (max) | Shop `ctx_std` | Shop `sat95` | Shop Active Units (/64) | Hand `sat95` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1M | `v3_1L` | 15.04 | **16.66** | **16.56** | 9.93 | 1.028 (1.099) | 1.43 | 25.6% | 48.8 | 46.7% |
| 1M | `v3.1` | 30.47 | 30.47 | 25.08 | 11.37 | — | 2.34 | 48.4% | 35.3 | 55.4% |
| 1M | `A2` | 19.39 | 19.39 | 15.06 | 9.80 | — | 2.44 | 52.0% | 31.1 | 17.9% |
| 3M | `v3_1L` | 14.16 | **17.30** | **17.19** | 9.94 | 1.066 (1.186) | 1.44 | 25.2% | 50.6 | 57.5% |
| 3M | `v3.1` | 35.78 | 35.78 | 34.78 | 10.36 | — | 3.76 | 65.6% | 24.5 | 66.7% |
| 3M | `A2` | 19.74 | 19.74 | 15.70 | 11.25 | — | 3.24 | 67.5% | 22.5 | 27.4% |
| **5M** | **`v3_1L`** | **17.37** | **17.85** | **17.67** | **9.45** | **1.094 (1.248)** | **1.72** | **36.0%** | **44.8** | **60.2%** |
| **5M** | **`v3.1`** | **44.72** | **44.72** | **39.95** | **9.35** | — | **4.36** | **70.6%** | **21.4** | **73.8%** |
| **5M** | **`A2`** | **18.72** | **18.72** | **17.50** | **10.87** | — | **3.89** | **73.7%** | **19.4** | **33.9%** |

*Source: `internals_trajectory.csv`, `internals_5m_seeds.csv`. Active units = mean count (of 64) whose `tanh` hidden values vary with `std > 0.05` across action rows within a shop state.*

All 3 copies at 5M confirm the same pattern (`internals_5m_seeds.csv`):
- **Latent bounded completely:** `v3_1L` post-LN norm is **17.85 / 17.55 / 17.72** (hand) and **17.67 / 17.34 / 17.79** (shop, RMS `1.08–1.11`) — matching A2 (`17.76–19.30` hand, `17.03–18.94` shop) and cutting plain v3.1 (`44.23–49.77` hand, `39.95–41.74` shop) by **2.5×**. Even **pre-LN** `‖z_raw‖` stopped growing (**17.37 / 20.68 / 15.98** vs plain v3.1 **44.23–49.77**), because LayerNorm removes any scale payoff from inflating trunk weights. The learned `latent_ln.weight` RMS crept up only slowly (`1.028 → 1.094` on s1, `1.069` s2, `1.083` s3; about `+0.016/M`), and critic `‖z_vf‖` stayed untouched (`9.45` vs `9.35`).
- **Shop-head saturation cut in half — cleaner than A2:** `v3_1L`'s `shop_ctx` spread stayed compact (`1.72 / 2.45 / 1.80` vs plain v3.1 `4.36 / 5.20 / 4.96`), dropping `shop_head` saturation (`|h| > 0.95`) from **70.6–78.1%** down to **36.0% / 54.5% / 36.2%** (even lower than A2's **73.3–74.4%**) and **more than doubling** active row-discriminating units (**44.8 / 34.8 / 44.4** vs plain v3.1 **21.4 / 17.0 / 19.0** and A2 **19.4 / 18.1 / 19.1**). `hand_head` saturation also dropped from **73.8–75.6%** to **58.0–62.0%** (still above A2 `slot_head`'s **33.9–43.7%**).

### 2.2 `approx_kl` and `clip_fraction`: Stabilized, But Only Halfway to A2

| Metric in `(4.5M, 5.0M]` | `v3_1L` (s1 / s2 / s3; mean) | Plain `v3.1` (mean) | `A2` (mean) | Gap to A2 Closed |
|---|---|---|---|---:|
| `approx_kl` | 0.0221 / 0.0215 / 0.0235 (**0.0223**) | 0.0294 / 0.0262 / 0.0306 (**0.0288**) | 0.0127 / 0.0136 / 0.0137 (**0.0133**) | **42%** |
| `clip_fraction` | 0.115 / 0.114 / 0.110 (**0.113**) | 0.139 / 0.136 / 0.146 (**0.141**) | 0.093 / 0.100 / 0.099 (**0.097**) | **64%** |
| 2–5M updates `KL > 0.03` | **8 / 1,098 (0.7%)** (4 / 0 / 4) | 196 / 1,098 (17.9%) (70 / 14 / 112) | 0 / 1,098 (0.0%) | **96%** |
| 2–5M KL slope (`/M steps`) | **-0.0000 / +0.0003 / +0.0008** | +0.0034 / +0.0015 / +0.0026 | -0.0000 / -0.0000 / +0.0002 | **Flat (stopped climbing)** |

*Source: `gate_bar1_recomputed.csv`, `training_bins_500k.csv`, `analyze_gate_and_logs.py`. One isolated spike occurred in `v3_1L s1` (`KL = 0.0624` at step 2,375,680; clip `0.131`, ante unaffected).*

**Why is `v3_1L`'s `approx_kl` still 0.0223 (1.68× A2) even with a bounded latent?** Three direct measurements (`internals_phase_drift.csv`, `probe_followup.py`) explain it:
1. **Shop and pack still absorb the biggest updates:** Across the final 5 training updates (`4.964M → 5.005M`, 3-copy mean), `v3_1L`'s policy moved most in **shop (`KL = 0.1153`)** and **pack (`0.0921`)**, vs **hand (`0.0776`)** and **blind_select (`0.0317`)**. Over `4M → 5M`, `v3_1L` still drifted more than A2 in shop (`0.665` vs `0.532`), pack (`0.637` vs `0.436`), and blind_select (`0.300` vs `0.105`), even though its shop latent shift `‖Δz_post‖` dropped 41% from plain v3.1 (`25.62 → 15.22`, close to A2's `13.22`).
2. **Unsaturated `shop_head` is *more* sensitive per unit latent shift:** Under a fixed unit nudge `‖Δz_post‖ = 1.0`, `v3_1L`'s shop KL is **0.00253** — **higher** than both plain v3.1 (**0.00165**) and A2 (**0.00172**), and still **0.00202** when applied before LayerNorm (`‖Δz_raw‖ = 1.0`). Because `v3_1L` has twice as many unsaturated `tanh` units and **100% of shop context still routes through the shared `[256, 256]` trunk** (no direct skip connections), every coherent trunk update pushes shop logits harder than in A2.
3. **Important positive:** Because `v3_1L`'s KL is **flat** rather than rising, it should *decline* alongside the linear learning-rate schedule beyond 5M (unlike plain v3.1, whose KL climbed to `0.034` at 10–15M as its latent hit `74–96`). Note: we did not run an exact single-update replay (avoiding training rollouts under the read-only 2-core limit); our drift numbers come from saved checkpoints 5 updates apart (`4.964M → 5.005M`) and 1M apart (`4M → 5M`).

---

## 3. Learning Pace and Behaviour vs A2 and Plain v3.1

### 3.1 Training Curve Over 0–5M (3-Copy Means)

| Step Bin | Ante `v3_1L` | Ante `v3.1` | Ante `A2` | KL `v3_1L` / `v3.1` / `A2` | Entropy `v3_1L` / `v3.1` / `A2` | EV `v3_1L` / `A2` | Skip% `v3_1L` / `v3.1` / `A2` |
|---|---:|---:|---:|---|---|---|---:|
| 0.0–0.5M | 1.397 | 1.373 | 1.556 | .0088 / .0085 / .0151 | -3.29 / -3.34 / -3.30 | .313 / .340 | 1.99 / 2.21 / 1.32 |
| 0.5–1.0M | 2.564 | 2.538 | 2.582 | .0160 / .0153 / .0144 | -2.01 / -2.06 / -2.32 | .660 / .648 | 0.20 / 0.06 / 0.18 |
| 1.0–1.5M | **3.028** | 3.033 | 2.861 | .0184 / .0192 / .0133 | -1.90 / -1.92 / -2.23 | .737 / .694 | 0.32 / 0.57 / 0.50 |
| 1.5–2.0M | **3.267** | 3.286 | 3.043 | .0199 / .0217 / .0133 | -1.85 / -1.85 / -2.18 | .756 / .715 | 1.45 / 0.69 / 1.32 |
| 2.0–2.5M | **3.450** | 3.325 | 3.305 | .0213 / .0234 / .0130 | -1.82 / -1.92 / -2.09 | .770 / .749 | 2.11 / 0.78 / 1.99 |
| 2.5–3.0M | **3.530** | 3.336 | 3.425 | .0222 / .0244 / .0133 | -1.86 / -2.00 / -2.06 | .774 / .756 | 2.38 / 0.74 / 2.57 |
| 3.0–3.5M | **3.670** | 3.381 | 3.521 | .0226 / .0260 / .0133 | -1.83 / -2.00 / -2.06 | .783 / .765 | 2.48 / 0.74 / 2.66 |
| 3.5–4.0M | 3.687 | 3.476 | **3.719** | .0227 / .0276 / .0133 | -1.87 / -1.96 / -1.96 | .782 / .781 | 2.50 / 0.75 / 2.96 |
| 4.0–4.5M | 3.784 | 3.407 | **3.796** | .0225 / .0295 / .0132 | -1.85 / -1.99 / -1.94 | .791 / .785 | 2.95 / 0.84 / 3.10 |
| 4.5–5.0M | **3.862** | 3.451 | 3.836 | .0223 / .0288 / .0133 | -1.84 / -1.99 / -1.95 | .784 / .772 | 3.28 / 0.93 / 3.40 |

*Source: `training_bins_500k.csv` (`EV` = critic explained variance; higher is better).*

- **The 2–5M stall is broken:** Plain v3.1 flattened after 2M (`+0.016 / +0.056 / +0.091` antes/M). `v3_1L` kept climbing at **`+0.151 / +0.188 / +0.152` antes/M** (mean `+0.164/M`), matching A2 at 5M. One nuance: A2's 3–5M slope (`+0.197/M` mean: `+0.215 / +0.140 / +0.235`) was slightly steeper than `v3_1L`'s (`+0.137/M`: `+0.173 / +0.139 / +0.100`), so A2 caught up from behind.
- **No entropy reversal, stronger critic:** Plain v3.1's policy got noisier from 2M to 5M (`-1.85 → -1.99`); `v3_1L` stayed steady (`-1.82` to `-1.87`), and kept v3.1's better critic (`EV = 0.784` vs A2 `0.772`, `value_loss = 0.188` vs `0.213`).
- **Speed unchanged:** `v3_1L` trained at median `426 / 437 / 427` steps/s per copy (slightly faster than plain v3.1's `392–397` in 0–5M, likely less background contention), still **58%** of A2's `740–741` steps/s.

### 3.2 The 600 Curve Games: Ante Curve & Per-Copy Habits

Pooled share beating each Ante's Boss (`eval_boss_by_ante.csv`):

| Recipe (5M, 600 games) | Ante 1 | Ante 2 | Ante 3 | Ante 4 | **Ante 5** | Ante 6 | Ante 7 | Ante 8 (win) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`v3_1L`** | 98.3% | 92.5% | 88.8% | **73.0%** | **34.0%** | **12.8%** | **4.2%** | 0.2% (1) |
| Plain `v3.1` | 97.7% | 93.7% | 87.5% | 63.7% | 24.3% | 7.7% | 2.2% | 0.2% (1) |
| `A2` | 97.0% | 91.5% | 87.3% | 70.7% | 35.3% | 10.8% | 2.5% | 0.3% (2) |

At **5M**, `v3_1L` (`34.0%` A5, `12.8%` A6) already matches plain v3.1 at **10M** (`34.3%` A5, `12.7%` A6, `jobs/v31/run/eval/curves/v3_1_10027008_dev200/summary.json`) — a ~2× gain in sample efficiency — and matches A2 across Antes 4–7.

**Per-copy habits (the decisive diagnostic — `eval_copy_habits.csv`, `probe_internals.py`, `probe_followup.py`):**

| Copy | A5 Boss | Shop Sells A4–6 (/visit) | Mid-Blind Sells (all) | 5-Joker `bestSell - Next` (greedy%) | Cash Probe `$8→$65` `Δ(RR-NR)` | Rerolls at `$60+` | Skips/Game (Tag `H`/3.18) | A5+ `xMult+Poly` / Editions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`v3_1L s1`** | 34.5% | **2 / 1,028 (0.002)** | 52 | **-6.68 (0.6%)** | +0.144 | 0.57 | 3.58 (3.15) | 0.58 / 1.15 |
| **`v3_1L s2`** | **44.0%** | **578 / 1,086 (0.532)** | 19 | **+1.21 (47.5%)** | **+0.792** | **1.07** | 2.54 (3.14) | **0.66** / 0.88 |
| **`v3_1L s3`** | **23.5%** | **2 / 877 (0.002)** | 71 | **-7.92 (0.6%)** | +0.128 | 0.44 | 3.25 (3.11) | 0.51 / 1.19 |
| `v3.1 s1` | 26.0% | 3 / 1,022 (0.003) | 137 | -7.00 (0.0%) | +0.042 | 0.45 | **0.00** (—) | 0.27 / 0.45 |
| `v3.1 s2` | 28.5% | 176 / 1,037 (0.170) | 62 | -2.75 (17.7%) | +0.132 | 0.40 | **0.00** (—) | 0.31 / 0.37 |
| `v3.1 s3` | 18.5% | 210 / 761 (0.276) | 195 | -1.73 (21.0%) | +0.143 | 1.17 | 3.15 (3.15) | 0.26 / 0.70 |
| `A2 s1` | 28.5% | 159 / 901 (0.176) | 26 | -1.23 (15.5%) | +0.993 | 0.44 | 3.77 (3.03) | 0.59 / 1.37 |
| `A2 s2` | 39.0% | 446 / 1,011 (0.441) | 14 | +1.21 (64.1%) | +1.287 | 1.14 | 3.28 (3.00) | 0.65 / 1.49 |
| `A2 s3` | 38.5% | 251 / 968 (0.259) | 81 | +0.04 (27.1%) | +0.869 | 2.02 | 2.83 (2.81) | 0.60 / 1.57 |

*Note on the cash counterfactual: it varies dollars in `global` only while leaving shop-row affordability flags unchanged, cleanly isolating whether `shop_head` reads `global` cash.*

### 3.3 Which v3.1 Failure Signs Are Gone, and Which Remain?

**Gone or clearly improved:**
1. **Zero-skip collapse (GONE):** Plain v3.1 had 2 of 3 copies at `0.00` skips/game at 5M (and `s2` stayed `0.00` to 30M). In `v3_1L`, all three copies skip at A2's pace (`3.58 / 2.54 / 3.25`), doubling Ante 5+ board editions (`0.88–1.19` vs `0.37–0.70`), doubling `xMult+Polychrome` jokers (`0.51–0.66` vs `0.26–0.31`, matching A2's `0.59–0.65`), and doubling AO1 reorders (`396` vs `195`).
2. **Latent runaway, 70%+ shop saturation, climbing KL, and entropy reversal (GONE):** Bounded latent, 2× active shop units, flat KL.
3. **Excessive mid-blind joker selling (IMPROVED 64%):** `52 / 19 / 71` total mid-blind sells vs plain v3.1's `137 / 62 / 195`, near A2's `26 / 14 / 81`.
4. **The Serpent & synergy jokers (STRONG):** Serpent clear rate rose from `24.0%` (`2.92` discards) to `43.3%` (`2.40` discards), matching A2 (`41.9%`, `2.42`). Synergy-joker discard discipline (`j_banner` `0.39` vs A2 `0.79`; `j_green_joker` `0.79` vs `1.06`; `j_mystic_summit` `1.96` vs `1.53`) remains stronger than A2's.

**Still remaining (critical risks for 15M–30M):**
1. **Shop-selling collapse in 2 of 3 copies (`s1` and `s3`) — WORSE than plain v3.1 at 5M:** Across *all* antes, `v3_1L s1` sold only **5 jokers in 2,071 shop visits** (`0.0024/v`) and `s3` only **3 in 1,916** (`0.0016/v`), doing almost all their selling mid-blind (`52` and `71`). Training logs show `actions/SellJoker` dropping steadily on `s3` (`1.30% → 1.03% → 0.70% → 0.42%` over 1–5M) and drifting down on `s1` (`1.15% → 0.88%`), while `s2` climbed to `3.20%`. In plain v3.1, `s1`'s 5M shop-sell collapse (`4/2,612`) never healed by 30M (`1/5,300` at A4–6, 13/1,000 wins). Meanwhile, **every A2 copy** sells in Ante 4–6 shops at 5M (`0.176 / 0.441 / 0.259`).
2. **Weak cash reading in the 2 collapsed copies (no direct shop skip connections):** Only `v3_1L s2` learned to read `global` cash (`+0.792`, `1.07` rerolls at `$60+`); `s1` (`+0.144`, `0.57`) and `s3` (`+0.128`, `0.44`) look like plain v3.1, whereas all three A2 copies already respond strongly (`+0.87` to `+1.29`). Joker-ranking accuracy at 5M is still early and noisy for all three recipes (`v3_1L` `60.9 / 60.9 / 67.2%`, `v3.1` `70.3 / 53.1 / 54.7%`, `A2` `60.9 / 54.7 / 70.3%`, `internals_counterfactuals.csv`).
3. **Unselective (blind) skipping & untouched trunk input crushing:** `v3_1L`'s skip-tag Shannon entropy is **3.15 / 3.14 / 3.11** out of `ln(24) = 3.18` max (edition tags only `23–29%`, top 3 tags `7% / 7% / 7%`), whereas A2 is already tag-selective at 5M (**3.03 / 3.00 / 2.81**, edition tags `31–42%`, Foil/Holo/Poly `12% / 11% / 9%`). `probe_followup.py` confirms why: the untouched input `LayerNorm(1446)` still inflates `preLN_std` to `0.958–1.366`, crushing `v3` skip tags to **0.4%** of blind-select first-layer energy (`joker`: 65.8%) and letting dummy `pack_card` rows take **44.0%** of pack-phase energy.
4. **Boss-specific hand play (`eval_boss_play.csv`):**
   - **The Needle cannot be judged at 5M:** Neither A2 nor `v3_1L` has learned Needle discarding yet at 5M (Ante 4+ discards: `v3_1L` **0.51** vs A2 **0.50**; clear rate `46.3%` vs `52.5%`; dying with unused discards `26/27` vs `26/28`). A2 acquires Needle discarding between 5M and 10M.
   - **The Eye and The Mouth already lag A2:** `v3_1L` clears **The Eye** at **66.2%** (A4+ **60.7%**, `12.9%` null hands) vs A2's **87.3%** (A4+ **82.6%**, `8.6%` null hands), and **The Mouth** at **68.5%** (A4+ **48.1%**, `29.9%` null hands) vs A2's **79.8%** (A4+ **66.1%**, `23.2%` null hands).

---

## 4. What Next: Options and Recommendation

Arm L passed the pre-registered 5M gate and proved the core diagnosis: **bounding the actor latent alone unlocks A2-pace ante growth and doubles v3.1's sample efficiency** — and the one copy that kept shop selling (`s2`) hit **44.0% Ante 5 Boss**, beating every A2 copy. At the same time, **2 of 3 copies (`s1`, `s3`) collapsed on shop selling and cash reading** — the exact failure mode **Arm S (`--v31-shop-direct`, currently training and due ~06:50–07:00 SGT)** was designed to fix.

| Option | MacBook Cost | What It Answers | Main Risk / Upside |
|---|---|---|---|
| **A. Wait ~3h for Arm S, then run `L + S` combined** (`--v31-latent-norm --v31-shop-direct`, 3 copies × 15M with 5M & 10M curves; bar ≥ 30/600 wins at 15M) | ~9.5h (~1 night; or 3.2h to 5M first) | Tests the two fixes that directly target `v3_1L`'s remaining flaws (shop-sell collapse, cash blindness, remaining 0.022 shop KL). Both flags already exist in `v31_policy.py`. | **Highest upside:** pairs L's bounded latent with S's direct shop skip connections. Costs ~3h more than resuming L alone (starts from 0M). Requires quick smoke + test of both flags together. |
| **B. Resume `v3_1L` from 5M → 15M** (`--resume ckpt/ppo_5005312_steps.zip --timesteps 15000000`, pre-registered bar ≥ 30/600 wins at 15M) | ~6.4h (<1 night; zero code changes, verified `V3_RESUME_VARYING` accepts `timesteps`) | Strict pre-registered follow-up for L alone. Tests whether `s2` reaches A2's 15M pace (10–17 wins/200) and whether `s1`/`s3` recover shop selling. | **High risk of a misleading miss:** `s1` and `s3` already sit at `-6.7 / -7.9` SellJoker margins. If they stay locked out of upgrading 5-joker boards (as plain v3.1 `s1` did), `v3_1L` could stall around ~15–25/600 wins even though `s2` is strong. |
| **C. Drop entity network now and put all nights on A2** | 0h on entity net | Keeps A2 (13.6% wins, 1.7× faster at ~740 steps/s) for 50M extension / Tarot fixes. | Premature under `hypothesis.md` — Arm L passed both 5M bars and `s2` beat every A2 copy at 5M. Only sensible if the owner decides speed beats entity-net ceiling. |

### Recommendation

1. **Wait for Arm S's 5M gate (~3 hours, zero cost)** before asking the owner to approve tonight's launch.
2. **If Arm S passes — OR if Arm S fixes shop selling/cash reading even while missing Bar 1/2 due to runaway latents — recommend Option A (`L + S` combined, gated at 15M with a 5M/10M curve check and ≥ 30/600 win bar at 15M).** Arm L's data predicts strong complementarity: L fixed the trunk/saturation/skip collapse (`s2` → 44% A5 Boss), while L's exact remaining failure (`s1`/`s3` shop-sell collapse + cash blindness + high shop KL) is what S addresses.
3. **If Arm S fails *and* still shows shop-sell collapse (so S adds nothing), take Option B (resume `v3_1L` to 15M, ~6.4h)** per `hypothesis.md`, scheduling a **10M curve evaluation during the run** (monitoring `s1`/`s3` shop sells and Needle discards). If `v3_1L` misses 30/600 wins at 15M, stop entity-net work and lock A2.

---

## Artifacts Produced in This Folder

- Scripts: `analyze_gate_and_logs.py`, `analyze_eval_600.py`, `probe_internals.py`, `probe_followup.py`
- Data tables: `gate_bar1_recomputed.csv`, `gate_bar2_recomputed.csv`, `training_bins_500k.csv`, `training_bins_250k.csv`, `eval_boss_by_ante.csv`, `eval_copy_habits.csv`, `eval_boss_play.csv`, `internals_trajectory.csv`, `internals_5m_seeds.csv`, `internals_phase_drift.csv`, `internals_adam_sensitivity.csv`, `internals_counterfactuals.csv`
