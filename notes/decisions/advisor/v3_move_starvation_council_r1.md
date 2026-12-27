# Council Round 1 Synthesis: Move / Joker Starvation & Path to 50%

**Date:** 27 Dec 2026  
**Protocol:** `pstack: sharpen` + `tstack: council` (3 independent read-only delegates on 3 flagship providers at high reasoning effort; `V3_CONF_1` / `V3_CONF_2` strictly untouched; zero repo edits during council).

## Council Roster & Confidence Scores

| Delegate | Provider / Model | Diagnosis Confidence | #1 Fix Confidence (Anti-Starvation / Win Rate) | Thread |
|---|---|---:|---:|---|
| **GPT-6.3 Astra** | `codex` / `gpt-6.3-astra` (`high`) | 8/10 (math 10/10) | 7/10 anti-starvation · 4/10 WR gain | [Council R1 (GPT-6.3 Astra)](t3-thread://v2/577113d0-e720-42ff-9257-38decc4b23bc/thread:delegated-task:command%3Amcp%3A52b594ea-6609-4607-89eb-ed2b85a2ec60%3Adelegate-task%3Av3-move-starvation-council-r1-astra63) |
| **Claude Opus 5.6** | `claudeAgent` / `claude-opus-5-6` (`high`) | 8/10 | 6/10 3/3 active · 3/10 beat 39.9% | [Council R1 (Claude Opus 5.6)](t3-thread://v2/577113d0-e720-42ff-9257-38decc4b23bc/thread:delegated-task:command%3Amcp%3A52b594ea-6609-4607-89eb-ed2b85a2ec60%3Adelegate-task%3Av3-move-starvation-council-r1-opus56) |
| **Gemini 4 Neon** | `antigravity` / `gemini-4-neon` (`high`) | 9/10 | 8.5/10 anti-starvation | [Council R1 (Gemini 4 Neon)](t3-thread://v2/577113d0-e720-42ff-9257-38decc4b23bc/thread:delegated-task:command%3Amcp%3A52b594ea-6609-4607-89eb-ed2b85a2ec60%3Adelegate-task%3Av3-move-starvation-council-r1-neon4) |

---

## 1. Unanimous Root-Cause Verdict (3 / 3 Agreement)

All three delegates independently inspected the 12 move/entropy/anchor/capacity campaigns, raw checkpoints, and `scripts/v3_policy.py` / `v3_metal_train.mm` / `v3_buffer.py` and converged on the **exact same four-part mechanism**:

1. **`H_eff` pushes move entry strictly downward with zero recovery force:**
   - Because `H_eff = (1 - p_move) * H_real` excludes entropy over the move choice itself, its exact gradient on move-entry logit `u_m` is `-τ · p_m · (1 - p_M) · H_real` (verified to `3.25e-12` by Astra and directly probed on `synergy s1` by Opus and Neon).
   - That gradient is **always negative** whenever ordinary-action entropy `H_real > 0`, and vanishes as `p_m -> 0`. Combined with Adam's per-weight normalization over the 64 constant-row entry weights (`kind == 1` emits `[1, 0, ..., 0]`), early training drives `p_m` down by 1,000×–10,000× in the first `5M` steps (`4.66% -> ~5e-6`, absorbing near `1e-8`).
2. **Why `--jmove-anchor` killed `MoveJoker` `0/3` in `v3_synergy_stack` (vs `15/15` active unanchored 128-wide `ent100` copies, Fisher `p ≈ 0.001`):**
   - In unanchored runs (`ent100`, `arm_t`, `v3_hand_moves`), `slot_head(SiLU)` pushed hand-play move odds near zero within `0.5M` steps — **accidentally shielding the shared `move_out` head from `SelectingHand`'s massive `3.8–5.9 nat` `H_eff` tax** (`-0.11` to `-0.18 σ`) while leaving wide log-odds variance (`sd = 5.8–15.9`) in **Shop** (`H_real ≈ 0.9`) and **Blind Selection** (`H_real ≈ 0.03–0.16`).
   - Turning on `--jmove-anchor` flattened log-odds across every state (`sd` dropped to `0.69–1.14`) and forced `4.66%` joker-move probability into `SelectingHand`, delivering **79% of the total downward `H_eff` gradient** (`16.7×` higher than unanchored) into the shared `move_out` head and killing Shop + Blind Selection moves too.
3. **Major monitoring blind spot uncovered (Astra + Opus): Blind Selection was missing from diagnostics:**
   - Reconstructing move phases from raw `V3_DEV` records showed the strongest historical movers did most of their joker reordering at **Blind Selection**, not Shop: `jm_silu_200m s1` (`46.3%` WR: `4,177 / 4,202` moves at Blind Selection), `ent100 s1` (`2,765` Blind Selection + `2,353` Hand vs `1` Shop), and `entmv015 s3` (`2,554 / 2,623` = `99.9%` at Blind Selection). `diag/p_move_*` in `scripts/v3_train.py` never logged Blind Selection.
4. **Sub-step discount (`0.997^3`) taxes discovery when `V > 0`, and rewards stalling when `V < 0`:**
   - Neutral 3-step moves lose `~0.9%` of continuation value (`~ -0.024` TD at `V ≈ +2.70`), while critic swap noise (`|V(swap)| ≈ 0.066–0.105`) is 2–4× larger.
   - On losing blinds where `V < 0` (`33.8%` of last-hand states), `0.997^3 V - V = +0.009 |V| > 0` pays positive advantage to stall once `H_eff` decays late in training (`ent_floor s3`: `48.5` lost-blind extra steps; `hm_fork100m s3`: `14.4`).
5. **Unrecorded finding in `v3_hand_moves_fork100m` (Neon 4):**
   - Its old detached `stop_grad(lse_real)` bug blew `SelectingHand` `lse_real` up to **`3,021,538` (max `5.36M`) on `s1` (`12.1%` WR)**, `3,334` on `s2`, and `1,808` on `s3` — explaining `s1`'s collapse beyond fresh-Adam shock.

---

## 2. Unanimous #1 Pure-RL Fix (Zero Scripts, Zero Strategy Rewards)

All three delegates independently proposed the **exact same primary fix**:

- **Add a small Reverse-KL / Cross-Entropy exploration prior on the move-entry gate** (`-κ · D_KL(π₀ || p_gate)` / `β · CE(p₀, p_move)`), keeping exact differentiable anchoring (`a7c7713f`), existing masks, and `γ_sub = 0.997`:
  - **Gradient on move entry:** `+β · (p₀ − p_move)`.
  - **Why starvation stops:** As `p_move -> 0`, the upward pull does **not** vanish — it stays constant at `+β · p₀` (`~2–4 × 10⁻⁴ >> ε_Adam`), holding rare-state sampling alive (`~0.1–1%`) instead of collapsing to `1e-8`.
  - **Why fidget loops stay dead:** Whenever `p_move > p₀`, the pull turns negative (`β(p₀ − p_move) < 0`) even when `H_real -> 0` late in training, and Astra's repeat-move refinement sets `π₀ = (1, 0, 0)` on `moves_this_step > 0` so there is zero pressure to chain moves.
  - **Purity check:** Names an action family's generic exploration floor only — zero scripts, zero game-state conditions, zero strategy reward terms.

### Where the Delegates Differed Slightly (Settled by Fast Prototypes, Not Overnight Runs)

| Design Question | Astra 6.3 | Opus 5.6 | Neon 4 | How to Settle Quickly |
|---|---|---|---|---|
| **Prior strength `(β, p₀)` & repeat-move prior** | `κ = 0.04`, `π₀ = (0.985, 0.010, 0.005)` first entry, `(1, 0, 0)` repeat | `β = 0.01`, `p₀ = 0.02` (decay `β -> 0.002` after `100M`) | `β = 0.02`, `p₀ = (0.015, 0.010)` + phase-indexed entry bias | Paired `5M` prototype + Opus's `10M` dead-copy revive test (`synergy s1/s2` at `100M`) |
| **`slot_head` zero-mean centering** | Do NOT run alone (doesn't fix negative `H_eff` gradient) | Do NOT run alone (same reason) | Stack ONLY *after/with* Fix #1 (also unlocks Verdant Leaf `SellJoker` + held Tarots) | Run as Stage 2 (`5M` check) only after Fix #1 passes Stage 1 |
| **Keep `MoveCard` (`--hand-moves`) in the main overnight stack?** | Keep optional; separate in-hand vs pack metrics (`hm_fork100m` had only `11` score-improved plays across `1,000` games) | **Drop `MoveCard`** from the main stack for now (`0.011` improved plays/g, `s3` `33.2%` vs inactive `s2` `34.7%`) | Test in `5M` prototype with `substep_gamma = 1.0` vs `0.997` | **Owner product/scope call** (whether to drop `MoveCard` for now or keep testing it in the unified stack) |
| **What breaks `40% -> 50%` Red Deck next?** | Order-sensitive entity/critic features + auxiliary win prediction | **Late-ante training starts (`Antes 5–8`, owner call)** + critic targets / modest `γ = 0.995` | Strip `11,520` zero-padded menu inputs (`73.2%` of actor params) + held-joker `key_emb` + `γ = 0.995` / `n_steps = 2048` | Run `20M` ceiling-breaker screen *after* locking in a healthy `~40%` backbone |

---

## 3. Already-Falsified Ideas (Do Not Repeat)

- **Running `slot_head` centering alone** (leaves negative `H_eff` gradient intact -> still starves).
- **163k-step prototypes for move survival** (passed in `v3_synergy_stack`, then collapsed `10,000×` by `5M`). Minimum gate is **`5M` steps** (`~3.5 min`).
- **Untaxed `H_real` + `γ_sub = 1.0`** (`jm_softsign` `2.03%`, `302.5` moves/g).
- **Lowering initial `ent_coef` (`0.030 -> 0.020`)** (`v3_jm_silu_ent_floor` `28.43%`, killed `SellJoker`).
- **Naive `(256, 128)` widening at `lr = 3e-4`** (`v3_jm_silu_cap256` `26.60%`, EV unchanged at `0.787`).
- **Warm-starting with fresh zeroed Adam** (`v3_hand_moves_fork100m` `26.67%`).
- **More steps alone (`300M`)** (`ent100_300m` `38.10%` vs `39.90%`).
