# Independent Evaluation of v3.1 Arm S (`v3_1S`, `--v31-shop-direct`) at 5M Steps

## 10-Line Summary
1. **Gate verdict — FAIL on both pre-registered bars** (`hypothesis.md`, recomputed from raw logs and `results.json`).
2. **Bar 1 (training ante, 4.5M–5.0M):** S reached **3.46 / 3.54 / 3.54** (mean **3.51**), **0 of 3 copies** >= 3.65 (bar: >= 2 of 3; A2 3.84, L 3.86, v3.1 3.45).
3. **Bar 2 (Ante 5 Boss cleared, 600 curve games):** S cleared **145/600 = 24.2%** (copies 18.0% / 26.5% / 28.0%; 95% CI 20.3%–28.3%), **5.8 pts below the 30% bar** (A2 35.3%, L 34.0%, v3.1 24.3%; 0 wins).
4. **Finding 1 — No bug; direct shop weights trained, but the unnormalized trunk latent drowned them out:** In `shop_head["ctx"]`, S's direct `global`/`joker`/`offer_pool` blocks matched A2's scale (`dyn_std` 0.25/0.50/0.24 vs A2 0.25/0.48/0.22), but S's unnormalized trunk latent blew up to `dyn_std` **2.91** (**4.0x A2's 0.72**), overpowering `global` by 11.6x.
5. **Finding 2 — Adding direct context without latent normalization worsened `tanh` saturation and left KL runaway:** S hit **80.4% `shop_head` saturation** at 5M (vs v3.1 69.8%, A2 68.3%, L 39.6%) and stayed at `approx_kl` **0.0284** (identical to v3.1's 0.0288; 2.1x A2's 0.0133).
6. **Finding 3 — Shop behaviour barely moved toward A2 and got more cash-hoarding/passive on boosters:** S partially lifted joker buys/visit (0.471 vs v3.1 0.401) and A5+ xMult boards (0.45 vs 0.28), but s1 still collapsed to **0.008 shop sells/visit**, S hoarded **$30 median cash** at Ante 4–6 shops (**17.1% >= $60**, s1 **25.0%**), cut `$60+` rerolls to **0.46/visit** (A2 1.02), and opened **32% fewer boosters** than v3.1 (3.91 vs 5.79/game).
7. **Other habits:** None of S's copies collapsed to 0 skips (2.21–2.54/game), and mid-blind selling fell from v3.1's 394 to 154, but skip tag choice stayed nearly random (`H = 3.16/3.18` max) and Ante 4–7 Needle/Mouth deaths remained high (70% / 58%).
8. **Trustworthiness:** Run and evaluation are clean (0 NaNs, 0 dead ends, 0 overflows, `ao_check PASS`, sha256 verified, AC power, no pauses). Result is trustworthy.
9. **Recommendation — Drop Arm S alone; do NOT continue `v3_1S` to 15M.** Its 5M trajectory is indistinguishable from plain v3.1 (-0.2 pts paired on Ante 5 Boss) and shows no mechanism for catching A2.
10. **Open note on L+S:** Because Arm L passed 5M (`3.86` ante, `34.0%` Boss 5) by fixing the latent blow-up (`39.6%` saturation) yet still hoards `$30` cash and has 2/3 copies near 0 shop sells, `shop_direct` could still be worth a *later* L+S test only if L proves itself at 15M—not before.

---

## Plain-Language Glossary (First-Use Terms)
- **Trunk & latent:** The shared middle layers of the network (`[256, 256]` in v3.1, `[128, 128]` in A2). Their output vector is the **latent**—the network's compressed summary of the game state fed into the decision heads.
- **Direct shop context (`shop_direct`):** Wiring raw shop-relevant inputs (`global` dollars/ante/boss, held `joker` and `consumable` rows, held-joker embeddings, and encoded `shop_item` offers) straight into `shop_head` alongside the latent, as A2 does (`scripts/v31_policy.py:268-283`).
- **`approx_kl` & `clip_fraction`:** `approx_kl` measures how far one PPO training update shifted the policy's action probabilities (small ~0.01 = steady steps; >0.025 = large, noisy jolts). `clip_fraction` is the share of decisions where PPO's 20% safety brake engaged.
- **`tanh` saturation:** The `tanh(z)` activation squashes numbers into `(-1, +1)`. When `|tanh(z)| > 0.95`, the neuron sits on the flat shelf where small input changes (like extra dollars or a better joker) barely change its output.
- **`LayerNorm`:** Rescales a vector to mean 0 and unit spread; Arm L adds one on the actor's latent output.
- **Explained variance (EV):** How accurately the critic predicts episode returns (`1.0` = perfect, `0.0` = guessing the mean).
- **Wilson / deal-clustered 95% CI:** Uncertainty intervals for win/clear rates. Because all 3 copies play the *same* 200 deals, a deal-clustered bootstrap resamples deals (not 600 independent games) so shared deal difficulty does not understate uncertainty.
- **Shannon entropy (`H`):** Spread of skip choices across the 24 Balatro tags (`0` = always one tag; `ln(24) = 3.18` = completely uniform/unselective).
- **Counterfactual probe:** Changing *one* input feature (e.g., cash `$8 -> $65` in `global`) on fixed real states and measuring how much the trained policy's logits change.

All scripts and CSVs generated for this report live in this folder (`01_gate_and_logs.py`, `02_behavior_analysis.py`, `03_model_internals.py`, `04_extra_checks.py`, and their `.csv` outputs).

---

## 1. Gate Verdict, Uncertainty, and Provenance

### 1.1 Pre-Registered 5M Gate (Recomputed from Raw Logs & `results.json`)
Source: `01_gate_and_logs.py` → `gate_recomputed.csv`, `paired_boss5.csv`, reading raw `jobs/v31t/run/logs/v3_1S_s{1,2,3}.*.log` (and A2/v3.1/L equivalents) via `parse_logs.series`, and raw `eval/*/results.json` (not copied from `gate_5m_v3_1S.txt` or `summary.json`; all recomputed numbers matched `gate_5m_v3_1S.txt` to reported precision).

| Arm | Copy | Train Ante (4.5–5.0M) ± update SD | 4.75–5.0M / 4.0–5.0M | `approx_kl` (4.5–5.0M) | `clip_frac` | Boss 5 Cleared (Wilson / clustered 95% CI) | Top Boss Ante | Wins | Gate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **A2** | s1 / s2 / s3 | 3.75 / 3.89 / 3.87 | 3.75–3.87 / 3.70–3.91 | 0.0127 / 0.0136 / 0.0137 | 0.093–0.100 | 28.5% / 39.0% / 38.5% | 3.82 / 4.01 / 4.04 | 0 / 2 / 0 | |
| | **Pooled** | **3.84 ± 0.07** (3/3 >= 3.65) | — | **0.0133** | **0.097** | **212/600 = 35.3%** [30.7%, 40.0%] | **3.955** | **2** | **PASS** |
| **v3.1** | s1 / s2 / s3 | 3.46 / 3.47 / 3.42 | 3.48–3.52 / 3.41–3.46 | 0.0294 / 0.0262 / 0.0306 | 0.136–0.146 | 26.0% / 28.5% / 18.5% | 3.84 / 3.92 / 3.55 | 0 / 1 / 0 | |
| | **Pooled** | **3.45 ± 0.03** (0/3 >= 3.65) | — | **0.0288** | **0.140** | **146/600 = 24.3%** [20.3%, 28.5%] | **3.768** | **1** | **FAIL** |
| **L** | s1 / s2 / s3 | 3.82 / 3.95 / 3.81 | 3.84–3.91 / 3.73–3.99 | 0.0221 / 0.0215 / 0.0235 | 0.110–0.115 | 34.5% / 44.0% / 23.5% | 4.12 / 4.25 / 3.73 | 0 / 1 / 0 | |
| | **Pooled** | **3.86 ± 0.08** (3/3 >= 3.65) | — | **0.0223** | **0.113** | **204/600 = 34.0%** [29.8%, 38.3%] | **4.038** | **1** | **PASS** |
| **S** | s1 | 3.459 ± 0.099 (61 upd) | 3.449 / 3.462 | 0.0271 | 0.147 | 36/200 = 18.0% [13.3%, 23.9%] | 3.510 | 0 | |
| **S** | s2 | 3.540 ± 0.116 (61 upd) | 3.529 / 3.571 | 0.0290 | 0.140 | 53/200 = 26.5% [20.9%, 33.0%] | 3.840 | 0 | |
| **S** | s3 | 3.541 ± 0.107 (61 upd) | 3.545 / 3.531 | 0.0291 | 0.142 | 56/200 = 28.0% [22.2%, 34.6%] | 3.815 | 0 | |
| **S** | **Pooled** | **3.51 ± 0.05** (**0/3 >= 3.65**) | — | **0.0284** | **0.143** | **145/600 = 24.2%** [20.3%, 28.3%] | **3.722** | **0** | **FAIL** |

- **How far from the bars, and how sure?**
  - **Bar 1 (>= 3.65 in >= 2/3 copies): Clear FAIL.** Every S copy sits **0.11 to 0.19 antes below 3.65** (`3.46, 3.54, 3.54`). With 61 logged updates per copy and per-update SD ~0.10–0.12 (standard error of the window mean ~0.014, even with serial autocorrelation ~0.03), the gap is not window noise: checking narrower (`4.75–5.0M`: `3.45 / 3.53 / 3.55`) and wider (`4.0–5.0M`: `3.46 / 3.57 / 3.53`) windows gives the exact same result (0/3 pass). Copy-to-copy spread is tight (`SD = 0.047`).
  - **Bar 2 (>= 30.0% Ante 5 Boss pooled): Clear FAIL.** Pooled rate is **24.17%** (**-5.83 pts** below 30%). Even the upper edge of the deal-clustered 95% CI (**28.33%**) stays below 30%, and *none* of the three individual copies cleared 30% (`18.0% / 26.5% / 28.0%`, copy SD `5.4 pts`).
  - **Paired deal comparisons on Ante 5 Boss** (600 matched copy-deal pairs, `paired_boss5.csv`):
    - **S vs plain v3.1:** **-0.17 pts** (95% CI `[-4.50, +4.00]`; 58 both, 87 only-S, 88 only-v3.1) — statistically indistinguishable from plain v3.1.
    - **S vs A2:** **-11.17 pts** (95% CI `[-16.00, -6.33]`; 68 only-S vs 135 only-A2). Every twin lost significantly: s1 `-10.5 pts` (p=0.010), s2 `-12.5 pts` (p=0.005), s3 `-10.5 pts` (p=0.015).
    - **S vs Arm L:** **-9.83 pts** (95% CI `[-14.00, -5.67]`; 64 only-S vs 123 only-L; s1 `-16.5 pts` p=2.7e-5, s2 `-17.5 pts` p=1.1e-5, s3 `+4.5 pts` p=0.31).

### 1.2 Provenance, Health, and Trustworthiness Check
Everything in Arm S's setup, execution, and evaluation verified cleanly (`01_gate_and_logs.py`, `jobs/v31t/run/logs/supervisor.log`, `heartbeats.tsv`, `rss_samples.tsv`, `runs/jackdaw_0.2.3/v3_1S_s{1,2,3}/manifest.json`, `eval/v3_1S_5M_dev200/v3_eval.json`):
- **Flags & code match:** All 3 S manifests record `policy="v31"`, `hand_cap=32`, `v31_shop_direct=True`, `latent_norm=False`, `timesteps=5000000`, `schedule_steps=30000000`, `seed=1/2/3`, matching first deals (`TRAIN{1,2,3}x0_0`), clean git commit `e7d009e4`, `native_dirty=False`, identical native module sha256 `49fed63f...`.
- **Execution health:** Ran uninterrupted 03:27–06:32 SGT on 17 Dec on AC power (`batt=79–80%`, median `464` steps/s, min `300`, max `505`; peak RSS `3,679–3,722 MB` across copies). Zero NaNs/Infs, zero tracebacks, zero `ref_overflow`/`subsampled`/`dead_ends`/`hand_ref_overflow`.
- **Evaluation integrity:** All 3 `final.zip` and `manifest.json` sha256 hashes match `eval/v3_1S_5M_dev200/v3_eval.json` exactly. Across all 600 curve games: 0 dead ends, 0 truncations, 0 forced exits, 0 masked actions, 0 `hand_ref_overflow`, max hand length 15 (784 decisions > 8 cards, 0 > 32), `ao_check PASS` (`6,157` firings, `263` reorder events).
- **Confound note:** Like A2 and v3.1, three copies at 5M give directional evidence on training seeds; 5M wins (0–2 of 600) are noise and cannot judge final win rate (`hypothesis.md:51`). Neither alters the gate verdict.

---

## 2. Did `--v31-shop-direct` Do What It Was Meant To?

**Short answer: Only partially on joker buying, and NO on cash use, selling stability, rerolling, or overall shop strength.** Worse, mechanistic probes show **why**: adding direct shop context *without* normalizing the actor latent actually **increased `shop_head` saturation from 69.8% to 80.4%** at 5M, leaving the direct cash signal drowned out by the exploding trunk latent.

### 2.1 Measured Shop & Economy Behaviour per Copy (5M, 200 Deals per Copy)
Source: `02_behavior_analysis.py` → `shop_behavior_per_copy.csv`, `rerolls_by_cash.csv`; `04_extra_checks.py` → `shop_spending_5m.csv`. Shop sells count **strictly `phase == "shop"`** (`SellJoker`), separated from `pack_opening` and mid-blind (`selecting_hand`) sells.

| Arm / Copy | Visits (A4–6) | Shop Sells / visit (all / **A4–6**) | Pack / Mid-blind Sells | A4–6 Entry Cash med / mean / **>=$60** | Rerolls / visit (all / **A4–6**) | A4–6 Rerolls at **$60+** | Joker Buys / visit (all / **A4–6**) | Boosters / game | Buy&Use Planet / Tarot | A5+ xMult / Editions / AO1 chg |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A2 s1** | 1849 (901) | 0.109 / **0.160** | 20 / 26 | $22 / $27.9 / **9.9%** | 0.334 / **0.225** | 0.44 | 0.471 / **0.263** | 6.15 | 1.51 / 0.55 | 0.59 / 225 / 118 |
| **A2 s2** | 2068 (1011) | 0.305 / **0.429** | 21 / 14 | $15 / $24.2 / **8.9%** | 0.487 / **0.546** | 1.14 | 0.601 / **0.486** | 3.69 | 1.86 / 0.65 | 0.65 / 248 / 171 |
| **A2 s3** | 2168 (968) | 0.191 / **0.251** | 11 / 81 | $12 / $17.8 / **4.2%** | 0.579 / **0.678** | 2.02 | 0.540 / **0.352** | 5.42 | 2.21 / 0.51 | 0.60 / 257 / 161 |
| **A2 Pool** | 6085 (2880) | **0.205 / 0.285** | 52 / 121 | **$15 / $23.2 / 7.6%** | **0.473 / 0.490** | **1.02** | **0.540 / 0.371** | **5.09** | **1.86 / 0.57** | **0.61 / 730 / 450** |
| **v3.1 s1** | 2612 (1022) | 0.0004 / **0.001** | 3 / 137 | $16 / $23.6 / **7.2%** | 0.237 / **0.339** | 0.45 | 0.294 / **0.096** | 7.49 | 2.08 / 0.49 | 0.27 / 72 / 38 |
| **v3.1 s2** | 2663 (1037) | 0.105 / **0.146** | 40 / 62 | $30 / $35.9 / **19.3%** | 0.307 / **0.394** | 0.40 | 0.391 / **0.227** | 5.13 | 2.24 / 0.30 | 0.31 / 59 / 75 |
| **v3.1 s3** | 1811 (761) | 0.208 / **0.265** | 11 / 195 | $14 / $21.7 / **6.0%** | 0.403 / **0.562** | 1.17 | 0.571 / **0.407** | 4.75 | 1.65 / 0.38 | 0.26 / 105 / 82 |
| **v3.1 Pool** | 7086 (2820) | **0.093 / 0.126** | 54 / 394 | **$19 / $27.6 / 11.3%** | **0.306 / 0.420** | **0.52** | **0.401 / 0.228** | **5.79** | **1.99 / 0.39** | **0.28 / 236 / 195** |
| **L s1** | 2071 (1028) | 0.002 / **0.002** | 0 / 52 | $29 / $34.1 / **16.3%** | 0.277 / **0.375** | 0.57 | 0.363 / **0.147** | 6.39 | 1.68 / 0.39 | 0.58 / 194 / 110 |
| **L s2** | 2360 (1086) | 0.428 / **0.530** | 2 / 19 | $32 / $35.9 / **16.2%** | 0.436 / **0.575** | 1.07 | 0.674 / **0.604** | 5.38 | 2.28 / 0.74 | 0.66 / 152 / 200 |
| **L s3** | 1916 (877) | 0.001 / **0.001** | 1 / 71 | $30 / $34.8 / **15.7%** | 0.210 / **0.285** | 0.44 | 0.365 / **0.123** | 5.04 | 1.53 / 0.44 | 0.51 / 193 / 86 |
| **L Pool** | 6347 (2991) | **0.160 / 0.194** | 3 / 142 | **$30 / $34.9 / 16.1%** | **0.316 / 0.421** | **0.72** | **0.479 / 0.306** | **5.60** | **1.83 / 0.52** | **0.58 / 539 / 396** |
| **S s1** | 1906 (807) | 0.008 / **0.017** | 9 / 57 | $40 / $42.5 / **25.0%** | 0.290 / **0.403** | 0.38 | 0.381 / **0.140** | 3.18 | 1.21 / 0.24 | 0.47 / 123 / 71 |
| **S s2** | 2112 (898) | 0.163 / **0.227** | 22 / 21 | $27 / $33.8 / **15.9%** | 0.343 / **0.400** | 0.40 | 0.491 / **0.311** | 3.85 | 1.45 / 0.45 | 0.52 / 127 / 103 |
| **S s3** | 2139 (940) | 0.210 / **0.286** | 36 / 76 | $22 / $29.3 / **11.4%** | 0.367 / **0.483** | 0.69 | 0.530 / **0.376** | 4.70 | 1.50 / 0.31 | 0.38 / 87 / 89 |
| **S Pool** | 6157 (2645) | **0.131 / 0.184** | 67 / 154 | **$30 / $34.9 / 17.1%** | **0.335 / 0.430** | **0.46** | **0.471 / 0.282** | **3.91** | **1.38 / 0.33** | **0.45 / 337 / 263** |

Key takeaways from the shop measurements:
1. **Shop selling (shop phase only) did NOT prevent copy collapse:** S lifted pooled shop sells/visit modestly over plain v3.1 (`0.131` vs `0.093`; A4–6 `0.184` vs `0.126`, still well below A2's `0.205` / `0.285`), and reduced mid-blind selling from v3.1's `394` to `154` (near A2's `121`). **However, S s1 still collapsed to near-zero shop selling** (`16` sells in `1,906` visits = `0.008/visit`; `0.020` per full-slot A4–6 exit vs A2's `0.184–0.570`), while still selling `57` jokers mid-blind—and s1 had the worst Ante 5 Boss rate (`18.0%`). (Notably, Arm L also has two non-selling copies at 5M, `s1`/`s3`, yet still passed the gate.)
2. **S hoards MORE cash than plain v3.1 and fails to scale rerolls with cash:** At Ante 4–6 shops, S enters with median **`$30`** (`$40 / $27 / $22`) and **`17.1%`** of visits at `$60+` (**`25.0%`** in s1), compared to A2's **`$15`** median (`7.6%` >= `$60`) and plain v3.1's `$19` (`11.3%`). Across cash brackets (`<$15 → $15–29 → $30–44 → $45–59 → $60+`, `rerolls_by_cash.csv`), A2 scales rerolls monotonically **`0.28 → 0.52 → 0.75 → 0.80 → 1.02`** and L scales **`0.19 → 0.29 → 0.51 → 0.60 → 0.72`**, whereas **S plateaus at `$30–44` and actually DROPS at `$60+` in every copy** (`0.27 → 0.41 → 0.56 → 0.55 → 0.46`; s1 `0.56→0.38`, s2 `0.53→0.40`, s3 `0.80→0.69`).
3. **S buys more jokers than v3.1, but sharply under-buys boosters, planets, and tarots:** S moved halfway from v3.1 to A2 on joker buys/visit (`0.471` vs v3.1 `0.401`, A2 `0.540`), pack joker picks/visit (`0.142` vs A2 `0.142`, v3.1 `0.115`), A5+ xMult/Polychrome jokers (`0.45` vs v3.1 `0.28`, A2 `0.61`, L `0.58`), editions (`337` vs v3.1 `236`, A2 `730`, L `539`), and AO1 reorders (`263` vs v3.1 `195`, A2 `450`, L `396`). Top bought jokers are standard early flat-scoring jokers across all 4 arms (`j_abstract`, `j_gros_michel`, `j_banner`, `j_raised_fist`, `j_misprint`; xMult buy share `5.2%–7.6%`). **Yet S cut boosters opened per game to `3.91`** (-32% vs v3.1 `5.79`, -30% vs L `5.60`, -23% vs A2 `5.09`), cut `BuyAndUse` Planets to **`1.38/game`** (-30% vs v3.1 `1.99`, -26% vs A2 `1.86`), and had the lowest logged A4–6 shop spend/visit (**`$5.47`** vs v3.1 `$6.25`, L `$6.81`, A2 `$7.05`; note `BuyAndUse` events leave `cost` blank in `results.json`, and S is lowest on `BuyAndUse` too). That passive booster/planet skipping directly fuels its cash hoarding and thin Ante 4–5 scoring.

### 2.2 Mechanistic Diagnosis: Why `shop_direct` Failed Inside the Network
Source: `03_model_internals.py` → `internals_5m.csv`, `shop_ctx_decomp_5m.csv`; `04_extra_checks.py` → `ctx_dynamic_vs_static_5m.csv`. All 12 5M checkpoints evaluated on the exact same 200 real shop states, 200 hand states, and 150 blind-select states (hand length <= 8).

| Arm (3-copy range / mean) | Shop `lat_rms` (raw → eff) | `shop_ctx` std (`inp` std) | `shop_head` sat (>0.95) | `hand_head` sat (>0.95) | Cash `$8→$65` `Δ(RR-NR)` | Greedy Reroll `$8→$65` | Skip Poly−Juggle `Δ` |
|---|---:|---:|---:|---:|---:|---:|---:|
| **A2** | 1.31–1.53 (1.42) | 3.34–3.60 (0.56) | **68.3%** | **46.8%** | **+1.35** (+1.26/+1.52/+1.27) | **13.1% → 29.8%** | **+10.72** (0.4% vs 54.7%) |
| **v3.1** | 2.32–2.41 (2.37) | 3.98–4.18 (0.71) | **69.8%** | **75.2%** | **+0.17** (+0.04/+0.19/+0.28) | **10.4% → 12.0%** | **+0.76** (8.4% vs 16.9%) |
| **L** | 1.37–1.40 → **1.10** | **1.66–2.16** (0.69) | **39.6%** | **62.3%** | **+0.40** (+0.22/+0.87/+0.10) | **5.8% → 8.4%** | **+2.15** (24.2% vs 40.7%) |
| **S** | **2.54–2.76 (2.67)** | **5.49–6.62** (0.68) | **80.4%** (77–85%) | **72.2%** | **+0.32** (+0.12/+0.57/+0.26) | **13.1% → 15.8%** | **+1.35** (15.6% vs 25.8%) |

Decomposing `shop_head["ctx"]` into **state-to-state variation (`dyn_std`)** vs **constant mean offset (`stat_rms`)** across the 200 shop states (`ctx_dynamic_vs_static_5m.csv`) exposes the exact mechanism:

| `shop_head["ctx"]` block | A2 `dyn_std` / `stat_rms` (mean of 3) | Arm S `dyn_std` / `stat_rms` (mean of 3) | S / A2 (`dyn_std`) |
|---|---:|---:|---:|
| **`latent`** (from actor trunk) | **0.72** / 0.97 | **2.91** (2.75–3.09) / **2.93** | **4.0x** |
| **`global`** (dollars, ante, slots, boss) | **0.25** / 2.00 | **0.25** (0.24–0.26) / **2.16** | **1.0x** |
| — dollar cols `[12, 229, 233]` alone | **0.105** (col norm 0.399) | **0.107** (col norm 0.376) | **1.0x** |
| **`joker`** (8 held rows) | **0.48** / 0.62 | **0.50** / 0.60 | **1.0x** |
| **`held_emb`** (key_emb sum; dim 8 vs 32) | **0.28** / 0.18 | **0.56** / 0.32 | **2.0x** |
| **`offer_pool`** (`shop_offer`, W norm 2.55 vs 2.64) | **0.22** / 0.31 | **0.24** / 0.21 | **1.1x** |

1. **The direct context weights trained cleanly—there is no implementation bug.** Every added block in Arm S (`global`, dollar columns `[12, 229, 233]`, `joker`, `offer_pool`, `shop_offer`) reached weight norms and state-to-state projection scales matching A2's almost 1:1.
2. **The unnormalized trunk latent overpowered the direct context and hyper-saturated `shop_head`.** In A2, `latent` (`dyn_std 0.72`) stays balanced against `joker` (`0.48`) and `global` (`0.25`). In Arm S, the unnormalized `[256, 256]` actor latent grew even larger than plain v3.1 (`lat_rms 2.67` vs `2.37`), giving `latent` a state-to-state `dyn_std` of **`2.91`** (**4.0x A2's**)—**11.6x larger in amplitude (~135x in variance) than `global` (`0.25`)**. Adding `global`'s static/dynamic energy (`stat 2.16`) on top of that huge `latent` (`stat 2.93, dyn 2.91`) pushed total `shop_ctx` std from plain v3.1's `4.1` up to **`5.5–6.6`**, slamming **80.4% of `shop_head`'s 64 `tanh` units into saturation by 5M** (a level plain v3.1 did not reach until ~10M, and double Arm L's `39.6%`).
3. **Result:** Despite having raw dollars wired directly into `shop_head`, changing `$8 → $65` in `global` moves S's `Reroll - NextRound` logit by only **`+0.32`** (`+2.7` pts greedy Reroll)—**4.2x weaker than A2 (`+1.35`, `+16.7` pts)** and slightly *weaker* than Arm L (`+0.40`, which has no direct `global` link!). Meanwhile, on the strong-vs-weak joker KEY swap (`internals_5m.csv`), *none* of the four arms yet prefers late scaling xMult jokers over early flat +Mult jokers at 5M (all four have `jGap <= 0` and pairwise accuracy 27%–53%), so joker valuation cannot distinguish the arms at 5M.

---

## 3. Learning Pace, Curve Games, and v3.1 Failure Signs

### 3.1 Training Trajectory over 0–5M (0.5M Windows, 3-Copy Means)
Source: `01_gate_and_logs.py` → `training_curve_500k.csv`.

| Window | A2 Ante (KL) | v3.1 Ante (KL) | L Ante (KL) | **S Ante (KL)** | Notes |
|---|---:|---:|---:|---:|---|
| 0.0–0.5M | 1.56 (0.0151) | 1.37 (0.0085) | 1.40 (0.0088) | **1.37 (0.0087)** | Same slow zero-init `hand_head` start |
| 0.5–1.0M | 2.58 (0.0144) | 2.54 (0.0153) | 2.56 (0.0160) | **2.60 (0.0150)** | Catches A2 cleanly |
| 1.0–1.5M | 2.86 (0.0133) | 3.03 (0.0192) | 3.03 (0.0184) | **3.06 (0.0182)** | All v3.1 variants lead A2 |
| 1.5–2.0M | 3.04 (0.0133) | 3.29 (0.0217) | 3.27 (0.0199) | **3.26 (0.0205)** | Peak v3.1 lead over A2 |
| 2.0–2.5M | 3.31 (0.0130) | 3.32 (0.0234) | 3.45 (0.0213) | **3.27 (0.0226)** | **Split begins:** L climbs, S stalls with v3.1 |
| 2.5–3.0M | 3.42 (0.0133) | 3.34 (0.0244) | 3.53 (0.0222) | **3.34 (0.0246)** | A2 & L pull away; S tracks v3.1 |
| 3.0–3.5M | 3.52 (0.0133) | 3.38 (0.0260) | 3.67 (0.0226) | **3.39 (0.0255)** | S KL climbs past 0.025 |
| 3.5–4.0M | 3.72 (0.0133) | 3.48 (0.0276) | 3.69 (0.0227) | **3.47 (0.0263)** | Gap to A2/L widens to ~0.23 |
| 4.0–4.5M | 3.80 (0.0132) | 3.41 (0.0295) | 3.78 (0.0225) | **3.53 (0.0283)** | S briefly +0.12 over v3.1 |
| 4.5–5.0M | 3.84 (0.0133) | 3.45 (0.0288) | 3.86 (0.0223) | **3.51 (0.0284)** | **S plateaus** (+0.06 vs v3.1, -0.32 vs A2, -0.35 vs L) |

Other 4.5–5.0M training metrics (`gate_recomputed.csv`): S has the **highest (noisiest) policy entropy** (`-2.019` vs v3.1 `-1.988`, A2 `-1.952`, L `-1.836`), matching plain v3.1's post-2M entropy reversal, while critic EV stays healthy (`0.767` vs A2 `0.773`, v3.1 `0.773`, L `0.784`).

### 3.2 600 Curve Games: Boss Clears by Ante, Skips, and Hand Play
Sources: `curve_boss_clears.csv`, `skip_behavior_per_copy.csv`, `boss_and_hand_per_copy.csv`.

- **Boss clears by Ante (A1–A8, pooled 600 games):**
  - **A2:** `97.0% / 91.5% / 87.3% / 70.7% / 35.3% / 10.8% / 2.5% / 0.3%` (`topBoss = 3.955`)
  - **L:**  `98.3% / 92.5% / 88.8% / 73.0% / 34.0% / 12.8% / 4.2% / 0.2%` (`topBoss = 4.038`)
  - **v3.1:** `97.7% / 93.7% / 87.5% / 63.7% / 24.3% / 7.7% / 2.2% / 0.2%` (`topBoss = 3.768`)
  - **S:**  `97.7% / 92.5% / 88.2% / 62.5% / 24.2% / 6.0% / 1.2% / 0.0%` (`topBoss = 3.722`)
  - S matches A2/L through Ante 3, then drops sharply at **Ante 4** (loss rate per Boss played **`25%`** vs A2/L **`15%`** and v3.1 `22%`), Ante 5 (`47%` vs A2 `39%`, L `42%`), and Ante 6 (`62%` vs L `48%`, A2 `59%`).
- **Skip behaviour per copy (`skip_behavior_per_copy.csv`):**
  - **A2:** `3.77 / 3.28 / 2.83` skips/game (pooled `3.29`, 0-skip games `2%–9%`), **already selective** (`tagH = 3.03 / 3.00 / 2.81`, edition tags **`31.5%`** vs weak tags `11.2%`, counterfactual `skipΔ = +10.72`).
  - **v3.1 (5M):** `0.00 / 0.00 / 3.15` (both s1 and s2 collapsed to 0 skips at 5M; s3 unselective `tagH = 3.15`).
  - **L:** `3.58 / 2.54 / 3.25` (pooled `3.12`), unselective (`tagH = 3.14`, edition tags `20.7%` vs weak `18.6%`).
  - **S:** `2.54 / 2.54 / 2.21` (pooled `2.43`, 0-skip games `21.5%–24.5%`), **nearly uniform across all 24 tags** (`tagH = 3.15 / 3.14 / 3.15`, pooled `3.16 / 3.18` max; edition tags **`17.2%`** vs weak tags **`17.9%`**; late A5–8 skip rate `4.0% / 11.1% / 5.6%`). Because `shop_direct` does not touch `action_net` or `V31Extractor`'s `LayerNorm(1446)` that crushes `v3` skip-tag bits, S has no reason to learn selective skipping.
- **Hand play & Boss-specific play (`boss_and_hand_per_copy.csv`):**
  - **0-joker Ante 1 play:** A1 Small clear is `99.0%–100.0%` across all S copies (matching A2/v3.1/L); A1 Big is slightly noisier (`84.6% / 100.0% / 88.9%`, small `n`, vs A2 `95.8%–100%`). S retains v3.1's **Two Pair opening habit** on A1 Small (`27.5% / 29.0% / 34.0%` Two Pair vs A2's `14.3%–16.4%`) and strong joker-synergy discipline (`j_banner` cuts discards `1.42 → 0.56`; `j_mystic_summit` raises discards to `2.15`).
  - **The Needle & killer Bosses (Antes 4–7):** At 5M, *none* of the four arms has yet developed A2's 30M Needle discard discipline (`1.34`): A2 averages `0.51` discards before Needle at A4–6 (`n=39`), v3.1 `0.75` (`n=36`), L `0.57` (`n=37`), and S `1.24` (`n=38` — reflecting higher general discarding: `actions/Discard = 0.220` vs A2 `0.204`, L `0.190`). Yet **S has the highest Needle death rate in Antes 4–7 (`28/40 = 70%` vs A2 `48%`, L `54%`, v3.1 `59%`)**, still dying with unused discards in `87% / 100% / 100%` of Needle deaths (mean `2.6–3.8` left), and the highest **The Mouth** death rate (`28/48 = 58%` vs A2 `34%`, v3.1 `45%`, L `52%`). The Serpent is slightly better than plain v3.1 (`10/20 = 50%` vs `19/25 = 76%`, small `n`).

### 3.3 Which v3.1 Failure Signs Are Gone vs Remain in Arm S?

| v3.1 failure sign | Status in Arm S at 5M | Measured evidence |
|---|---|---|
| Runaway actor latent & 2–3x `approx_kl` / `clip_frac` | **Remains (slightly worse latent)** | `lat_rms 2.67` (v3.1 `2.37`); `approx_kl 0.0284` (v3.1 `0.0288`), `clip 0.143` |
| `shop_head` `tanh` saturation | **Worse** | **80.4%** at 5M (vs v3.1 `69.8%`, A2 `68.3%`, L `39.6%`) |
| Training ante stalls after 2M | **Remains** | `3.26` at 1.5–2M → `3.51` at 4.5–5M (A2 `3.84`, L `3.86`) |
| Weak Ante 4–5 Boss scaling | **Remains** | Boss 5 `24.2%` (v3.1 `24.3%`, A2 `35.3%`, L `34.0%`); A4 Boss loss `25%` |
| Weak cash response / `$60+` rerolling | **Remains (worse hoarding)** | A4–6 median `$30` (`17.1% >= $60`); `$60+` rerolls `0.46` (A2 `1.02`); `cashΔ +0.32` |
| Copy collapsing to ~0 shop sells (`s1`) | **Remains** | S s1 `0.008` shop sells/visit (`16/1906`; A4–6 `0.017`) |
| Heavy mid-blind joker selling | **Improved** | `154` mid-blind sells across 600 games (down from v3.1 `394`; A2 `121`) |
| Joker buying & xMult/edition count | **Partially improved** | jBuy/v `0.471` (v3.1 `0.401`), A5+ xMult `0.45` (v3.1 `0.28`), AO1 `263` (`195`) |
| Booster & Planet spending | **Worse (new weakness)** | Boosters `3.91/g` (v3.1 `5.79`), Planets `1.38/g` (v3.1 `1.99`), A4–6 spend `$5.47` |
| 0-skip collapse (`s1`/`s2` at 5M) | **Gone, but unselective** | All 3 copies skip `2.21–2.54/g`, but `tagH = 3.16/3.18` (random tags) |
| Boss-specific deaths (Needle, Mouth) | **Remains** | A4–7 Needle death `70%` (unused discards in `87–100%`), Mouth `58%` |

---

## 4. Options and Recommendation for the Owner

### Decision Options
1. **Drop Arm S alone (do not continue `v3_1S` to 15M) — Recommended.**
   - **Why:** Arm S failed both pre-registered bars by wide margins (`0/3` copies >= 3.65; `24.2%` vs `30%` bar, 95% CI upper bound `28.3%`), matched plain v3.1's flat 2M–5M plateau (`-0.17` pts paired on Ante 5 Boss), kept v3.1's `0.0284` KL churn, and actually made `shop_head` saturation *worse* (`80.4%`). Continuing S alone to 15M (~2/3 of a night) has no mechanistic basis to reach the 15M bar (30/600 wins; plain v3.1 reached 9).
2. **Continue Arm S to 15M anyway — Not recommended.**
   - Violates the pre-registered stop rule (`hypothesis.md:45`), risks a night of MacBook compute on a policy whose `shop_head` is already 80% saturated at 5M, and offers no advantage over Arm L (which passed cleanly at `3.86` ante / `34.0%` Boss 5).
3. **Hold `shop_direct` as a *conditional future* L+S test only after Arm L's 15M result — Optional follow-up, do not run now.**
   - **Important mechanistic nuance (inferred, untested):** Arm S did *not* disprove the value of direct shop context when paired with a bounded latent—it proved that direct shop context *cannot work* while the unnormalized latent dominates `shop_head["ctx"]` (`dyn_std 2.91` vs `global 0.25`) and saturates 80% of units. Notably, Arm L fixed latent growth (`eff_rms 1.10`, `shop_sat 39.6%`) and passed 5M, yet at 5M Arm L *still* hoards `$30` cash (`16.1% >= $60`), has two copies near zero shop sells (`s1 0.002`, `s3 0.001`), and shows weak cash counterfactual response (`+0.40` vs A2 `+1.35`). Therefore, **if** the owner chooses to continue Arm L to 15M and L either clears or comes close to the 30/600 win bar while still showing shop/cash lag, combining `latent_norm + shop_direct` (L+S) becomes a well-motivated next test. Do **not** spend compute on L+S before seeing L at 15M (and weighing it against A2's own roadmap).

### Plain Summary of What This Experiment Taught Us
The two 5M arms together cleanly split the deep dive's two main suspects:
- **Latent growth (tested by L) was the primary 2M–5M blocker:** normalizing the actor latent alone restored A2's 5M learning pace (`3.86` ante, `34.0%` Ante 5 Boss) and cut `shop_head` saturation in half (`39.6%`).
- **Missing direct shop context alone (tested by S) was NOT sufficient:** without latent normalization, the growing latent overwhelmed the newly added direct inputs and made saturation worse. Dropping S alone and focusing entity-network decisions on Arm L (against A2) is the clean, pre-registered next step.
