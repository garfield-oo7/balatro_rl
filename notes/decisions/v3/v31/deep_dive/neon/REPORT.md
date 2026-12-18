# Independent Deep Dive: Why v3.1 Failed Against Ablation A2 (2.7% vs 13.6% Wins)

*Prepared independently by Gemini 4 Neon (16 Dec 2026) for the review council. Read-only on `jobs/`; all probes and tables live in this folder (`notes/decisions/v3/v31/deep_dive/neon/`).*

**Labels used on every claim:**
- **(measured)**: directly computed from the logs, `results.json`, curve summaries, code, or checkpoint forward/backward probes in this folder.
- **(inferred)**: logical conclusion drawn directly from measured numbers.
- **(guess)**: plausible mechanism or forecast not directly tested by a new training run.

---

## Executive Summary (Plain Language)

**v3.1 did not fail at playing poker hands — it failed at the shop, the economy, and skipping blinds.** In fact, v3.1 plays Ante 1 hands as well as A2 and obeys hand-play joker synergies (`Banner`, `Green Joker`, `Mystic Summit`) *better* than A2 (measured). The collapse from **408 wins (13.6%)** to **80 wins (2.7%)** happened because v3.1's actor trunk and heads created a three-part architectural and optimization breakdown in the shop and blind-select phases (measured, inferred):

1. **Runaway trunk activations + 90% `tanh` saturation + 3.5× oversized PPO updates → massive shop churn (Primary Cause).**
   v3.1 doubled its trunk from `[128, 128]` to `[256, 256]` with unbounded `SiLU` activations and **no `LayerNorm` on its output**, while keeping A2's learning rate (`3e-4 → 3e-5`). Over training, v3.1's actor latent vector (`latent_pi`) blew up **5.5× larger** than A2's (`RMS 5.35` vs `0.99` in shop) (measured). Because `shop_head` computes `tanh(inp(action_row) + ctx(latent_pi))`, `ctx(latent_pi)` ballooned to **std `12.3–15.8`** — **15×–20× larger** than the action row `inp` (`std 0.7–0.9`) — slamming **90%–92%** of `shop_head`'s hidden neurons (and **87%–90%** of `hand_head`'s) hard into `tanh` saturation (`|h| > 0.95`, vs A2's `69%–77%` in shop and `35%–38%` in hand) (measured). At the same time, v3.1's PPO step size (`approx_kl`) surged to **3.1×–3.7× A2's** (`0.032–0.034` vs `0.009–0.011`) from 2M to 30M steps, driven largely by the `[256, 256]` trunk moving the shop and pack policies **4× harder per update** (`shopKL 0.0514` vs A2 `0.0116` at 10M) (measured). Instead of building a better shop strategy, v3.1 **churned back and forth** (spending more total shop KL from 5M→30M for **half** of A2's directional progress in every seed) (measured).
2. **Removed direct skip connections into `shop_head` → cash blindness and broken board upgrading (Co-Primary Cause).**
   A2's `shop_head` (`V3Policy`) receives **423 direct raw/dedicated shop inputs** (`global` dollars/ante, `joker`, `consumable`, held-joker embeddings, and `shop_item` offers) straight into `shop_ctx`, bypassing the trunk, plus its own shop-only `key_emb` (dim 8) (measured). v3.1 deleted all 423 skip connections, forcing all shop context through the shared, exploding `[256, 256]` trunk (measured). On counterfactual tests, raising cash from `$8` to `$65` moves A2's `Reroll - NextRound` logit by **`+7.4 to +9.6`** across all 3 seeds, versus **`+0.14 / +3.82 / +1.03`** in v3.1 — making v3.1 s1 and s3 nearly cash-blind (measured). In real Ante 4–6 shops with `$60+`, v3.1 rerolls **2.7× less** (`0.86` vs `2.30`/visit), sells **half** as many jokers (`s1` collapsed to **0.00 sells** in 5,300 Ante 4–6 visits), and enters Ante 5+ with **half** as many xMult/Polychrome jokers (`0.74` vs `1.50`) (measured).
3. **Global `LayerNorm(1446)` over unscaled entity sums crushes `v3` (skip tags) & `global` (dollars) by 3.4×–4.5×, while dummy `pack_card` rows take 49% of pack-phase energy (Contributing Cause).**
   `V31Extractor` concatenates tiny `[0, 1]` `global` and `v3` vectors with **960** large `LayerNorm(64)` entity outputs pooled by unscaled `sum + max + attn` (`pre_rms = 1.3–3.0`) into one `LayerNorm(1446)` (measured). That inflates the pre-LayerNorm standard deviation **3.4×–4.5×** (`0.95–1.36` vs A2's `0.28–0.30`), shrinking `v3` (skip tags!) to **0.1%** of first-layer energy in `blind_select` and `global` to **12.3%** in `shop` (vs A2's `36.4%`) (measured). Meanwhile, in `pack_opening`, jackdaw's dummy face-down `pack_card` rows blow up to **49.0%** of trunk first-layer energy (vs A2's `0.9%`) (measured). As a result, v3.1 s2 collapsed to **0 skips/game**, and s1/s3 skipped almost uniformly across all 24 tags (measured).

**What to do next:**
- **Keep A2 (`V3Policy`, 13.6%) as the live champion for now**, and **do NOT train v3.1 longer or benchmark anything against broken v3.1**.
- **Retry the entity network ONCE with surgical fixes (`v3.1b`)** — output `LayerNorm` on the trunk, `[128, 128]` width, `LayerNorm` + `SiLU` (no saturating `tanh`) in heads, restored direct shop context skip connections, per-block normalization / mean-instead-of-sum pooling, and dropping dummy `pack_card` — gated strictly at **15M steps (~1 night, 3 copies)**. If `v3.1b` clears **≥ 30/600 dev wins (≥ 5%)** at 15M with `approx_kl < 0.02`, finish Night 2 to 30M (~2 nights total); if **< 20/600**, stop after Night 1 and build on A2.
- **Two-step Tarot targeting:** do **not** test it against broken v3.1. Keep designing/coding it during daytime (env/action layer), then launch it cleanly against whichever base wins in ~2 nights (`v3.1b` if it beats A2, else A2).

---

## Plain-Language Glossary of Key Terms Used Below

- **`approx_kl` (KL divergence per update):** How much one PPO update shifts the policy's action probabilities. Small (`0.005–0.015`) means steady, controlled steps inside PPO's "trust region"; large (`> 0.03`) means each update is wrenching probabilities around too violently.
- **Churn ratio (`net KL / sum of step KLs`):** If you walk 10 steps east, your net distance is 10 (`ratio = 1.0`, or even `> 1.0` for KL because KL grows quadratically with directed displacement). If you pace 5 steps east and 5 steps west, you walked 10 steps of effort to go 0 net distance (`ratio ≈ 0`). A low churn ratio means updates are cancelling each other out.
- **`tanh` saturation:** The `tanh(z)` function squashes any number `z` into `(-1, +1)`. When `|z| > 2`, `tanh(z)` is already stuck near `±1` (`|tanh| > 0.95`) and its slope (`1 - tanh²`) is near zero — meaning small input differences (like Blueprint vs Jimbo) stop changing the neuron's output and stop receiving gradients.
- **`LayerNorm` (Layer Normalization):** Rescales an entire vector by dividing by its standard deviation across all features. Helpful when features have similar scales, harmful when one huge block (like summed entity embeddings) inflates the standard deviation and shrinks small sparse features (like skip-tag one-hots or cash).
- **Skip connection:** Wiring raw/direct inputs (like dollars, held jokers, or shop offers) straight into a decision head instead of forcing them through a shared multi-layer bottleneck.
- **`explained_variance` (EV):** How well the critic predicts actual returns (`1.0` = perfect, `0.0` = guessing the average).

---

## 1. Key Facts, With Numbers

All scripts that generated these tables live in `notes/decisions/v3/v31/deep_dive/neon/`:
- `analyze_logs_and_eval.py` → `training_summary.csv`, `curves_summary.csv`
- `probe_behavior_detail.py` (anti-discard discipline, rerolls by cash, pauses, per-seed shop collapse)
- `probe_internals_a.py` (param counts, LayerNorm scales, counterfactual swaps, saturation, drift/churn)
- `probe_internals_b.py` (1M–30M saturation growth, 3-seed churn, 10M controlled update dissection, critic EV by phase, weight norms)
- `probe_joker_value_and_lat.py` (A2 `slot_head` saturation, shop joker ranking probe, layer-by-layer activation RMS)

### 1.1 Headline Outcome & Learning Curves (measured)

On the 3,000-game `V3_DEV` evaluation (1,000 deals × 3 copies, greedy, arm `V3AO1`):
- **A2 (`V3Policy`):** **408 / 3,000 wins (13.6%)** — s1 `133`, s2 `149`, s3 `126`. Mean blinds `13.28` (4.84 skips/game).
- **v3.1 (`V31Policy`):** **80 / 3,000 wins (2.7%)** — s1 `13`, s2 `36`, s3 `31` (all 3 copies below the 63-win collapse floor). Mean blinds `12.88` (2.26 skips/game).
- **Paired deals (3,000 pairs):** Both won `28`, A2-only won `380`, v3.1-only won `52`, neither won `2,540` (measured).
- **Health checks:** 0 dead ends, 0 truncations, 0 masked actions, 0 forced exits, 0 `hand/ref_overflow`, 0 `hand_decisions_over_32`, `ao_check PASS` (`2,593` reorder changes vs A2's `5,488`) (measured).

Dev curves on the first 200 `V3_DEV` deals (600 games per point, pooled over 3 copies, measured):

| Steps | v3.1 Wins (s1/s2/s3) | A2 Wins (s1/s2/s3) | v3.1 A5 Boss% | A2 A5 Boss% | v3.1 A6 Boss% | A2 A6 Boss% | v3.1 AO1 Chg | A2 AO1 Chg |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 5M | 1 (0/1/0) | 2 (0/2/0) | 24.3% | 35.3% | 7.7% | 10.8% | 195 | 450 |
| 10M | 2 (0/2/0) | 8 (0/5/3) | 34.3% | 53.7% | 12.7% | 25.5% | 276 | 688 |
| 15M | 9 (3/5/1) | 37 (10/17/10) | 40.5% | 62.8% | 17.0% | 39.3% | 331 | 894 |
| 20M | **3 (0/3/0)** | 60 (20/21/19) | 45.2% | 68.2% | 18.8% | 48.2% | 404 | 929 |
| 25M | 16 (2/7/7) | 84 (23/30/31) | 48.2% | 74.8% | 24.8% | 53.8% | 467 | 1,051 |
| 30M | 20 (4/7/9) | 94 (29/36/29) | 52.8% | 76.8% | 25.7% | 56.5% | 483 | 1,079 |

Notice two critical facts from the curve: (1) **v3.1 fell behind on Ante 5–6 scaling by 5M steps** (`24.3%` vs `35.3%` A5 Boss clear, `195` vs `450` AO1 reorders — long before wins separated!), and (2) **v3.1 regressed between 15M and 20M** (`9 → 3` wins) right while its KL spikes peaked (`0.087–0.092`) (measured).

### 1.2 Training Dynamics Across All 30M Steps (measured, 3-copy means)

| Window | Run | `approx_kl` | `clip_frac` | `entropy_loss` | `expl_var` | `value_loss` | `pg_loss` | Blinds | Ante | Train Win% |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0–0.5M | v3.1 | 0.0085 | 0.061 | -3.335 | 0.308 | 0.644 | -0.0078 | 1.69 | 1.37 | 0.00% |
| 0–0.5M | A2 | 0.0151 | 0.121 | -3.297 | 0.340 | 0.620 | -0.0192 | 2.39 | 1.56 | 0.00% |
| 0.5–1M | v3.1 | 0.0153 | 0.096 | -2.064 | 0.661 | 0.266 | -0.0143 | 5.82 | 2.54 | 0.01% |
| 0.5–1M | A2 | 0.0144 | 0.109 | -2.315 | 0.648 | 0.252 | -0.0221 | 5.84 | 2.58 | 0.00% |
| 1–2M | v3.1 | **0.0205** | 0.112 | -1.886 | 0.755 | 0.183 | -0.0180 | 7.38 | 3.16 | 0.00% |
| 1–2M | A2 | 0.0133 | 0.104 | -2.206 | 0.704 | 0.224 | -0.0219 | 6.47 | 2.95 | 0.00% |
| 2–5M | v3.1 | **0.0266** | **0.132** | **-1.974** | 0.773 | 0.174 | -0.0230 | 7.95 | 3.40 | 0.01% |
| 2–5M | A2 | 0.0132 | 0.099 | -2.010 | 0.768 | 0.210 | -0.0218 | 7.13 | 3.60 | 0.03% |
| 5–10M | v3.1 | **0.0321** | **0.148** | -1.952 | 0.767 | 0.193 | -0.0262 | 8.11 | 3.59 | 0.09% |
| 5–10M | A2 | 0.0124 | 0.090 | -1.902 | 0.751 | 0.234 | -0.0216 | 7.19 | 3.98 | 0.27% |
| 10–15M | v3.1 | **0.0341** | **0.145** | -1.771 | 0.781 | 0.198 | -0.0253 | 8.57 | 3.90 | 0.29% |
| 10–15M | A2 | 0.0110 | 0.076 | -1.619 | 0.765 | 0.239 | -0.0187 | 8.63 | 4.60 | 1.37% |
| 15–20M | v3.1 | **0.0316** | **0.126** | -1.565 | 0.803 | 0.192 | -0.0225 | 9.32 | 4.24 | 0.50% |
| 15–20M | A2 | 0.0089 | 0.058 | -1.307 | 0.788 | 0.249 | -0.0147 | 11.03 | 5.41 | 4.12% |
| 20–25M | v3.1 | **0.0247** | **0.097** | -1.304 | 0.822 | 0.190 | -0.0191 | 10.29 | 4.65 | 1.09% |
| 20–25M | A2 | 0.0066 | 0.042 | -1.054 | 0.786 | 0.288 | -0.0113 | 11.82 | 5.82 | 7.42% |
| 25–30M | v3.1 | **0.0136** | **0.057** | -0.987 | 0.843 | 0.187 | -0.0136 | 11.58 | 5.08 | 1.90% |
| 25–30M | A2 | 0.0037 | 0.023 | -0.827 | 0.783 | 0.327 | -0.0070 | 12.47 | 6.19 | 11.05% |

Key training anomalies (measured):
- **A2's `approx_kl` never exceeded `0.021` after 2M steps** across all 10,254 updates of all 3 seeds (0 updates `> 0.03`). **v3.1 exceeded `0.03` on 4,411 of 10,257 post-2M updates (43%)**, with spikes to `0.0687` (s1 @ 7.0M), `0.0922` (s2 @ 18.1M), and `0.0869` (s3 @ 19.4M).
- **Entropy reversal:** v3.1's training entropy actually *rose* between 1–2M (`-1.886`) and 2–5M (`-1.974`) and stayed noisier than A2 all the way to 30M (`-0.987` vs `-0.827`).
- **Critical note on `kl_analysis/README.md`:** The early analysis (written at 2.25M) correctly diagnosed the 0–600k small-KL lag (zero-init `hand_head` + removing `action_net` from hand slots), and its **Watch item** ("v3.1's `approx_kl` keeps rising past A2's... 0.023 at 2M... check whether this shop movement has turned into churn") was **prescient**. However, its reassuring headline ("Nothing is urgent... v3.1 caught up and now beats more blinds") was misled by stopping at 2M: v3.1 beat more blinds at 1–5M largely because A2 was already learning to **skip blinds** (A2 already reached a higher ante at 2–5M: `3.60` vs `3.40`!), and v3.1's latent explosion and `tanh` saturation had barely started at 2M (`lat_rms = 1.81` at 2M vs `5.58` at 25M) (measured, inferred).

### 1.3 Game Behaviour: Hand Play Is Strong; Shop, Economy, and Skipping Collapsed (measured)

**1. Hand play is equal or BETTER in v3.1 (measured):**
- **Pure 0-joker Ante 1 play:**
  - A1 Small (0 jokers): v3.1 beats **99.5%** (`257.1` chips/hand, `1.70` hands) vs A2 **99.3%** (`258.6` chips/hand, `1.58` hands).
  - A1 Big (0 jokers): v3.1 beats **97.4%** (`237.8` chips/hand, `2.55` hands) vs A2 **97.1%** (`232.5` chips/hand, `2.58` hands).
  - A1 Boss (all games): v3.1 beats **98.7%** (`97.5%` of games) vs A2 **98.6%** (`97.1%` of games).
- **Joker-aware hand-play discipline (Antes 2–8):**
  - Holding `j_banner` (+30 chips per unused discard): v3.1 cuts discards from `1.07 → 0.32` (`83.8%` 0-discard blinds) vs A2 `0.71 → 0.47` (`80.3%`).
  - Holding `j_green_joker` (-1 mult per discard): v3.1 scales it to **mean +22.55 mult** on Ante 5+ final boards vs A2 **+19.97**.
  - Holding `j_mystic_summit` (+15 mult at 0 discards left — rewards burning discards): v3.1 *increases* discards from `0.87 → 1.80` vs A2 `0.64 → 0.82`.
  - Holding `j_square` / `j_constellation`: v3.1 scales them higher (`+41.0` vs `+29.4` chips; `1.93×` vs `1.59×`).
  - Counterfactual held-joker sensitivity in `hand_play` (`KL(real || no_jokers)`): v3.1 **`1.48 / 1.82 / 1.54`** vs A2 **`0.89 / 0.87 / 0.76`** (nearly 2× stronger sensitivity!).

**2. Shop, economy, and joker upgrading broke down in Ante 4–6 (measured):**
- **Boss clear drop-off:** v3.1 matches A2 through Ante 3 (`90.7%` vs `93.3%`), then collapses at Ante 4 (`79.4%` vs `88.6%`), Ante 5 (`51.5%` vs `75.7%`, **-24.2 pts**), and Ante 6 (`25.5%` vs `56.7%`, **-31.2 pts**).
- **Shop actions per shop visit at Ante 4–6 (where median entry cash is nearly identical: `$33` vs `$34`):**
  - **Rerolls/visit:** v3.1 **`0.58`** (`$3.22`) vs A2 **`1.07`** (`$6.10`) — **46% lower**.
  - **Rerolls when entering with `$60+`:** v3.1 **`0.86`** vs A2 **`2.30`** — **2.7× lower**! A2 scales rerolls 13× with cash (`0.18 → 0.45 → 0.90 → 1.55 → 2.30`); v3.1 barely responds (`0.24 → 0.45 → 0.60 → 0.78 → 0.86`).
  - **Joker buys/visit:** v3.1 **`0.348`** (`+0.038` pack picks) vs A2 **`0.571`** (`+0.081` pack picks) — **41% lower**.
  - **Joker sells/visit (upgrading a full 5-joker board):** v3.1 **`0.271`** vs A2 **`0.529`** — **49% lower**. Per seed: **v3.1 s1 collapsed to `0.00` sells/visit** across 5,300 Ante 4–6 shops (winning only 13 games!), while s2 (`0.36`) and s3 (`0.41`) still trailed all three A2 seeds (`0.57 / 0.53 / 0.48`).
- **Resulting late-game board power (3,000 games):**
  - **xMult + Polychrome jokers on Ante 5+ final board:** v3.1 **`0.74`** vs A2 **`1.50`** (**half**!).
  - **Editions on final board:** v3.1 had `568` Polychrome, `886` Holo, `533` Negative, `702` Foil (`2,689` total) vs A2 `1,633` Polychrome, `1,882` Holo, `1,072` Negative, `1,037` Foil (`5,624` total — **2.1× more**).
  - **Cash hoarding while dying:** At Ante 7–8, v3.1 entered shops with mean `$39.0 / $43.7` (median `$44`) vs A2 `$27.8 / $27.9` (median `$34`).
- **Blind-select skipping collapsed or lost selectivity (measured):**
  - **A2 (all 3 seeds):** `4.00 / 5.01 / 5.50` skips/game, highly selective across tags (Shannon entropy `2.81–2.93 / 3.18` max; skips Polychrome/Holo/Foil 20×–100× more than Juggle/Ethereal/Uncommon). Also holds `j_throwback` at game end in `392` games vs v3.1's `4`.
  - **v3.1:** `s2` collapsed to **`0.00` skips/game**; `s1` (`3.38`) and `s3` (`3.40`) skipped almost uniformly across all 24 tags (entropy **`3.11` and `3.08 / 3.18` max**).

### 1.4 Code & Architectural Differences (`V3Policy` vs `V31Policy`, measured)

Total parameters: A2 `2,157,188` (`1.63M` in `policy_net` due to 11,520 flattened menu floats) vs v3.1 `1,639,968` (`592k` in `action_net`, `472k` in `value_net`, `439k` in `policy_net`, `81.5k` in entity extractors). The decisive structural differences are:

| Piece | A2 (`V3Policy`, `scripts/v3_policy.py` + `shop_head.py`) | v3.1 (`V31Policy`, `scripts/v31_policy.py`) |
|---|---|---|
| Actor & critic trunk | `LayerNorm(12425 / 1055) → [128, 128] SiLU` (no output LN) | `LayerNorm(1446 / 1574) → [256, 256] SiLU` (2× wider, no output LN) |
| Trunk input composition | Raw flat keys (`global`, `v3`, `joker`, `shop_item`, ...) + sparse menus (`pre-LN std = 0.28–0.30`) | Flat keys + 960 `LayerNorm(64)` entity outputs pooled by **unscaled `sum + max + attn`** (`pre-LN std = 0.95–1.36`) |
| `pack_card` in trunk | Raw `(5, 15)` (0.9% energy) | Passed through `hand_card` MLP + `LayerNorm(64)` + pool (**49.0%** energy in `pack` phase, despite being dummy face-down cards!) |
| `shop_head` context | **551-dim direct skip connection:** `[latent(128), global(235), joker(120), consumable(28), held_joker_emb(8), offer_pool(32)]` | **`latent_pi(256)` ONLY** — zero direct skip connections to `global`, `joker`, `consumable`, or `shop_item` |
| `key_emb` | Dim **8** (`2,400` params), **dedicated to `shop_head`** (`0` hand-play gradient) | Dim **32** (`9,600` params), **shared** between `joker`/`consumable`/`shop_item` entity MLPs and `shop_head` |
| Hand-play scoring | `action_net(latent) + menu_bias + slot_head(...)` (436 slots) | `menu_bias + hand_head(..., enc_sum, latent)` (`action_net` removed on play/discard; `hand_card` encoded twice per actor pass) |

---

## 2. Ranked Explanations for the Failure

### Rank #1 (Primary Cause): Unbounded `[256, 256]` Trunk Latent Explosion → 90% `tanh` Saturation in Both Heads + 3.5× PPO KL Explosion & Severe Shop Churn

**Mechanism:** `V3Trunk` puts `LayerNorm` on its *input*, then runs two unbounded `SiLU` layers (`[256, 256]`) with **no `LayerNorm` on its output** (`latent_pi`) (measured). Under A2's learning rate (`3e-4 → 3e-5`), v3.1's wider `[256, 256]` actor trunk grows much larger activations (`lat_rms: 1.56 → 5.58`) while A2's `[128, 128]` trunk stays bounded (`lat_rms: 1.28 → 0.99`) (measured). That unbounded `latent_pi` feeds `ctx(latent_pi)` directly into `tanh(inp + ctx)` inside both `shop_head` and `hand_head` (measured). Once `ctx(latent_pi)` grows to `std 12.3–15.8` (15×–20× larger than `inp`, `std 0.7–0.9`), **90% of `shop_head`'s 64 hidden units saturate (`|tanh| > 0.95`)** (measured). This creates a double trap (inferred):
1. **Row-signal starvation:** `inp(x)` (which card/action row you are scoring) is drowned out by `ctx` and loses gradient (`1 - tanh² ≈ 0`) on ~90% of hidden units.
2. **Hyper-sensitive, churning updates:** A tiny relative change in the giant `latent_pi` swings `ctx` by `±0.5`, flipping the remaining ~6 unsaturated `tanh` units and jolting **every** shop row's logit simultaneously (`shopKL = 0.0514`, **4.4× A2's `0.0116`**), causing back-and-forth churn rather than cumulative learning.

**Evidence FOR (all measured):**
- **Latent & `tanh` saturation trajectory on s1 (1M → 30M):**

  | Step | v3.1 `lat_rms` | v3.1 `ctx_std` | v3.1 `inp_std` | v3.1 `shop sat%` | v3.1 `hand sat%` | A2 `lat_rms` | A2 `ctx_std` | A2 `shop sat%` |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | 1M | 1.56 | 2.22 | 0.57 | 45.4% | 55.5% | 1.28 | 2.38 | 49.4% |
  | 5M | 2.41 | 3.97 | 0.65 | 67.4% | 74.6% | 1.41 | 3.72 | 72.8% |
  | 10M | **3.79** | **7.59** | 0.70 | **82.9%** | **86.4%** | 0.95 | 3.99 | 71.8% |
  | 15M | **4.73** | **12.47** | 0.73 | **88.9%** | **89.8%** | 0.83 | 3.92 | 72.5% |
  | 20M | **5.50** | **15.04** | 0.76 | **91.2%** | **90.4%** | 0.98 | 4.12 | 70.0% |
  | 30M | **5.35** | **14.79** | 0.79 | **90.7%** | **89.3%** | 0.99 | 3.84 | 68.7% |

  All 3 seeds show the exact same pattern at 30M: v3.1 `ctx_std = 14.74 / 12.25 / 13.50`, `shop sat = 90.7% / 89.8% / 90.5%`, `hand sat = 89.3% / 86.5% / 87.3%`; A2 `ctx_std = 3.88 / 5.75 / 5.31`, `shop sat = 69.2% / 77.1% / 71.5%`, `slot_head sat = 35.0% / 38.2% / 36.5%`.
- **Controlled 10M single-update dissection (exact `v3_train.restore` on s1, `lr = 0.000210`):**
  - `v3.1 base`: `approx_kl = 0.0324`, `clip = 0.154`, `handKL = 0.0274`, **`shopKL = 0.0514`**, **`packKL = 0.0502`**.
  - `A2 base`: `approx_kl = 0.0104`, `clip = 0.072`, `handKL = 0.0088`, **`shopKL = 0.0116`**, **`packKL = 0.0140`**.
  - **Freezing `shop_head` in v3.1** drops `shopKL` by only **19%** (`0.0514 → 0.0417` — still 3.6× A2's full shop update!), whereas freezing `shop_head` in A2 drops `shopKL` by **60%** (`0.0116 → 0.0046`). That proves **~80% of v3.1's massive shop KL is being injected from the trunk/extractor, not from `shop_head` itself!**
  - **Freezing `policy_net` (the `[256, 256]` trunk) in v3.1** cuts total `approx_kl` by **44%** (`0.0324 → 0.0180`, `shopKL 0.0514 → 0.0310`), whereas freezing A2's trunk leaves A2's `approx_kl` flat (`0.0104 → 0.0107`).
  - **Dividing v3.1's LR by 3 (`lr_div3`)** restores A2-like trust-region steps immediately (`approx_kl = 0.0123`, `clip = 0.073`).
- **Multi-checkpoint churn across ALL 3 seeds (5M → 30M, fixed real states):**
  - **v3.1 (s1 / s2 / s3):** Shop 5M-step KL sum = **`6.20 / 8.60 / 9.12`**, net KL(5→30M) = `2.87 / 3.98 / 5.20`, **efficiency `net/sum = 0.46 / 0.46 / 0.57`**. Pack `net/sum = 0.51 / 0.51 / 0.52`. Hand `net/sum = 0.43 / 0.49 / 0.45`.
  - **A2 (s1 / s2 / s3):** Shop 5M-step KL sum = `5.07 / 4.66 / 5.52`, net KL(5→30M) = **`5.71 / 4.99 / 4.83`**, **efficiency `net/sum = 1.13 / 1.07 / 0.88`** (**2× higher directional efficiency in every seed!**). Pack `net/sum = 1.07 / 0.75 / 0.90`. Hand `net/sum = 0.66 / 0.72 / 0.55`.
- **Direct timing match:** v3.1's dev curve diverged sharply from A2 after 5–10M — the exact window where `lat_rms` crossed `3.8 → 5.5` and `shop sat%` crossed `83% → 91%` — and regressed `9 → 3` wins at 15–20M right as KL spiked to `0.087–0.092`.

**Evidence AGAINST / Nuance:**
- At **5M steps**, `lat_rms` (`2.41`) and `shop sat%` (`67.4%`) were still modest (A2 had `72.8%` sat at 5M!), yet v3.1 was *already* trailing A2 on Ante 5 Boss clears (`24.3%` vs `35.3%`) and AO1 reorders (`195` vs `450`) (measured). That proves **Rank #1 alone does not explain the early 1–5M shop gap** — **Rank #2 and Rank #3** were already hurting v3.1's shop and skipping from step 0, and Rank #1 then locked in and amplified the failure from 5M to 30M (inferred).
- High `hand_head` saturation (`86%–90%`) did *not* break Ante 1 hand play, likely because `hand_head` is assisted by the direct linear `menu_weights` bias and receives ~50% of all rollout samples (inferred).

---

### Rank #2 (Co-Primary Cause): Removal of Direct Skip Connections into `shop_head` → Cash Blindness & Weak Joker Valuation/Upgrading

**Mechanism:** In A2 (`V3Policy`), `shop_ctx` directly concatenates **423 raw/dedicated shop features** (`global` including dollars/ante/slots, all 8 `joker` rows, all 4 `consumable` rows, held-joker key embedding sum, and `offer_pool(shop_item)`) alongside `latent_pi(128)` (measured). In v3.1 (`V31Policy`), `shop_head` receives **only `ctx(latent_pi)`** (measured). Forcing dollars, ante, held jokers, and shop offers through a shared 256-dim hand-play/blind-select/shop trunk — and then into a 90%-saturated `tanh` — destroys clean conditioning of shop decisions on cash and board state (inferred).

**Evidence FOR (all measured):**
- **Cash counterfactual ($8 → $65 in `global`, shop rows fixed, 150 real shop states):**
  - **A2 (s1 / s2 / s3):** `Δ(Reroll - NextRound)` = **`+9.19 / +7.36 / +9.60`** logits; greedy Reroll jumps `6.7%→29.3%`, `1.3%→26.0%`, `2.0%→36.0%`.
  - **v3.1 (s1 / s2 / s3):** `Δ(Reroll - NextRound)` = **`+0.14 / +3.82 / +1.03`** logits; greedy Reroll barely moves on s1 (`13.3%→14.7%`) and s3 (`16.7%→20.0%`).
- **Buy-joker valuation counterfactual (swap ONLY `BuyCard` joker KEY across 8 strong vs 8 weak jokers, 100 real shop states):**
  - **A2 (s1 / s2 / s3):** strong-minus-weak logit gap = **`+13.05 / +16.77 / +15.56`**, pairwise ranking accuracy = **`87.5% / 82.8% / 87.5%`** (mean `85.9%`).
  - **v3.1 (s1 / s2 / s3):** gap = **`+9.03 / +4.86 / +7.07`** (**half of A2**), pairwise ranking accuracy = **`75.0% / 65.6% / 78.1%`** (mean `72.9%`). On s1 and s2, v3.1 scored basic `j_joker` (+4 Mult) higher than `j_cavendish` (3× Mult) or `j_blueprint`!
- **Real game economy at Ante 4–6:** v3.1 rerolls 2.7× less at `$60+` (`0.86` vs `2.30`), buys 41% fewer jokers, sells 49% fewer jokers (`s1` collapsed to `0.00` sells/visit), and hoards `$39–$44` into Ante 7–8 deaths while holding half as many xMult/Polychrome jokers (`0.74` vs `1.50`).
- **Early divergence explained:** Unlike saturation (which worsens after 5M), the missing skip connection hurts shop learning from **step 0**, matching v3.1's 5M deficit in Ante 5 Boss clears (`24.3%` vs `35.3%`) and AO1 reorders (`195` vs `450`) (inferred).

**Evidence AGAINST / Nuance:**
- In the held-joker zero-out counterfactual in `shop`, v3.1 s2 (`KL = 7.09`) and s3 (`3.77`) still showed substantial sensitivity to held jokers (comparable to A2's `7.87 / 4.80 / 2.91`), showing the trunk *can* transmit held-joker identity into the shop when a seed hasn't collapsed (measured).
- In the full-slot `shop_item` Blueprint-vs-Jimbo swap, even A2 was noisy on s1 (`-2.16` vs `+3.35` / `+9.69` on s2/s3), so full-slot offer reading alone does not explain all of A2's advantage (measured).

---

### Rank #3 (Contributing Cause): Single Global `LayerNorm(1446)` Over Unscaled Entity Sums Crushes `v3` (Skip Tags) & `global` (Dollars), While Dummy `pack_card` Floods Pack Phase

**Mechanism:** `V31Extractor` applies `LayerNorm(64)` to every entity row (unit variance per coordinate), pools each set by **`[sum, max, attn]`** without normalizing the `sum` by set size (so 5–8 entities give `pre_rms = 2.0–3.0`), and dumps all 960 pooled entity numbers beside `global` (235) and `v3` (185, sparse one-hots with `pre_rms = 0.15`) into one `LayerNorm(1446)` (measured). That inflates `pre-LN std` to `0.95–1.36` (**3.4×–4.5× higher** than A2's `0.28–0.30`), crushing `global` and `v3` by ~3.5× right at the trunk entrance (measured). Worse, `pack_card` (which jackdaw fills with identical dummy face-down playing cards for Joker/Planet/Tarot packs) passes through `hand_card`'s MLP + `LayerNorm(64)` + pool and becomes **49.0% of the trunk's first-layer energy** in `pack_opening` (measured).

**Evidence FOR (all measured):**
- **First-layer energy share (`||W_block · LN(x)_block||²`) in the actor trunk (s1, 30M):**
  - `blind_select`: `v3` (skip tags/bosses) = **`0.1%`** in v3.1 (`post_rms = 0.176`) vs **`0.6%`** in A2 (`post_rms = 0.594`, 3.4× larger); `global` = `20.6%` vs `46.9%`.
  - `shop`: `global` (dollars, ante, slots) = **`12.3%`** in v3.1 (`post_rms = 1.39`) vs **`36.4%`** in A2 (`post_rms = 4.77`).
  - `pack`: `pack_card` (mostly dummy face-down cards!) = **`49.0%`** in v3.1 vs **`0.9%`** in A2; `global` drops to **`7.1%`** vs **`36.5%`**.
- **Skip-tag counterfactual (`tag_polychrome` vs `tag_juggle`, 150 `blind_select` states):**
  - **A2 (s1 / s2 / s3):** `Δ(Skip - Select)` = **`+18.45 / +21.95 / +16.91`**; greedy skip on Juggle = **`0.0% / 0.7% / 0.0%`**, Polychrome = `54% / 59% / 61%`.
  - **v3.1 (s1 / s2 / s3):** `Δ(Skip - Select)` = **`+7.54 / +0.32 / +10.69`**; s1 and s3 still greedily skip Juggle **15%** of the time, and s2 collapsed to **0% skips**.

**Evidence AGAINST / Nuance:**
- Skipping alone is **not** the main reason v3.1 lost 11 percentage points of win rate: Ablation A had **0 skips/game** and still won **11.6%**, and within v3.1, `s2` (0 skips) actually won *more* than `s1` (3.38 skips: 36 vs 13 wins) (measured). The bigger damage from `LayerNorm(1446)` is that it **also crushes `global` (dollars, ante, hand levels) by 3.5× in `shop` and `pack`**, directly worsening Rank #2 (inferred).

---

### Rank #4 (Minor Factor): Shared 32-Dim `key_emb` Across Hand Play & Shop

**Evidence FOR:** `key_emb` is 4× wider than A2's (`32` vs `8`, `9,600` vs `2,400` params across 299 center keys — many rare) and shared across `joker`/`consumable`/`shop_item` MLPs and `shop_head` (measured). At 10M, hand-play and shop gradients on `pi_key_emb` have slight negative cosine (`-0.077`, and `-0.034` on `sets.joker`) (measured).

**Evidence AGAINST:** Hand-play gradient norm on `pi_key_emb` (`0.038`) is 2.7× smaller than shop's (`0.103`), freezing `key_emb` at 10M did not reduce `approx_kl` (`0.0324 → 0.0374`), and the joker entity encoder performed *better* than A2 in hand play (measured). So `key_emb` sharing is secondary to Ranks #1–#3 (inferred).

---

### Ruled Out / Non-Causes (Do Not Chase These)

| Candidate | Verdict | Measured Evidence |
|---|---|---|
| **Hand play or `hand_cap=32` / `hand_refs`** | **Ruled out** | 0-joker Ante 1 play is identical (`99.5%` vs `99.3%` Small, `97.4%` vs `97.1%` Big); joker-synergy hand play is *better* in v3.1 (`Banner`, `Mystic Summit`, `Green Joker`); 0 `hand_ref_overflow`; >8-card games won `3.67%` vs `2.54%` (<=8). |
| **Broken critic** | **Ruled out** | Training EV is *higher* in v3.1 (`0.77–0.84` vs `0.75–0.79`). Inside the real 10M rollout, v3.1 critic EV is strong in every phase: `shop 0.827`, `pack 0.830`, `blind_select 0.788`, `hand_play 0.768` (A2: `0.834`, `0.831`, `0.743`, `0.733`). |
| **Early 0–600k small-KL lag (`kl_analysis`)** | **Ruled out** | Cost only ~50–100k steps (0.3% of 30M); v3.1 caught up by 800k. The real problem was 2M–30M KL being **3.5× too large**, not 0–600k KL being too small. |
| **Owner `SIGSTOP`/`SIGCONT` pauses & battery** | **Ruled out** | Logs before and after both pauses (`5.70M`, `7.40M`) are completely smooth with no discontinuity in KL, EV, entropy, or blinds. |
| **Env / simulator / eval bug** | **Ruled out** | 0 dead ends, 0 truncations, 0 masked actions, 0 overflows, `ao_check PASS`, golden parity identical, controlled 10M replay reproduces training logs. |

---

## 3. What To Do Next (and What Not To Do)

### 3.1 Should the Entity-Network Idea Be Fixed and Retried?

**Yes — ONCE, with a clean, surgical `v3.1b` fix and a strict 15M-step (1-night) stop-or-go gate (inferred).**

Why it is worth **one** lean retry rather than abandoning entity networks immediately:
1. The entity encoder itself **worked** where it wasn't choked by the trunk/head bottleneck: v3.1 learned *stronger* joker-aware hand play than A2 (`Banner`, `Mystic Summit`, `Green Joker`, `Square`, `Constellation`, 2× held-joker sensitivity in hand play) and handled >8-card hands with zero bugs (measured).
2. All three failure modes are concrete, fixable bugs in the **glue** between the entity encoder and the heads — not evidence that set/entity representations fail at Balatro (inferred).
3. Fixing `V31Policy` also keeps a clean path to >8-card hands and card-embedding Tarot targeting later (inferred).

### 3.2 Exact `v3.1b` Fix List (Keep Everything Else Identical to A2!)

Change **only** `V31Policy` (keep A2's exact env, reward, `gamma=0.99`, `gae_lambda=0.95`, schedules, AO1, `hand_cap=32`):

1. **Stabilize the trunk & stop latent explosion (fixes Rank #1):**
   - Shrink `NET_ARCH` from `[256, 256]` back to **`[128, 128]`** (A2's proven stable width; also speeds up training!).
   - Put **`LayerNorm(128)` at the output of `policy_net` and `value_net`** (or inside `V3Trunk` after each `SiLU` / on the output latent) so `lat_rms` stays ~`1.0` forever and can never explode to `5.5` (inferred).
   - In `shop_head` and `hand_head`, replace saturating `tanh(inp + ctx)` with **`LayerNorm(64)` + `SiLU`** (or `LayerNorm` before `tanh`), and keep the last linear layer zero-initialized. That prevents `ctx` from ever drowning out `inp` or killing row gradients (inferred).
2. **Restore direct shop skip connections & separate shop `key_emb` (fixes Rank #2 & #4):**
   - Feed `shop_head`'s context projection `[latent_pi (128), raw global (235), pooled_joker, pooled_consumable, pooled_shop_item]` directly (skipping the shared hand-play trunk, just like A2's `shop_context` — using the entity-pooled sets instead of flat arrays so it stays permutation-invariant!) (inferred).
   - Give `shop_head` its own compact **`shop_key_emb` (dim 8 or 16)** (as A2 does) so hand-play gradients never perturb shop joker valuation embeddings and rare jokers fit faster (inferred).
3. **Fix trunk input block scaling & drop dummy `pack_card` (fixes Rank #3):**
   - Replace unscaled `sum` pooling with **`mean` + `max` + `attn`** (or divide `sum` by `sqrt(max_count)`), AND apply **per-block `LayerNorm`** (or a small linear projection + `LayerNorm` per block: `flat = [global, v3, hand_summary, entity_counts]` normalized separately from the entity blocks) so `global` and `v3` skip tags are never crushed 3.5× by entity vectors (inferred).
   - **Drop `pack_card` from the entity trunk** (or mask out face-down dummy rows) — `pack_card` in jackdaw is fake face-down playing cards for Joker/Planet/Tarot packs and wasted 49% of pack-phase energy while `shop_refs`/`shop_base` already carry the real pack cards (measured).
4. **Trust-region pre-flight check + free speedup:**
   - Reuse `encode("hand_card", hc)` in `V31Policy` instead of running the hand-card MLP twice per actor pass (`v31_policy.py:138, 244`) (measured).
   - Before launching Night 1, run a **1M-step (~30 min) sanity check** on 1 copy verifying: `approx_kl` stays in **`0.010–0.018`** (if still `> 0.025`, cut LR to `2e-4 → 2e-5` or set `target_kl = 0.025`), `lat_rms ≈ 1.0`, head saturation `< 40%`, and `v3` + `global` energy shares match A2 (guess/inferred).

### 3.3 Cost on One MacBook & Go/No-Go Gate

- **Measured baselines on this MacBook (3 copies side by side, 15 cores, 24 GB):**
  - A2 (`[128, 128]`): ~`736` steps/s/lane → **~11.3 hours (~1.3 nights)** for 3 × 30M.
  - v3.1 (`[256, 256]`, double `hand_card` encode): `389–391` steps/s/lane overall (`401–443` steps/s/lane on AC at Gate S1) → **~20–21 hours (~2.5 nights)** for 3 × 30M.
- **Estimated cost of `v3.1b` (`[128, 128]`, single `hand_card` encode, no `pack_card` MLP):**
  - Throughput estimate: **`~460–550` steps/s/lane** (3 lanes side by side) (guess).
  - **Night 1 (15M steps, 3 copies):** ~`7.5–9.0` hours (**1 night**). Evaluate the 15M checkpoints on the first 200 `V3_DEV` deals (~2 minutes).
  - **Hard 15M Gate (against A2's 37/600 = 6.2% at 15M):**
    - **≥ 30/600 wins (≥ 5%)**, `approx_kl < 0.02`, active Ante 4–6 rerolling/selling, no seed collapsed → **run Night 2 to 30M** (**2 nights total** for the full `V3_DEV` verdict against A2's 13.6%).
    - **< 20/600 wins (< 3.3%)** or `approx_kl` / collapse issues return → **STOP after Night 1** (saves Night 2), declare `V3Policy` (A2) the January architecture, and move straight to scaling / next features on A2!
    - **20–29/600:** inspect Ante 5–6 clear rates, shop churn, and cash/tag sensitivity before deciding whether Night 2 is worth it.

### 3.4 What To Do With the Planned Two-Step Tarot Targeting Experiment

- **Do NOT test two-step Tarot targeting against broken v3.1 (2.7%).** Any comparison against a churning, 90%-saturated 2.7% baseline would be uninterpretable (inferred).
- **Sequence cleanly, do not bundle:**
  1. Keep building and unit-testing the **environment/action-space half** of two-step Tarot targeting during daytime if desired — that work is policy-agnostic (both `V3Policy` and `V31bPolicy` can use it).
  2. **Run `v3.1b` first (1–2 nights)** to settle the base architecture (`v3.1b` vs A2 `V3Policy` 13.6%).
  3. **Launch two-step Tarot targeting against the winner** (`v3.1b` if it beats A2's 13.6%, otherwise **A2 `V3Policy`**).
- **Honest priority note (inferred):** In A2's 3,000 games, `OpenBooster/arcana` was only `0.18`/game and `UseConsumable/Tarot` only `0.085`/game (measured), so two-step Tarot targeting alone may need either longer training or a stronger shop/economy base to show a large win-rate jump. Settling the base policy (`v3.1b` vs A2) first guarantees we test it on a 13–17%+ agent that actually reaches late antes with money to spend on Arcana packs.

### 3.5 What NOT To Do

1. **Do NOT extend broken `v3.1` to 50M–60M steps.** Its heads are 90% saturated, `s1` stopped selling jokers, `s2` stopped skipping, and LR is already at `3e-5` — more steps will waste 2+ nights (inferred).
2. **Do NOT only lower LR on `v3.1` without the architectural fixes.** Lowering LR fixes the 10M KL spike (`0.032 → 0.012`), which confirms Rank #1, but leaves the missing shop skip connections (cash blindness), the `LayerNorm(1446)` crushing of `v3`/`global`, the 49% dummy `pack_card` flood, and unbounded `latent_pi` unfixed (measured, inferred).
3. **Do NOT put `action_net` back on hand slots or tweak step-0 zero-init.** Hand play already works as well as or better than A2, and the step-0 lag was only ~0.3% of training (measured).
4. **Do NOT bundle `v3.1b` fixes with two-step Tarot targeting or late-ante starts.** Keep Ablation B clean (one variable at a time).
5. **Do NOT discard the `hand_cap=32` / `hand_refs` native & eval code.** It is clean, verified, bug-free, and ready for `v3.1b` (measured).
