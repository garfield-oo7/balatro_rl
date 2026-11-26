# Round 34 choice-of-lever council, round 1: Gemini seat

Seat: Gemini (Gemini 4 Neon, high reasoning effort), written 27 Nov 2026, working independently of the other seats. Brief: `notes/decisions/rust_port/round34/lever_brief.md` (head `ae2277352`). Read-only: no code edits, commits, games, training or Mac access. Scratch scripts under `/tmp/round34_lever_gemini/` (`diag_b1_b2.py`, `diag_clean.py`, `power_cost.py`).

Tags: **[recomputed]** marks numbers computed by this seat's scripts over the raw backup records or committed CSVs. **[as read]** marks facts read directly from code or notes. Every other number is copied from the cited file.

---

## 1. Recommendation

**Give the learned shop a public-information "scored shop menu" (`shop_score`)—the shop equivalent of `run06`'s scored hand menu—by adding per-action board-score features to `obs["shop_actions"]` and training a +1M-step PPO continuation of `shop13c` with AO1 at shop exits (never a reward term).** Specifically, at each distinct shop shelf (cached until a buy, sell, reroll or planet changes the board or shelf), a fast Rust scorer over the public deck adds five honest features: current board score relative to the next blind target and the ante's boss target, each held joker's leave-one-out score drop on `SellJoker`, the best affordable swap gain on `SellJoker` (solving full-slot offer blindness without changing the action space), and the direct score gain on `BuyCard`.

**Hypothesis:** Learned-shop continuations have plateaued since `shop03` because `ShopHeadPolicy` is blind to whole-board joker scoring and to offered-joker stats when all 5 joker slots are full—which causes it to immediately sell 21.6% of R's surviving upgrades (54.3% of R's Blueprints) for flat-stat jokers like Popcorn and Ice Cream, and to hoard $76–$153 without knowing whether its board clears upcoming blinds. Giving the network public-information board-score deltas lets PPO learn to keep strong jokers, execute score-checked upgrades across Antes 1–8, and spend cash when weak, producing a gain large enough to detect cleanly in AO1C within the 30-hour Mac budget and carrying over into `LHF2RR78AOa4` via decisions RR78 never makes.

**Why this lever (and why now):** Across 33 rounds, only three targeted learned-shop experiments ran after the Rust port (`shop04`, `shop08`, `shop26 Stage C`, `README.md` rows shop01–Round 33), and Rounds 32 and 33 trained nothing. The owner's standing direction (25 Nov 2026) is to give the learned shop a better try. Meanwhile, the two biggest learning jumps in the project's history came from giving the policy structured, public-information action features: `run06`'s scored hand menu jumped hand play by **+2.69 blinds** (`5.15 → 7.84`, every seed `+2.1 to +3.4`, `README.md:112`), and `shop01b`→`shop02`→`shop03`'s `shop_actions` + `offers` jumped own-shop play by **+3.96 blinds** (`9.83 → 13.79`, `README.md:62-65,95`). The shop still has no scored menu.

---

## 2. Route to the win rate

### Why the learned shop is currently stuck (code and data)

1. **Score blindness in `encode_joker`** (`scripts/rust_shop_view.py:135-164` **[as read]**): each joker row exposes only static fields (`mult + t_mult`, `x_mult`, `t_chips + bonus`, `extra`, cost, edition, position) plus an 8-dimensional `key_emb` (`scripts/shop_head.py:59,89`). Synergy and copying jokers like Blueprint, Brainstorm, Sly, Supernova, Scary Face and Shoot the Moon look like 0-mult / 0-chips / 1.0-xMult blanks, while flat early-game jokers like Popcorn (+20 mult) and Ice Cream (+100 chips) light up. With only ~1.6 Blueprint buys per 100k training steps (`notes/decisions/rust_port/shop26/stageC/c1/c1_result.md:101`) and ~9,500 episodes per 1M-step lane, PPO cannot learn 150-joker scoring interactions from sparse blind rewards.
   - **Direct proof from Round 33 `(b1)` (`RAO1C`, 15,000 certified games) [recomputed]:** Across 3,867 R trades, 3,616 survived the next blind (`row.blinds >= next_blind_no`, 93.5%). Among survivors, the agent sold **781 (21.6%) at the very next shop** (`removed_visit == visit + 1`) and **1,929 (53.3%) eventually** (`1,930 / 3,867 = 49.91%` overall, matching `advisor/round33_result_review_sol.md:56`). For **Blueprint** specifically (`166` bought by R, `162` surviving the next blind), the agent sold **88 (54.3%) at the very next shop** and **134 (80.7%) eventually**. On the three slot-1 copies (`p1`), **94.9% (372/392)** of agent shop sales of R buys were immediately followed by an agent joker purchase in the same visit; across all 15 copies, the top jokers bought right after selling an R buy at the next shop were **Gros Michel (48), Abstract Joker (44), Blue Joker (43), Banner (36), Popcorn (36), Swashbuckler (33), Ice Cream (32), Half Joker (31), Misprint (25)**. The network literally throws away score-checked upgrades (including Blueprint) for flat-stat jokers.
2. **Full-slot offer blindness in `ShopHeadPolicy`** (`scripts/shop_head.py:24-29,113-122` **[as read]**): at 5/5 jokers (**77% of P game ends**, `shop26/stageC/closeout/failure_facts.txt:50`; **85% of Ante 4–6 exits**, `advisor/round33_lever_sol_r1.md:19`), jackdaw drops `BuyCard` for offered jokers from the action table. Consequently, `encode_joker` never runs on offered jokers at full slots; the head sees them only through `obs["shop_item"]` (`encode_shop_item`, 9 columns with no mult/chips/extra, `scripts/rust_shop_view.py:183-200`) pooled across all shop items (jokers, vouchers, boosters) into a single 16-dim sum + 16-dim max vector (`offer_pool`). This explains why Stage C's copier teacher reached 0.73–0.82 fitting agreement on `buy` rows (where `BuyCard` exists) yet collapsed to 0.025–0.166 on held-out `P(sale)` (`failure_facts.txt:24-26`).

### Training, evaluation stack, and path to beating `LHF2RR78AOa4`

- **Trained agent:** New +1M-step PPO continuations of `shop13c_s{1,2,3}` (fresh PPO seeds clear of `seed_slots.tsv`, AO1 at shop exits in training as in Stage C, migrated from 62 to 67 `shop_actions` columns with zero-initialized new weights following `scripts/shop08_migrate.py` so step 0 is bit-identical to `shop13c`; no reward change).
- **Control:** Matched plain +1M-step continuations of `shop13c_s{1,2,3}` with the exact same PPO seeds, AO1 in training, and unmodified 62-column obs v2.
- **Stage 1 (cheap learned-only screen) & Stage 2 (learned-only verdict):** Evaluated greedy in **`AO1C`** (own hands, own shop, AO1 reorder at Antes 1–8) with copies as the statistical unit. Why start in `AO1C`? Because `AO1C` costs **~5.3–8.5 worker-s/game** versus **117.3 worker-s/game** for `LHF2RR78AOa4` (`round29/panel/README.md:76`), making a multi-copy training verdict affordable within 30 Mac hours while directly testing whether the learned shop improved.
- **Stage 3 (headline route to beat `LHF2RR78AOa4`):** Unlike Round 33's pure R-exit teacher (which only copied what RR78 already does at Ante 4–6 exits), `shop_score` directly improves four shop decisions that `LHF2RR78AOa4`'s RR78 **does not make**:
  1. **Keeping RR78's own buys:** Recomputed from committed baseline logs (`data/shop25_rr_964000/shop_baseline/*/rr_track.csv.gz` and `data/round27_rr78_966000/shop_baseline/*/rr_track.csv.gz` **[recomputed]**), even inside the headline stack the fixed `shop13c` copies sold **23.6% (743/3,154)** of RR's buys in `LH2RRAOa4` (`7.5%` at the next visit) and **23.8% (380/1,595)** of RR78's buys in `LH2RR78AOa4` (`8.5%` at the next visit). Leave-one-out scores directly show the network why those jokers should not be sold.
  2. **Antes 1–3 upgrades:** RR78 is off in Antes 1–3; a stronger early board enters Ante 4 with higher score and more cash.
  3. **Multiple upgrades per visit and non-RR buys:** RR78 executes at most one trade at shop exit; the network can buy/swap freely mid-visit when `best_swap_gain` is positive.
  4. **Informed rerolling vs saving:** Seeing `cur_score / next_target` and `cur_score / boss_target` lets the network stop wasting cash on blind rerolls when already strong (or right before RR78 hits its $25 floor: in `b2w12` slot-1 copies, the agent rerolled earlier in the same visit before **34.5%** of RR78's floor stops **[recomputed]**).
- After Stage 2 passes, pre-named treatment copies (one per lineage, never cherry-picked by fresh win rate) are tested head-to-head against the three fixed `shop13c` finals in **`LHF2RR78AOa4`** (keeping AO, *not* AO1, in the baseline stack; requiring a new LHF route admission per the hard constraints), with **paired win rate** as the primary endpoint, followed by confirmation on the 300-deal panel (`100000–100299`).

---

## 3. Feasibility (before anything is built)

### Recomputed Round 33 `(b1)` and `(b2)` facts (handling the 158 unplayed games)

Because Round 33 prereg section 10 routes this council to start from `(b2)` and RRL's facts, we first recomputed all `(b2)` (`~/balatro_backup/from_mac/round33/out/b2w12/ckpt/*.jsonl.gz`) and `(b1)` (`out/b1/ckpt/*.jsonl.gz`) readouts against C2-O (`~/balatro_backup/from_mac/shop26c/c2o/c2o/c2o_m*/ckpt/*.jsonl.gz`) **[recomputed]**.

- **Status of `(b2)` (`RR78AO1C`, 15 copies × `939000–939499`):** **Unresolved** under Round 33's frozen plan (`capped.json`: time cap hit at 5,400.015 s with 7,342 of 7,500 games; I4 never ran). All `(b2)` figures below are descriptive facts only. As a sanity check, all **1,480 / 1,480** no-action `b2w12` games matched C2-O on `blinds` and `won` (0 mismatches **[recomputed]**).
- **Handling the 158 missing games (selection-bias check) [recomputed]:** All 158 missing games belong to **one single trailing copy, `shop26c2p5_s3+ov2`**, across its 12 in-progress parts (`8of20` through `19of20`, which had 2–20 of 25 games written when the 12 workers stopped). **14 of 15 copies (7,000 of 7,000 games) are 100% complete with zero missing games.** Because workers process deals sequentially within a part, at most 12 of the 158 games were actively running at the cap (potentially longer games); the other 146 had never started. In C2-O, the 158 missing games had mean blinds **14.778** vs **14.700** for the 7,342 completed games (C2-O seconds 5.56 vs 5.21); in `b1`, they had **14.892** vs **14.952** (`b1 − C2-O` +0.114 vs +0.252, consistent with `p5_s3`'s lower `b1` gain of +0.140).
  - On the **14 complete copies (7,000 games, zero missing-game bias)**: `RR78AO1C − C2-O` = **+0.6630 blinds**; `RR78AO1C − RAO1C` = **+0.4073 blinds**; wins **190 (2.71%)** vs `RAO1C` **133 (1.90%)** vs `C2-O` **109 (1.56%)** (+74% relative wins).
  - Across **all 15 copies (7,342 matched games)**: `RR78AO1C − C2-O` = **+0.6500 blinds** (copy-level SE **0.0376**, `s_w = 0.1457`, lineages s1 +0.709 / s2 +0.590 / s3 +0.651; positive on all 15 copies, +0.438 to +0.914); `RR78AO1C − RAO1C` = **+0.3992** (SE **0.0331**); wins **198 (2.70%)** vs `RAO1C` **142 (1.93%)** vs `C2-O` **117 (1.59%)**.
  - **Missing-game sensitivity bounds over 7,500 games (2.11% missing):** assuming 0 difference on the 158 missing games gives **+0.640**; assuming an adverse **−2.0 blinds** on every missing game gives **+0.598**; assuming an extreme **−5.0 blinds** gives **+0.535**; even assuming 0 blinds beaten on all 158 missing games gives **+0.329**.
- **Wording (T1):** These figures are **the total effect of adding R (`+0.2373`) or RR78 (`+0.650`, unresolved) to these fixed AO1C copies on these spent deals**, not a forecast for a trained network.
- **Additional `(b2)` operational readouts [recomputed]:**
  - Act rate: **79.84%** (5,862/7,342; per copy 74.4%–83.2%).
  - Rerolls: **8.96/game** ($51.49/game). Swaps: **6,422** (0.875/game): `k=0` = 1,846 (Antes 4–6: 1,683; Antes 7–8: 163), `k≥1` (post-reroll) = **4,576** (Antes 4–6: 4,449; Antes 7–8: 127; 71.3% of swaps follow a reroll).
  - Stops: **66.46%** `floor` (36,982/55,648), 17.9% `cash_joker`, 11.5% `swap`, 1.1% `cap5`, **0 failures, 0 guards**.
  - Undo rate in `b2w12`: **28.50%** ever sold (1,830/6,422), **10.76%** within 1 blind (691/6,422; **11.2%** among next-blind survivors: **18.1%** for `k=0`, **8.4%** for `k≥1`).
  - Cash & agent rerolls (`p1`, 1,500 games): median shop-entry cash drops from **$75→$39** (Ante 5), **$94→$39** (Ante 6), **$121→$39** (Ante 7), **$141→$52** (Ante 8). The agent rerolled in the same visit before **33.1%** of RR firings and **34.5%** of RR floor stops ($4.99 mean spend on those 2,724 floor-stopped visits).
  - Cost & spread: `rr_seconds` = **3.111 s/game**; total `seconds` = **8.809 s/game** (higher than Opus r2's 2.75 s and 7.0 s estimates). Within-lineage copy sd at 500 deals = **0.2044 blinds**.

### Why RRL CANNOT be reopened from `(b1)` + `(b2)`

Round 33 prereg section 10 requires a **measured forecast of about +0.17 blinds** to reopen RRL. The `(b1)` and `(b2)` facts fall short on both effect and cost:
1. **Effect ceiling from measured conflicts < +0.17:** Even eliminating **100%** of `b2w12`'s next-visit undos (685 trades ≈ 9.3% of games × ~0.70 blinds descriptive undo gap from `b1` = **~+0.065 blinds/game**) *plus* eliminating **100%** of pre-RR agent rerolls on floor-stopped visits (~$9.06/game → ~1.5 extra RR rerolls × ~0.0445 blinds/RR-reroll = **~+0.068 blinds/game**) totals only **~+0.13 blinds/game** at 100% capture—with zero evidence that +1M PPO captures it (Stage C O with AO1 in training was `−0.030`, CI `[−0.181, +0.122]`).
2. **Cost breaks the 30-hour cap even at `n = 15/arm` [recomputed]:** At `b2w12`'s measured `rr_seconds = 3.111 s/game`, serial RR78 inside a ~9,500-episode training lane adds **~8.2 h/lane** (total ~8.5–8.8 h wall time per lane). Even 15 treatment lanes (4 parallel) need **~35.2 Mac h for training alone** plus ~4.9–6.1 h eval = **~42–43 active Mac h**; `n = 24–30/arm` (needed for +0.17) costs **~64–87 active Mac h**, plus `native/` edits (`native.rs:210` currently rejects every scripted action except `SwapJokersLeft`).

### Feasibility of the recommended lever (`shop_score`: Scored Shop Menu)

- **Exposure [recomputed from `failure_facts.txt:40-47`, `b1`, `b2w12`]:** C2-O P copies average **14.62 shop visits per game** across Antes 1–8 (`438,611 / 30,000`). In `b2w12`, score-checked upgrades and rerolls acted in **79.8% of games** (`+0.650` blinds, `+74%` relative wins on fixed AO1C copies). In `b1`, R alone found upgrades in **22.7% of games** (`3,406 / 15,000`) at Antes 4–6 exits, and the agent undid **21.6%** of surviving buys at the very next shop (**54.3%** of Blueprints). Unlike Round 33's static offline teacher (capped at 160/900 qualifying Ante 4–6 exits), `shop_score` provides a live signal at **every shop decision in every game** (Antes 1–8: buys, sales, swaps, rerolls).
- **Detectable effect & power (newly trained copies as the unit) [recomputed, exact noncentral-t quadrature in `power_cost.py`, equal-lineage `df = 2n − 6`, two-sided `α = 0.05`, 80% power]:**

  | Copies per arm (`n`) | MDE at `sd = 0.201` (Stage C) | MDE at `sd = 0.2283` (C2-O 939) | MDE at `sd = 0.233` (R33 gate 4 floor) |
  |---:|---:|---:|---:|
  | 15 | 0.214 | 0.243 | 0.248 |
  | 18 | 0.194 | 0.220 | 0.225 |
  | 24 | 0.166 | 0.189 | 0.193 |
  | 30 | 0.148 | 0.168 | 0.172 |

- **Plausible effect vs MDE:** Adding score-checked trades + rerolls to fixed AO1C copies added `+0.650` blinds (`b2w12`, descriptive, unresolved) and R alone added `+0.2373` (`b1`, certified), even while the agent undid 29%–50% of those buys. If giving the network these public board-score features lets PPO capture **35%–60%** of that score-checked shop headroom plus early-ante / retention gains, the plausible AO1C effect is **+0.25 to +0.45 blinds**—well above the **0.193–0.225 MDE** of `n = 18–24` copies/arm (even at the conservative `sd = 0.233` floor). Unlike RRL, this does **not** assume PPO magically discovers joker values from sparse rewards; it directly supplies the missing public scoring calculation (the exact mechanism that gave `run06` +2.69 blinds).
- **Training & evaluation cost within the 30 active Mac-hour cap [recomputed]:**
  - Plain +1M lane on Mac: Stage C ran 30 lanes in 5.7 h wall (`4.17` active h excluding pause, `advisor/round33_lever_sol_r2.md:29`), i.e., **~2.1–2.85 Mac core-hours/lane** (`~0.42 h` per 3-lane wave).
  - Rust shop scoring overhead: `native/crates/balatro_native/src/discard.rs` already runs 6-draw Monte Carlo `bounds::Scorer` evaluations on every hand step at ~1 core-s/game. Scoring 1 current board + up to 5 leave-one-out boards + up to 2–3 shelf joker boards (`≤9` boards × `K = 8–16` public hands, cached per distinct shelf, ~15–20 shelves/game) is comparable in work to `discard.rs`—projected **+1.0 to +2.5 Mac core-h/lane** (total **~4.0–5.5 core-h/lane**, capped hard at **6.0 core-h/lane** by K0) and **~6.5–8.0 worker-s/game** in AO1C evaluation (capped at **8.5 s/game**).
  - **Keep the 30 active Mac-hour verdict cap:** At the worst-case K0 ceiling (`6.0 core-h/lane` treatment, `2.85` control, `8.5 s/game` eval, 13 effective Mac cores), `n = 24/arm` on 1,000 fresh deals costs `16.3 h` training + `8.7 h` eval = **25.0 active Mac hours** (`~19.3 h` at `4.0 core-h/lane` and `6.5 s/game`). `n = 18/arm` costs **18.8 Mac hours** at ceiling. The 30-hour cap fits cleanly with margin.
- **Numeric kill thresholds for Step 1 (stated now; any one stops the lever):**
  1. **K0 (Speed & honesty, pre-training):** Rust scorer benchmark + 20k-step training spike projects **>6.0 Mac core-hours per +1M lane** OR AO1C eval **>8.5 worker-s/game**, OR any deck-order peeking / live-state mutation / step-0 migration parity failure.
  2. **K1 (Retention mechanism, `RAO1C` on spent `939000–939499`):** Treatment fails to cut the next-visit R-undo rate (among next-blind survivors; baseline 21.6% in `b1`) by at least **5.0 percentage points** pooled vs matched plain controls, OR fails to be lower than its matched control in all 3 lineages.
  3. **K2 (Active-upgrade mechanism, `AO1C` on spent `939000–939999`):** Treatment's own score-checked Ante 4–6 joker-swap rate (share of games where the agent itself completes a swap raising public board score ≥15% with positive LB) fails to beat its matched control by at least **+5.0 percentage points** in all 3 lineages.
  4. **K3 (Direction / plausibility, `AO1C` on spent `939000–939999`):** Equal-lineage pooled blinds difference (3 treatment copies minus 3 matched plain controls) is **below +0.15 blinds**. (Kill-only: passing K1–K3 admits Stage 2 and is *never* a blinds verdict; at a true zero effect, K3 alone rejects ~79% of runs and K1+K2+K3 together have <2% false-pass risk.)

---

## 4. First step and cost

**Step 1 is a two-part feasibility + 3-vs-3 mechanism screen before any full verdict spend:**

1. **Step 1a — Rust Scorer Spike, Honesty Check & Migration Parity (no full training):**
   - Implement the public-information cached shop scorer in `native/` (reusing `bounds::Scorer` + `combos::structural_combos` + AO1 ordering on scrubbed public deck, deterministic per-shelf RNG seed from public state only—never the deal or deck order).
   - Migrate `shop13c_s{1,2,3}` from 62 to 67 `shop_actions` columns (`shop08_migrate.py` pattern: zero-init new weights + zero-init linear shortcut to shop logit, bit-exact step-0 action match verified).
   - Run a **deck-permutation invariance test** (shuffling the undrawn deck must leave all 5 new columns bitwise identical), **Python-vs-Rust score parity** on 30 recorded Round 33 `(a)` shop states, and a **20k-step timing spike** on the Mac (and Linux fallback benchmark) to test **K0** (`≤6.0 core-h/lane`, `≤8.5 worker-s/game`).
   - **Cost:** **~0.2 active Mac h** (~0.5 Linux h), **<50 MB disk**.
2. **Step 1b — 3-vs-3 Mechanism & Direction Screen (only if K0 passes):**
   - **Train:** 3 treatment lanes (`shop_score` + AO1, +1M steps from `shop13c_s{1,2,3}`) and 3 matched plain controls (same parents, same fresh PPO seeds, plain 62-col obs v2 + AO1).
   - **Evaluate on spent deals (`939000–939999`, facts-only):**
     - `AO1C`: 6 copies × 1,000 deals = 6,000 games (tests K2 and K3).
     - `RAO1C`: 6 copies × 500 deals (`939000–939499`) = 3,000 games (tests K1, next-visit R-undo rate).
   - **Cost:**
     - Training: `3 × ≤6.0 + 3 × 2.85 = ≤26.6 Mac core-h` ≈ **~2.0 active Mac h** (at 13 eff cores; ~1.5 h at 4.0 core-h/lane). Linux fallback: ~7–9 h.
     - Evaluation: `9,000 games × ≤8.5 worker-s / (12 × 3,600)` ≈ **~1.8 active Mac h** (W=12, safe with Firefox open at 0.35 GB/worker; ~1.4 h at W=15). Linux fallback (W=8, ~2.6× Mac worker-s): ~7 h.
     - **Total Step 1:** **~3.5–4.0 active Mac hours** (Linux ~14–16 h), **~1.8 GB raw disk** (~0.25 GB after `finalize_panel.py`).
   - **Stop rule:** Any failure of **K0, K1, K2 or K3** kills the lever immediately and closes Round 34 with Step 1's facts.

---

## 5. What comes after (if Step 1 passes)

1. **Stage 2 — Fresh Learned-Only Verdict (`AO1C`, copies as the unit):**
   - **Cohort:** `n = 24` newly trained copies per arm (8 per lineage `s1/s2/s3`, fresh PPO seeds), or `n = 18/arm` if Step 1b's priced cost is near the 6.0 core-h/lane ceiling. Every lane runs +1M steps from `shop13c_sK` using the exact Stage C lane protocol (no resume; restart from parent on interruption).
   - **Fresh deals:** **`927000–927999`** (1,000 deals per copy, 48,000 games total for `n = 24/arm`). Ledger verified from `round33/facts/step1_facts.md` section 4 and `stageC_prereg.md` section 8: `927000–929999` is **unspent and unreserved**; `934000–938999` stays reserved, `944000–949999` held for AO2-vs-AO, `981000–982499` reserved for Round 29, `983000–985999` and `953000–955999` stay behind code guards.
   - **Verdict rule:** Equal-lineage difference of copy means (`df = 2n − 6`, two-sided `α = 0.05`). **HELPS** requires lower 95% bound > 0; advance to Stage 3 requires point estimate **≥ +0.20 blinds**, positive descriptive AO1C win difference, and persistence of K1/K2 shop mechanisms. MDE at `n = 24/arm` is **0.193** (`sd = 0.233`) / **0.166** (`sd = 0.201`).
   - **Cost:** **~19–25 active Mac hours** (`≤30 h` cap), **~9–10 GB raw disk** (~1 GB after `finalize_panel.py`).
2. **Stage 3 — Headline Baseline Comparison (`LHF2RR78AOa4`, separate freeze):**
   - Pre-name slot-1 treatment copies (one per lineage, never selected on fresh results) vs the three fixed `shop13c` finals in **`LHF2RR78AOa4`** (AO kept, AO1 kept out of baseline, new LHF route admission) on fresh deals **`928000–928999`** (1,000 deals × 6 copies = 6,000 games; ~15–18 active Mac h at 117.3 s/game; paired deal-level win-rate difference primary, blinds secondary).
   - If HELPS on fresh deals, confirm on the 300-deal panel (`100000–100299`) and update the baseline.

---

## 6. Review weight (process note rules 2 and 4; owner 26–27 Nov rules)

Round 33's five review/fix rounds (`round33/fix5_report.md`) were driven almost entirely by **custom driver, watchdog and resume-ledger plumbing** (`round33_run.py`, `round33_watchdog.py`), not core game logic. To finish Round 34 in days rather than a week:

- **Reuse existing Stage C launchers and panel runners** (`scripts/shop26c_mac_lanes.sh`, `scripts/rust_shop_panel.py`, `scripts/ao_check.py`, `scripts/finalize_panel.py`). Do **not** build a bespoke watchdog/resume state machine for Step 1 (a 4-hour Mac run needs only `nohup caffeinate`, `--out` resume, and the existing pinned host-id check).
- **Full fresh-Sol code review (at most 2–3 rounds; only Tier 1 normal-run defects block launch):**
  1. **Rust shop scorer honesty & parity:** public-deck scrubbing, deck-permutation invariance, zero live-state mutation, AO1 ordering, clean-clone regression (required because `native/` changes).
  2. **Model migration & obs-space contract:** `shop08_migrate.py`-style zip migration, step-0 exact identity to `shop13c`, Adam optimizer index alignment.
  3. **Step 1 gate script:** K1 undo rate, K2 upgrade rate, K3 equal-lineage blinds diff, deal admission.
- **One review round only (no second round unless a Tier 1 defect is found):** launcher script flags, manifest JSON types, logging/formatting, low-impact input validation.
- **Process rule 4:** Any probe-named fix under 10 lines goes to a single child (commits red test, then fix). Classify all findings by owner's tiers (Tier 1 normal run / Tier 2 crash-resume / Tier 3 cosmetic) so Tier 2–3 niggles never block a 4-hour Step 1 launch.

---

## 7. Alternatives ranked

1. **Scored Shop Menu (`shop_score`, recommended).** Attacks the proven root cause of both shop stalling and 50% R-undo rates (`run06` for the shop), has a clean route to `LHF2RR78AOa4`, fits the 30 h Mac cap, and has a 4-hour Step 1 with four hard numeric kills.
2. **Test-time RR78 sale-lock in `LHF2RR78AOa4` (best scripted fallback, Candidate 2b/5).** Directly bars the fixed agent from selling RR78-bought jokers (23.8% ever-sold / 8.5% next-visit in `Round 27` `LH2RR78AOa4` **[recomputed]**; analogous to Stage B's `Kk − Kf = +0.701` on Blueprints). Cheap paired test on fixed copies, but trains nothing and has modest ceiling (~+0.05–+0.12 blinds); keep as fallback if `shop_score` fails Step 1.
3. **Newer network (`shop26c P` or `shop19f`) inside `LHF2RR78AOa4` (Candidate 3).** Existing records already give partial evidence on AO: on the 300-deal panel (`data/jackdaw_0.2.3/per_seed.csv` **[recomputed]**), `shop19f` (9 copies, identical recipe to Stage C P) beat `shop13c` by `+0.246` blinds (SE `0.060`, 8/9 positive) and `2.30%` vs `0.89%` wins (though `shop13c`'s 0.89% panel wins is below its 1.57%–1.78% on `970000`/`910000`). No P copy has been run in `LHF2RR78AOa4`; worthwhile later as housekeeping, but trains nothing and costs ~15–49 Mac h at 117.3 s/game.
4. **R-in-the-loop PPO (Candidate 2a).** Even 100% elimination of `b1`'s next-visit R undos (`709 / 15,000` games × `0.70` descriptive gap) yields only `~+0.033` blinds/game (`~+0.05–0.06` across all ever-sold R trades)—undetectable by 15–30 trained copies/arm (MDE 0.17–0.25) while still needing `native/` edits and ~20–30 Mac h.
5. **RRL: RR78-in-the-loop PPO (Candidate 1).** Fails both the +0.17 measured-forecast reopening bar (optimistic 100% conflict upper bound ~+0.13) and the 30 h Mac cap (`b2w12` `rr_seconds = 3.111 s/game` puts even `n = 15/arm` at ~42–43 Mac h and `n = 24–30/arm` at ~64–87 Mac h).
6. **Boss-aware Ante 8 check or House refinement (Candidate 5).** Low exposure and low ceiling: `shop22` stopped at 24/450 exposure (Vessel/Acorn/Heart invisible to 1-hand scores), `Round 28` B1 flipped +1 net win in 1,850 deals, and Round 29's The House had only 13 new losses in 3,000 games (<0.1 pp headline win room).
7. **Cash-hoard / voucher / LH-in-training levers without board scoring (Candidate 4 other).** Every unscored spending rule (`shop05` AM, `shop14`–`shop16`, `shop19` AOV, `Round 28` B1, `Round 30` DC) was flat or harmful; LH-in-training costs ~270 core-h/lane (unaffordable).

---

## 8. Open risks

- **Feature ignored by PPO (`run10` risk):** `run10` gave PPO a 6-draw discard score feature; the network used it to change discards yet gained only `+0.07 ± 0.23` blinds (`README.md:98`). Here headroom is far larger (`+0.65` in `b2w12` vs `run10`'s `+0.17`), and K1+K2+K3 test both usage and direction in ~4 Mac hours before any verdict spend.
- **Rust scorer speed & `native/` build scope:** Changing `native/` moves the obs v2 digest (`public_view.digest()` covers `native/crates/balatro_native/src/*.rs`) and requires clean-clone regression (`AGENTS.md` minimum tests). K0 benchmarks speed first so a slow scorer stops before training. Keep all existing obs v2 routes untouched behind a new `--obs-version v3` (or `--shop-score`) flag so historical replays remain bit-exact.
- **One-hand scorer blind spots (growing, economy, and boss-specific jokers):** Like R, a one-hand board scorer undervalues growing jokers (e.g., Constellation, Hologram, Spare Trousers) and ignores Ante 8 boss gimmicks (Vessel, Acorn, Heart). Unlike a rigid scripted rule, however, `shop_score` is an *input feature* alongside `key_emb` and `encode_joker`, so PPO remains free to value growing/economy jokers above their immediate score delta.
- **Transfer from `AO1C` to `LHF2RR78AOa4`:** Stage 2 trains and evaluates with network hand play and AO1; transfer to LHF hand play and AO (Antes 3–8) is unmeasured until Stage 3. Stage 3 keeps AO (not AO1) in the baseline stack and requires its own LHF admission.
- **Joker reorder constraint:** Every arm in Steps 1–3 keeps a joker reorder (`AO1` in learned-only `AO1C`/`RAO1C`, `AO` in baseline `LHF2RR78AOa4`); `tests/test_ao_rule.py` and `ao_check.py` remain enforced.

LEVER: Add a public-information scored shop menu (`shop_score`: cached Rust board-score, leave-one-out, and best-swap features on `obs["shop_actions"]`) for a +1M-step PPO continuation of `shop13c` with AO1, starting with a Rust speed/honesty spike (K0) and a 3-vs-3 mechanism screen on spent deals `939000–939999`.
KILL: Stop if the spike projects >6.0 Mac core-hours per +1M lane or >8.5 worker-s/game in AO1C (or fails deck-permutation honesty or step-0 parity), or if the 3-vs-3 screen on spent `939000–939999` fails to cut the next-visit R-undo rate by >=5.0 pp pooled and in all 3 lineages, fails to raise the agent's own Ante 4–6 >=15% joker-swap rate by >=5.0 pp in all 3 lineages, or scores <+0.15 pooled AO1C blinds over its matched plain controls.
