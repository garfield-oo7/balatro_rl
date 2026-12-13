# Gemini 4 Neon — Practical Plan for the `balatro_rl` v3 Reset (December 2026 – January 2027)

*Prepared under the owner's fixed decisions: fresh from-scratch networks making every decision (no new test-time scripts like `LHF` or `RR78`), no GPT/Sol reviewer, MacBook only (M5 Pro, 15 cores, 24 GB RAM, CPU) at night only (~8–9 hours/night, owner approval before each launch), zero strategy terms in the reward, public information only in observations, and scripted joker reorder (`AO`) kept in every arm.*

---

## Summary

- **Stage the reset in two passes instead of building everything before training:** Run **`v3.0` first (Weeks 1–2)** on a fast small MLP (`[64, 64]` or `[128, 128]`) with `obs v3`, restored/un-truncated actions, long credit horizon (`gamma=0.998, gae_lambda=0.98`), loophole-proof skip-neutral reward, a pooled shop-aware critic, and `AO1` active from step 0. That puts real runs on the Mac by **13 Dec** and finishes **3 copies × 20–30M steps in ~1.5–2 nights (estimate)** while you build **`v3.1` (entity-centric actor-critic + hand size > 8)** during daytime in Weeks 2–3.
- **Measured Mac compute math:** The repo measures `786–821 steps/s per lane` with **3 lanes side by side** on the native Rust 64×64 MLP (`notes/decisions/handoff.md:1372`, `notes/decisions/rust_port/shop19/facts/stream.md:48`), slowing to `~487–667 steps/s per lane` when Python `JokerOrderLayer` runs (`README.md:93`, `notes/decisions/rust_port/shop26/stageC/c2o/c2o_result.md:12`). No Mac native benchmark exists for larger/entity networks; at an **estimate of 250–350 steps/s per lane (3 side by side)**, **3 copies × 30M steps take 3–4 nights total** (all 3 copies finish together) using clean nightly checkpoint-and-resume. Plain `AO` evaluation runs at `~140–160 games/min` (`README.md:81, 93`), so 3 copies × 1,000 deals takes only **~20–45 minutes**.
- **Minimum attribution without wasting nights:** Keep just three lean controls across Dec–Jan: (1) historical anchors (`shop13c + AO` ~2% fresh wins, `LHF2RR78AOa4` 3.50% fresh wins, zero nights); (2) **Ablation A (`v3.0-myopic`)** reverting only `gamma=0.99, gae_lambda=0.95` and legacy reward (1–2 nights); (3) **Ablation B (`v3.1` vs `v3.0`)** built into the sequence (isolates entity architecture on identical obs/actions/reward); plus **Ablation C** (mixed late-ante starts on vs off) in Week 5.
- **Key design choices:**
  - **Critic & shop:** Skip handcrafted summary scalars; feed a **lightweight pooled `shop_actions` + held-joker embedding** directly into the critic from `v3.0` onward (fixes Booster Pack blindness at ~2–5% runtime cost, *estimate*).
  - **Skip-neutral reward (zero strategy terms, loophole-proof):** Pay `+1.0` per blind-ladder slot crossed *only when a blind is beaten* (`s - prev_credited_slot`, so skipping pays `0` immediately — preventing skip-skip-die farming — and beating the next blind catches up the skipped slot's credit), keep `r_ante = +1.0`, raise `r_win = +25.0`, set `r_step = 0.0`, and enforce `max_shop_actions_per_visit = 30`.
  - **AO & swaps:** Run `AO1` (Antes 1–8) inside training from step 0 (trimming `JokerOrderLayer`'s unnecessary JSON snapshot decodes) and **keep joker swaps masked** (`shop08r` proved unmasked swaps caused 33–41% immediate undos, `README.md:70`).
  - **Judging & reviews:** Use fresh `1100000+` dev deals and untouched `1200000+`/`1300000+` confirmatory blocks; gate on **win rate** (`run/won`); replace Sol with **5 automated invariant tests + 1-round tiered review (blockers only)**.
- **Milestones *(estimates)*:** By **3 Jan**, pure `v3.0` + `AO1` should clear **5–10% win rate** (matching/beating slow `LHF2RR78AOa4`'s 3.5% with active Voucher/Pack/Tarot play); if it stays **< 3%**, trigger a pre-PPO behavioral-cloning warm-start in Week 5. By **31 Jan**, confirm 6 independent copies of the best `v3.1` recipe on untouched deals targeting **15–30% win rate** (pure network + `AO1`, ~150× faster than `LHF2RR78AOa4`).

---

## Acknowledgments of Your Corrections (Built Into This Plan)

All seven corrections from your check are incorporated directly into the design below:
1. **Death usage:** `c_death` was used **1 time** (not 0) in 900 baseline panel games; the other deck-building Tarots (Justice, Chariot, Devil, Magician, Empress, Hierophant, Tower, Hanged Man, Immolate) are 0.
2. **Discount half-life:** `gamma = 0.99` alone gives a reward half-life of **~69 steps** (`ln(0.5) / ln(0.99) = 68.97`), while `gamma * gae_lambda = 0.99 * 0.95 = 0.9405` gives the **11.3-step** GAE trace half-life. Even 69 steps is short for 150–250 step wins (`0.99^150 = 22%`, `0.99^200 = 13%`), whereas `gamma = 0.998` preserves `74%` at 150 steps and `67%` at 200 steps.
3. **`r_step = -0.02` scope:** `RunWrapper.step` (`scripts/balatro_wrappers.py:218, 379`; native twin `native/crates/balatro_native/src/obscompat.rs:78, 496`) charges `-0.02` on **every** non-scripted agent step, not only shop moves. The shop distortion is *relative*: taking 5 extra shop moves (`BuyCard`, `OpenBooster`, `PickPackCard`, `UseConsumable`, `Reroll`) pays `-0.10` extra immediate penalty compared to leaving immediately via `NextRound`.
4. **Entity network runtime:** The 10–15 Mac hours per 30M copy figure was for the `64×64` MLP; a 2–3× slower entity network is **~23–34 Mac hours per 30M copy (estimate)** — i.e., **3–4 nights** per 3-copy wave when 3 copies run side by side (see Section 2).
5. **Skip penalty:** `r_blind = +1.0` is paid only when leaving `selecting_hand` without losing (`scripts/balatro_wrappers.py:382-384`, `native/crates/balatro_native/src/obscompat.rs:511-514`), so exposing skip tags without fixing the reward still punishes skipping by `-1.0` directly (fixed in Section 5).
6. **Pointers for your verification of `DiscardsLeftMemo` and Gate F:**
   - **`DiscardsLeftMemo`:** `native/crates/balatro_native/src/discard.rs:39-64, 76-77`, `scripts/rust_view.py:151-168`, and `scripts/public_view.py:396`. `value` starts as `None` on `reset()`, returns `default=0` via `get(0)`, and updates *only* inside `before_step` when `action_type == PLAY_HAND_TYPE` (`0`). Thus before the first `PlayHand` of an episode (Ante 1 Small Blind) — and at the start of any blind following a blind whose last `PlayHand` had 0 discards left — `_memo_value(memo) <= 0` trips `Gate::Memo` and zeroes `menu_discard` and `menu_discard_ratio`.
   - **Gate F:** `scripts/public_view.py:8-11, 138-140, 312-318, 365-377`. `gate_f(game)` checks only `str(b.key) in GATED_BOSSES` (`bl_wheel`, `bl_house`, `bl_mark`, `bl_fish`), ignoring `b.disabled` and whether any card is currently face down, and zeroes `HIST`, `PROXIMITY`, `OUTS`, and `hand_summary[28:45]`. *(Important honesty nuance for `obs v3`: when cards ARE face down under those four bosses, we must NOT compute draw-pile tallies from `game.deck` alone — that would leak the face-down cards by subtraction! Instead, compute tallies over the public "unseen pool" `deck ∪ face_down_hand_cards`, the exact public view `LHF` already used in Round 29, `README.md:90`.)*
7. **`shop13l` verdict:** `shop13l` (21 vs 8 panel wins in 900 games) was judged on `mean_blinds` (`+0.084 ± 0.333`, `NO MEASURED READING`, `README.md:75`), not on win rate.

---

## Detailed Answers to Your 9 Questions

### 1. Order of Work: What to Build First, What to Train First

Split the v3 reset into **two staged releases** (`v3.0` → `v3.1`) rather than spending 3 weeks coding everything before the first training night.

**Before the FIRST training run (`v3.0`, Week 1 — target launch: Sunday 13 Dec):**
1. **Change #7 & #8 (Process — Day 1):** Freeze `shop13c + LHF2RR78AOa4` strictly as a historical benchmark (`3.50%` fresh win rate, `README.md:90`). Switch immediately to the lightweight exploratory track + automated invariant checks (Section 8).
2. **Change #5 (Clean from-scratch trainer & nightly resume — mandatory prerequisite):**
   - **Real code gap found in `scripts/train_ppo_baseline.py:910-929`:** The fresh-training branch (`else:`) only instantiates `"MultiInputPolicy"` or `ScoredMenuPolicy` — it currently **cannot** build `ShopHeadPolicy` from scratch without `--init-from` (`ShopHeadPolicy` was only ever migrated from `ft01` via `scripts/shop_head.py:182-199`). Wire clean from-scratch policy creation first.
   - Expose `--gae-lambda` (currently missing from `build_parser()`, `scripts/train_ppo_baseline.py:421-527`), linear/cosine LR decay, and annealed `ent_coef`.
   - Fix silent CLI flag drops on `--resume`/`--init-from` (`scripts/train_ppo_baseline.py:888-896`) so any unsupported override raises an error instead of silently doing nothing.
   - Assert `(n_envs * n_steps) % batch_size == 0` (fixing the legacy `5 × 512 = 2,560` vs `1,024` tail-batch bug, `scripts/shop26c_mac_lanes.sh:117, 120`).
   - Make **nightly `--resume` exact**: persist per-env `episode_count` (fixing deal replay on restart at `native/crates/balatro_native/src/env.rs:206`), `VecNormalize` running stats, and optimizer/LR schedule state so pausing at dawn and resuming the next night is seamless.
   - Keep **`AO1` active in training from step 0** (`scripts/joker_order_layer.py:76-185`, trimmed to avoid unnecessary JSON decodes — see Section 6).
3. **Change #4 (Horizon, return normalization, skip-neutral reward — ~1 day):**
   - `gamma = 0.998`, `gae_lambda = 0.98`, `VecNormalize(norm_obs=False, norm_reward=True, clip_reward=10.0)` (normalizes the scale of returns so the critic handles both `+1` blind progress and `+25` win bonuses smoothly without gradient spikes).
   - Skip-neutral, loophole-proof slot-progression reward and `r_step = 0.0` with `max_shop_actions_per_visit = 30` (Section 5).
4. **Change #3 (`obs v3` public-only — ~2–3 days in Rust + Python):**
   - Upcoming ante Boss Blind one-hot (28) + active Boss Blind one-hot (28) (fixing `scripts/obs_compat.py:131-141`).
   - Offered Small & Big skip-tag one-hots (24 × 2) at `blind_select`.
   - Public deck summary: remaining-deck counts by Enhancement (8), Edition (3), Seal (4), plus total deck size (`scripts/public_view.py:365-377`).
   - Compact Joker/run-state scalars in `global`: Fool's last-used key ID, Obelisk play-count lead, and target rank/suit/hand-type for conditional jokers (Mail-In Rebate, Castle, Ancient Joker, Idol, To Do List).
   - Expand entity caps: `joker` `5 → 8` (fixing the 3,290/60,000 truncated Negative-joker games, `notes/decisions/rust_port/shop26/stageC/closeout/failure_facts.txt:50, 71`) and `consumable` `2 → 4` (`native/crates/balatro_native/src/env.rs:23-24`).
   - Fix `DiscardsLeftMemo` (`native/crates/balatro_native/src/discard.rs:39-64`) and Gate F (`scripts/public_view.py:138-140, 312-318, 365-377`, using the public unseen pool `{deck ∪ face_down_hand}` whenever cards are face down).
5. **Change #1 (Core action fixes in `v3.0`, remaining in `v3.1` — ~1–2 days):**
   - Restore `ActionType.RerollBoss` (21) and `ActionType.BuyAndUse` (22) (`scripts/compat_env.py:57, 279-280`, `native/crates/balatro_native/src/table.rs:34, 144-145`).
   - Un-truncate Arcana/Spectral packs immediately: raise `N_ROWS` from `32` (`scripts/shop_view.py:39`, `scripts/shop_head.py:155-156`) to **`192`** (our live probe found max 185 legal rows across 8-card hands) AND add **target-card feature summaries** (separating target slot 0 and target slot 1 so `c_death` knows which card gets converted into which!) onto every targeting `shop_actions` row (`scripts/rust_shop_view.py:368-370`).
6. **Lightweight Critic Fix (preview of Change #2 — ~0.5 day):**
   - Feed pooled `shop_actions` + held-joker `key_emb` embeddings into the critic (`value_net`), and remove the 3,200-float hand-menu arrays from the critic input (Section 4).

**Built SECOND during daytime in Weeks 2–3 while `v3.0` trains overnight (`v3.1`):**
- **Change #2 (Full Entity-Centric Actor-Critic):** Shared `key_emb` (16–32 dim) + entity MLPs + DeepSets/1-layer attention pooling over `hand_card`, `joker`, `consumable`, `shop_item`, and `pack_card`/`shop_actions` feeding **both** actor and critic (~192–256 width, LayerNorm + SiLU), completely removing the 3,200-float menu dump from both trunks.
- **Rest of Change #1 (Hand Size > 8 + Factored Targeting if needed):** Expand `hand_card` cap `8 → 12` (`native/crates/balatro_native/src/env.rs:22`) and replace `SlotHeadPolicy`'s 8-card cutoff (`scripts/slot_head.py:67`) with a dynamic per-card/combo scorer so Paint Brush, Juggler, Troubadour, and Turtle Bean work cleanly. If `N_ROWS = 192` hurts `v3.0` speed or Tarot learning, also switch targeting Tarots to two-step factored selection (Step 1: pick card/Tarot; Step 2: pick hand card(s) from card embeddings).

**Built THIRD in Week 5 (`v3.2` — only after full-run `v3` works):**
- **Change #6 (Mixed Late-Ante Curriculum):** Generalized `shop13l` (40% Ante 4–7 starts drawn from the `v3` policy's own growing bank on disjoint training deals). Currently `scripts/train_ppo_baseline.py:594-595` forbids combining `--joker-layer` with `--late-starts`; lift that restriction cleanly.
- **Change #9 (Neural-guided search):** Out of scope for Dec–Jan; revisit in February only after the pure network clears ~15–25% win rate.

---

### 2. Compute Budget (MacBook Only, 15 Cores, 24 GB, ~8–9 Hours/Night)

#### What Is Measured in the Repository vs. Estimated

| Configuration (MacBook M5 Pro, 15 cores, 24 GB, CPU) | Measured or Estimate | Throughput | Source |
|---|---|---|---|
| `64×64` MLP, native Rust, **3 lanes side by side** (`NENVS=5, NATIVE_THREADS=4, TORCH_THREADS=2, OMP_NUM_THREADS=1`), no `JokerOrderLayer` | **Measured** | **786–821 steps/s per lane** (~21 min per 3×1M wave; ~2,400 steps/s total) | `notes/decisions/handoff.md:1372`, `notes/decisions/rust_port/shop19/facts/stream.md:48`, `notes/decisions/rust_port/shop19_plan.md:165` |
| `64×64` MLP, native Rust, **1 lane alone** (smoke) | **Measured** | **673–799 steps/s** | `notes/decisions/rust_port/first_campaign/build_notes.md:99, 125, 140` |
| `64×64` MLP, native Rust + Python `JokerOrderLayer`, **3 lanes side by side** (`MAXJ=3`) | **Measured** | **~667 steps/s/lane** (C1: 9×1M in 1 h 15 m) to **~487 steps/s/lane** (C2-O: 30×1M in 5 h 43 m) | `README.md:93`, `notes/decisions/rust_port/shop26/stageC/c2o/c2o_result.md:12`, `c2o_queue.sh:10` |
| Evaluation (`AO` / `AO1C` only, no `LHF`/`RR`, `W=12–15`) | **Measured** | **~140–160 games/min** (3,000 games ≈ 20 min; 6,000 games ≈ 40 min) | `README.md:81, 93`, `notes/decisions/handoff.md:1372` |
| `v3.0` (`[64, 64]` or `[128, 128]` MLP + pooled shop critic, menu removed from critic, trimmed `AO1`, `N_ROWS=192`), **3 lanes side by side** | **Estimate** | **~500–700 steps/s per lane** (~1,500–2,100 steps/s total) | Not measured in repo; verify with 5-min Mac smoke before Night 1 |
| `v3.1` (entity-centric ~192–256 width, DeepSets/1-layer attention), **2–3 lanes side by side** | **Estimate** | **~250–350 steps/s per lane** (3 lanes) or **~350–450 steps/s per lane** (2 lanes, `TORCH_THREADS=4`) | Not measured in repo (the only 256×256 run was Python `ca0c061`, `README.md:100`); verify with 5-min Mac smoke |

*Key insight on parallel lanes:* Because **3 lanes run side by side** on 15 cores, 3 copies do **not** take 3× as many nights as 1 copy — **all 3 copies finish together**.

#### Recommended Concurrency, Copies, Steps, and Nights (at 8.5 Usable Hours = 30,600 s/Night)

1. **Run `v3.0` on the small MLP first? Yes.**
   - **Network size for `v3.0`:** `[128, 128]` (or `[64, 64]` if smoke speed drops >25%) with `LayerNorm + SiLU` and the 3,200-float menu removed from the critic. Removing two `(64, 3875)` menu input matrices actually *saves* ~400k multiply-adds per forward pass, keeping `v3.0` fast even at width 128 *(estimate)*.
   - **Concurrency on 15 cores (`v3.0`):** **3 training processes side by side**, each with `NENVS=8`, `n_steps=1024` (`rollout = 8,192`), `batch_size=2048` (4 clean minibatches), `n_epochs=5`, `NATIVE_THREADS=3`, `TORCH_THREADS=2`, `OMP_NUM_THREADS=1`. Because Rust stepping and PyTorch updates alternate, peak active threads stay ≤ 15 cores and RAM stays ~3–5 GB total (leaving >18 GB free for macOS and desktop apps; `notes/decisions/rust_port/shop26/stageC/facts/process_facts.md:31`).
   - **Budget (`v3.0` exploratory):** **3 copies × 20M steps** = **~8–11 hours wall time → 1–2 nights for all 3 copies *(estimate)***. Extending to **30M steps** adds **+1 night**.
2. **Add `v3.1` (entity-centric network) second:**
   - **Network size for `v3.1`:** Start at **width 192–256** with **DeepSets (sum + max + attention pooling)** rather than a deep multi-layer Transformer — DeepSets captures joker/hand/shop sets with far fewer FLOPs on CPU.
   - **Concurrency on 15 cores (`v3.1`):** Run a 5-minute Mac smoke comparing **3 lanes (`NATIVE_THREADS=3, TORCH_THREADS=2`)** vs. **2 lanes (`NATIVE_THREADS=4, TORCH_THREADS=4`)**, and pick whichever gives higher aggregate `steps/s` without exceeding 14 GB RAM.
   - **Budget (`v3.1` exploratory):** **3 copies × 30M steps** = **~24–33 hours wall time → 3–4 nights for all 3 copies *(estimate)***.
   - **Budget (late-Jan confirmatory):** **6 copies × 30M steps** (two 3-copy waves) = **~6–8 nights *(estimate)*** on `v3.1` (or ~4 nights on `v3.0` if the fast MLP+ wins!).

---

### 3. Attribution: Minimum Ablations Under Tight Compute

A bundled reset cannot tell you which ingredient worked unless you keep a tiny, surgical set of comparisons. Under ~45–50 usable nights across Dec–Jan, spend **only 4–6 nights total** on clean ablations:

1. **Anchor 0 (0 nights — already measured):** `shop13c + AO` (`0.89%` panel, `README.md:75`), `shop26c` C2-O `P`/`O` (`1.87%` / `2.22%` fresh, `README.md:93`), and `shop13c + LHF2RR78AOa4` (`3.50%` fresh, `README.md:90`).
2. **Ablation A — Horizon + Reward vs. Sight + Actions (Week 2, 1–2 nights):**
   - Run **`v3.0-myopic`** (3 copies × 20M steps): identical code, `obs v3`, fixed actions, and pooled shop critic as `v3.0`, changing **only** `gamma = 0.99`, `gae_lambda = 0.95`, and the legacy reward (`r_blind=+1, r_ante=+1, r_win=+10, r_step=-0.02`).
   - *What it tells you:* Immediately separates whether the `v3.0` jump came from `obs v3` + fixed actions + shop critic, or from long-horizon PPO + skip-neutral reward — and warns early if `gamma = 0.998` hurts sample efficiency before you launch `v3.1`.
3. **Ablation B — Architecture alone (`v3.1` vs. `v3.0`, Week 3, 0 wasted nights):**
   - Because `v3.1` uses the **exact same `obs v3`, reward, and winning PPO hyperparameters** as `v3.0`, comparing `v3.1` against `v3.0` on `V3_DEV` isolates the entity-centric network (plus hand size > 8) directly.
4. **Ablation C — Late-Ante Curriculum on vs. off (Week 5, 3–4 nights):**
   - Branch 3 copies from the winning 3 Jan checkpoints with 40% mixed late starts vs. 3 matched full-run copies for +20M steps. Directly tests whether late starts boost Ante 6–8 clears or hurt Ante 1–3 economy (`REPORT.md:329`).
5. **Free mechanistic attribution (0 training nights):**
   - Every 5M eval logs `RedeemVoucher`/game, Arcana/Celestial/Standard packs/game, `BuyAndUse`, `RerollBoss`, `SkipBlind`, Tarot counts (Hanged Man, Death, Gold/Steel/Glass), median cash at Ante 5/8, and critic `explained_variance` split by phase (hand play vs. shop/pack). You will see directly *which* newly unlocked mechanics the policy actually uses.

---

### 4. The Critic and the Shop: Pooled Shop-Row Embedding First

**Recommendation: Build the lightweight pooled `shop_actions` + held-joker embedding for the critic right away in `v3.0` — skip the handcrafted scalar shop summary.**

Why:
- `ShopFreeExtractor` (`scripts/shop_head.py:67-72`) currently strips `shop_actions` from the critic, and `obs["pack_card"]` encodes pack Jokers/Tarots/Planets/Spectrals as face-down playing cards (`scripts/shop_view.py:4-6`). A handcrafted scalar summary ("2 affordable Jokers, $12 cash") still leaves the critic unable to distinguish Blueprint from Jimbo or Death from Lovers inside a pack.
- `ShopHeadPolicy` **already** has `key_emb` and `offer_pool` (`scripts/shop_head.py:89, 113-122`), and `obs["shop_actions"]` already packs exact `KEY`, `JOKER`, `CONS`, `CARD`, `SHOP`, `COST`, `AFFORD` for every shop item and Booster Pack card (`scripts/shop_view.py:12-23`).
- Adding a small critic encoder (`Linear(row_dim + emb_dim, 64) → SiLU`, masked **sum + max** over valid rows where `VALID == 1`, plus masked sum of held-joker `key_emb`, concatenated into `value_net`) is ~30 lines of PyTorch, runs **only** on shop/pack rows (~25% of steps), adds **~2–5% runtime overhead (estimate)**, immediately cures Booster Pack blindness, and shares the exact pooling idea of `v3.1`.
- **Implementation tip:** In `v3.0`, keep the critic's `vf_shop_row` linear layer separate from the actor's `shop_row` (sharing `key_emb` with `LayerNorm`, or giving the critic its own `vf_key_emb` if you want zero actor/critic gradient interference), and **remove the 3,200 sparse menu floats from the critic input** so the value network stops burning 83% of its weights on single-hand play menus.

---

### 5. Skip Tags and the Reward: Loophole-Proof, Strategy-Free Shaping

The current reward (`scripts/balatro_wrappers.py:214-219, 379-400`; `native/crates/balatro_native/src/obscompat.rs:74-79, 505-534`) has two distortions:
1. Skipping Small or Big Blind forfeits `+1.0` (`r_blind`) forever because `r_blind` fires only when exiting `selecting_hand` (`balatro_wrappers.py:382-384`).
2. `r_step = -0.02` taxes multi-step shop visits relative to clicking `NextRound` immediately (`balatro_wrappers.py:379`).

**Watch out for a subtle loophole:** If you naively pay `+1.0` immediately when the agent clicks `SkipBlind`, a suicidal policy can click `SkipBlind → SkipBlind → lose Ante 1 Boss` and collect `+2.0 - 1.0 = +1.0` in 4 steps — classic reward hacking (`AGENTS.md:29`)!

**Recommended v3 reward (100% strategy-free, loophole-proof, skip-neutral):**
1. **Ladder-slot progress paid ONLY when a blind is beaten:**
   - Number the 24 blinds of a run `s = 1..24` (`s = 3 * (ante - 1) + slot`, where Small=1, Big=2, Boss=3). Track `prev_credited_slot` (starts at `0`).
   - Clicking `SkipBlind` pays **`0.0` immediately** (so skip-skip-die earns `0` progress and `-1.0` loss — zero loophole!).
   - Whenever the agent **beats** blind `s`, pay **`r_progress = 1.0 * (s - prev_credited_slot)`** and set `prev_credited_slot = s`.
   - *Trace why this works:*
     - Normal play (Small → Big → Boss): pays `+1, +1, +1` — identical Ante 1–3 shaping density to today for fast cold-start learning.
     - Skip Small (e.g., Investment Tag $25), then beat Big (`s=2`): pays `0` on skip, then **`+2.0`** on beating Big — zero penalty for a winning skip!
     - Any Ante 8 win pays **exactly `+24.0`** total blind progress whether the agent took 0 skips or 4 skips.
2. **Ante bonus & stronger terminal win weight:**
   - Keep `r_ante = +1.0` on `ante > max_ante` (Antes 2–8, already skip-neutral).
   - Raise **`r_win` from `+10.0` to `+25.0`** and keep `r_loss = -1.0`. Combined with `gamma = 0.998`, beating Ante 8 Boss now clearly dominates farming Ante 5–6 blinds.
3. **Remove the shop step tax cleanly:**
   - Set **`r_step = 0.0`** (neutral to shop length and neutral to farming scaling jokers/Blue Seals in-blind).
   - Prevent loops via an explicit, strategy-free mask guard: **`max_shop_actions_per_visit = 30`** (after 30 actions in a single shop/pack visit, mask every action except `NextRound` / `SkipPack`) and raise `max_steps` from `600` to `1000` so long active runs never truncate.
4. **Metrics hygiene:** Keep `run/blinds_beaten` counting actual blinds beaten (honest definition), and make sure every readout script checks `run/won` rather than assuming `won == (blinds_beaten == 24)` (a winning run with 1 skip has `blinds_beaten = 23, won = True`).

---

### 6. `AO` in Training From Step 0, and Joker Swaps

1. **Run `AO1` (Antes 1–8) inside training from step 0? Yes.**
   - Although `shop26c` C2-O read `B_O = -0.030 [-0.181, +0.122]` (`c2o_result.md:47-51`), that was only +1M steps on a frozen 6M-step obs-v1 MLP that already passed on 98% of Blueprints — and descriptive wins still ticked up `560 → 666 / 30,000` (`1.87% → 2.22%`, `c2o_result.md:71`).
   - In a from-scratch `v3` run, running `AO1` (`joker_order_rule.ANTES_AO1`, `scripts/joker_order_rule.py:56`) from step 0 eliminates train/eval mismatch: the network learns the true value of buying xMult, Polychrome, Blueprint, and Brainstorm under optimal exit ordering from episode 1.
   - **Speed fix before Night 1:** `JokerOrderLayer._before_step` (`scripts/joker_order_layer.py:132-144`) currently decodes full JSON snapshots on every `BuyCard`, `PickPackCard`, `SellJoker`, and shop exit — which slowed C2-O by ~25–35%. Remove the per-buy/pick/sell JSON decode (that was only for Stage C's Blueprint counter) and only call `snapshot_of` on `NextRound` in `shop` when `n_jokers >= 2` (or port `AO1` directly into Rust `balatro_native` when convenient).
2. **Keep joker swaps (`ActionType` 15–16) masked? Yes — keep them masked through Dec–Jan.**
   - Unmasking `SwapJokersLeft` in `shop08r` gave `-0.04 ± 0.31` with **33–41% immediate undo loops** (`README.md:70`).
   - Project rules keep `AO` in every arm (`AGENTS.md:97-111`), and on Red Deck White Stake (4× lower score targets than Gold Stake), static shop-exit ordering covers the bulk of Joker-order value without mid-blind Blueprint dragging (`REPORT.md:335`).
   - **Playing cards (`ActionType` 17–18, hand swaps):** Also keep hand swaps masked to avoid undo loops. For `c_death` (turns left card into right card), `compat_env.py:79` enumerates `combinations(legal_cards, 2)` in ascending index order `(i, j)` with `i < j`, so simply exposing target-card 0 (converted) and target-card 1 (copied) separately in `shop_actions` lets the network pick the right pair without swap actions!

---

### 7. Judging: Exploratory vs. Confirmatory Tracks, Deal Blocks, Win-Rate Gate, and 3 Jan / 31 Jan Milestones

#### Fresh Deal Blocks (Completely Disjoint From Every v1/v2 Experiment)
Every `100000`–`982499` range has been heavily used or reserved across prior rounds. Assign clean `1,000,000+` blocks for v3:
- **`V3_DEV` (`1100000–1100999`, 1,000 deals):** Shared exploratory dev set for comparing `v3.0`, `v3.0-myopic`, `v3.1`, and `v3.2`. Use its first 200 deals (`1100000–1100199`) for fast (~2 min) mid-training curves at 5M / 10M / 20M steps.
- **`V3_CONF_1` (`1200000–1200999`, 1,000 deals):** Untouched holdout block for an optional early-Jan sanity check if a candidate breaks >10% wins early.
- **`V3_CONF_2` (`1300000–1300999`, 1,000 deals):** Untouched confirmatory block reserved strictly for the **31 Jan headline promotion readout**.
- **300-seed panel (`100000–100299`):** Run **only on promoted confirmatory champions** so the dashboard and Blue Deck bar (`AGENTS.md:11-15`) remain apples-to-apples.

#### Exploratory vs. Confirmatory Track Rules

| Track | Copies | Eval Block | Primary Gate | Process Overhead |
|---|---|---|---|---|
| **Exploratory** (Weeks 1–6) | **3 copies** (1 Mac wave) | `V3_DEV` (1,000 deals, greedy + `AO1`, ~20–40 min) | **Win rate (`run/won`)** + Ante 6–8 clear + mean blinds + shop/Tarot adoption. Keep a change if 3-copy mean win rate rises **≥ +2–3 pts** (or blinds **≥ +1.0** with non-decreasing wins) and ≥ 2/3 copies improve (none collapses). | 1-page hypothesis before launch; shared `scripts/v3_eval.py` readout after. No prereg, no council. |
| **Confirmatory** (Weeks 7–8) | **6 copies** (2 Mac waves) | Untouched `V3_CONF_2` (1,000 deals) + 300-seed panel | **Win rate strictly > 3.50%** (`LHF2RR78AOa4` baseline): 95% deal-clustered / copy-level CI lower bound > 3.50% **and** all 6 copies individually > 3.50%, zero integrity failures, `ao_check` PASS. | 1-page frozen prereg, 1-round fresh review (non-Sol), full `data/` + notebook + dashboard close-out. |

*Why 3 copies work in v3 exploratory (unlike `shop18`/`shop19`):* `shop19` measured copy sd `s = 0.144` (`README.md:81`) and `shop26c` C2-O measured `s = 0.201` (`c2o_result.md:53`), which made `+0.15`-blind micro-effects invisible on 3 copies. In v3 we are targeting **+2 to +6 blinds and +5 to +20+ percentage points of win rate** — huge effects that show up cleanly across 3 copies × 1,000 deals (3,000 games; at 10% wins, Wilson 95% CI is `[9.0%, 11.1%]`).

#### What 3 Jan and 31 Jan Should Show *(All Performance Numbers Are Estimates)*

- **3 Jan 2027 (end of Week 4 — Halfway Checkpoint):**
  - *Deliverables completed:* `v3.0` (3 copies × 30M), Ablation A `v3.0-myopic` (3 copies × 20M), and `v3.1` entity-centric net built and evaluated on `V3_DEV` (first 30M run finished or wrapping up).
  - *Target (`V3_DEV`, pure network + `AO1`, no `LHF`/`RR`):* **5–10% win rate**, **16–18 mean blinds**, clearly beating `shop13c + AO` (~2% wins) and matching/beating slow `LHF2RR78AOa4` (3.5% wins), with active Voucher, Pack, and Tarot use and median Ante 8 cash dropping from `$153` (`failure_facts.txt:48`) toward `<$70`.
  - *3 Jan pivot trigger:* If 30M steps of verified `v3.0`/`v3.1` stays **< 3% win rate** with near-zero Voucher/Tarot/Pack adoption, trigger the fallback from `REPORT.md:327`: add a **short pre-PPO behavioral-cloning warm-start** on diverse trajectories in Week 5 instead of waiting for pure random exploration.
- **31 Jan 2027 (end of Week 8 — End-of-January Confirmatory Readout):**
  - *Deliverables completed:* 6 fresh independent copies of the frozen January Champion Recipe trained to 30M+ steps and evaluated on untouched **`V3_CONF_2` (`1300000–1300999`)** + **300-seed panel**.
  - *Strong success:* **15–30% win rate** (4–8× current baseline, ~150× faster per game!), **18–21 mean blinds**, Ante 6 clear > 70%, Ante 7 clear > 55%. Sets up Feb–Mar to push toward the 50% Blue Deck bar (via scaling steps/capacity, stronger late curriculum, or Change #9 Gumbel search).
  - *Solid progress:* **8–15% win rate** and still climbing at 30M steps → scale budget to 50–100M steps in Feb.
  - *Rethink trigger:* **< 6% win rate** after `v3.1` + late starts/BC → accelerate Change #9 (neural-guided decision-time search) in February.

---

### 8. Reviews Without Sol: Fast, Automated, and Bug-Focused

Sol caught real simulator and trainer bugs early (`run05`, `shop09`, `shop18d`), then stalled progress with 3–5 round audits of throwaway dispatch/watchdog scripts (`system_audit.md:158`, `handoff.md:24-29, 52-63`). Replace it with **two lightweight layers**:

1. **Five Automated Hard-Invariant Tests (mandatory before every launch, ~2 min runtime, added to `notes/minimum_tests.md`):**
   - **Public-info determinization test:** On 20 live states across shops, packs, and all four face-down bosses + Amber Acorn, randomize hidden draw-pile order, Stone bases, and unseen face-down cards → assert **bit-identical observations and action masks** (catches L1–L7 leakage automatically).
   - **Python ↔ Rust native parity test:** On 10 full seeded episodes, assert every `obs v3` tensor, action mask, reward, and episode-end flag from `balatro_native` matches Python within `1e-6`.
   - **Action-space completeness test:** On 500 deals, assert **0 truncated Arcana/Spectral packs**, legal `BuyAndUse` and `RerollBoss` executions, and distinct feature vectors for distinct Tarot targets (including left vs. right card for `c_death`).
   - **Trainer config & nightly `--resume` test:** Assert every CLI hyperparameter matches `model` attributes and `manifest.json`, `(n_envs * n_steps) % batch_size == 0`, and pausing at 20k → `--resume` to 40k plays **0 repeated deals** while preserving optimizer and `VecNormalize` stats.
   - **Standing repo guards:** `tests/test_ao_rule.py`, `scripts/ao_check.py`, `scripts/gzip_data_csv.py check`, `tests/test_data_csv_gz.py`, and one 10-deal Mac smoke with 0 masked actions, 0 dead ends, and 0 truncations.
2. **One-Pass Tiered Human/Agent Review (strictly 1 round max — NEVER 3–5 rounds):**
   - **Exploratory plans:** No formal council. 1-page `hypothesis.md` + quick Fable advisor sanity check + owner launch approval.
   - **Code changes (ONLY when touching `native/`, obs encoder, reward, masks, or trainer):** **1 round** from a single fresh non-Sol reviewer (Opus 5.5 or Gemini 4 Neon, different from the author), sorting findings into **two tiers only**:
     - *Blockers (must fix before launch):* hidden-info leak, reward loophole, wrong action/mask indexing, gradient/optimizer/resume bug, Rust/Python mismatch, crash/OOM.
     - *Non-blockers (log and ignore for launch):* style, wording, theoretical multi-crash receipt/watchdog edge cases.
     - After fixing blockers, verify with the automated tests + 1 Mac smoke — **no second review round** unless a fix rewrote >100 lines of core logic.
   - **Results:** Use one shared, unit-tested evaluation/readout script (`scripts/v3_eval.py`) across all rounds instead of writing per-round checker scripts. Only **confirmatory** runs get a 1-round result check verifying headline numbers directly from `results.json.gz`.

---

### 9. Biggest Risks and Early Warning Signs (By 5M Steps)

| # | Biggest Risk | Concrete Early Warning Sign (by 1M–5M Steps) | Immediate Action / Fallback |
|---|---|---|---|
| **1** | **Cold-start exploration collapse** (agent still ignores Vouchers, Arcana packs, and Tarots) | At **5M steps**: `actions/RedeemVoucher < 0.0005`, `actions/OpenBooster < 0.005`, shop entropy `< 0.4` nats, or training `mean_rounds_beaten < 5` (recall `run06` hit `~7.8` blinds at 5M even with a weak shop, `README.md:112`). | Raise initial `ent_coef` (`0.03 → 0.005`), verify `r_step = 0.0`, and if still near-zero at 10M, add a short **pre-PPO BC warm-start** on diverse trajectories (never a mid-PPO switch-off teacher like `shop26c OT`). |
| **2** | **Critic instability from `gamma=0.998` + `r_win=+25`** | By **2M–5M steps**: `train/explained_variance < 0.2` (or negative), `train/approx_kl > 0.04` repeatedly, `clip_fraction > 0.35`, or sharp value-loss spikes when first wins appear. | Check `VecNormalize(norm_reward=True, clip_reward=10.0)` is active, lower `n_epochs` (`10 → 4–5`), or step `gamma` to `0.995` (Ablation A catches this immediately in Week 2). |
| **3** | **Silent Rust/Python parity bug or broken nightly `--resume`** | At **Night 1 → Night 2**: Python-wheel eval differs from training blinds by `> 3` blinds (beyond greedy/sampled gap), Night 2 `deal_names.txt` repeats Night 1 deals, or `value_loss` jumps right at the resume step (`VecNormalize` / optimizer reset). | Mandatory parity + resume round-trip tests before Night 1; evaluate a 500k smoke on the official Python wheel before launching full training. |
| **4** | **Mac speed or RAM cliff** (from `N_ROWS=192` or heavy `v3.1` attention) | In the **5-min Mac smoke**: `v3.0 < 400 steps/s/lane` (3 lanes), `v3.1 < 200 steps/s/lane`, or RSS `> 4 GB/lane` (dense `192 × 80` float32 rollout buffers can bloat RAM fast). | Cap `shop_actions` to active shop/pack rows only (`shop_head.py:151-156`), shrink row width or switch targeting Tarots to two-step factored selection (`≤ 24` rows), and use DeepSets pooling instead of multi-layer attention in `v3.1`. |
| **5** | **Reward loophole / stalling after setting `r_step = 0.0`** | By **500k–2M steps**: `balatro/truncations > 0`, `run/agent_steps` drifting toward `1000`, or shop visits hitting the 30-action cap frequently. | Verify `max_shop_actions_per_visit = 30` mask triggers cleanly; if stalling persists, add a microscopic `-0.001` tie-breaker on repeated shop actions only (still zero strategy terms). |
| **6** | **Week 1–2 scope creep** (building too much before Night 1) | **15 Dec arrives** and Night 1 of `v3.0` still hasn't launched. | Hard code freeze for `v3.0` on **Sat 12 Dec**; defer anything unfinished (e.g., hand size > 8, factored targeting) to `v3.1`. |

---

## Numbered Week-by-Week Plan (7 Dec 2026 – 31 Jan 2027)

*Every Mac training/eval launch waits for the owner's approval and checks AC power (`pmset -g batt`). Daytime = coding, tests, analysis; Nighttime (~8–9 h) = Mac training & fast eval.*

### Week 1 (Mon 7 Dec – Sun 13 Dec): Build, Verify, and Launch `v3.0`
1. **Daytime Mon–Tue (7–8 Dec):** Clean up `scripts/train_ppo_baseline.py` (from-scratch `ShopHeadPolicy`/v3 init, `--gae-lambda`, LR & entropy schedules, fail-loudly override checks, exact nightly `--resume` saving deal counters + `VecNormalize` stats, divisible rollouts `8 × 1024 = 8,192`, `batch_size = 2048`), trim `JokerOrderLayer` `ao1` overhead, and write shared `scripts/v3_eval.py`.
2. **Daytime Wed–Fri (9–11 Dec):** Implement `obs v3` core (upcoming/active Boss one-hots, Small/Big skip-tag one-hots, deck enhancement/edition/seal summary, Fool/Obelisk/conditional-joker scalars, `joker` cap `8`, `consumable` cap `4`, `DiscardsLeftMemo` & Gate F unseen-pool fixes), restore `BuyAndUse` + `RerollBoss`, raise `N_ROWS` to `192` with ordered target-card features, add the pooled shop-aware critic, and implement the loophole-proof skip-neutral reward (`r_step = 0.0`, `max_shop_actions_per_visit = 30`).
3. **Daytime Sat (12 Dec — Hard Freeze):** Run all 5 automated invariant tests + 1-round tiered code review (blockers only) + 5-min Mac speed smoke (confirm `≥ 450 steps/s/lane` at 3 lanes side by side) + 500k sanity smoke evaluated on the official Python wheel.
4. **Night Sun (13 Dec — owner approval):** Launch **`v3.0` Night 1** (3 independent copies side by side, `gamma=0.998`, `gae_lambda=0.98`, `AO1` from step 0). Target: **10–15M steps/copy** *(estimate)*.

### Week 2 (Mon 14 Dec – Sun 20 Dec): Finish `v3.0` (30M) + Ablation A (`v3.0-myopic`) + Start Building `v3.1`
1. **Nights Mon–Tue (14–15 Dec):** Resume `v3.0` (3 copies) to **20M → 30M steps** *(estimate: 1–2 nights total)*; run 5M/10M/20M/30M curves on 200 dev deals and full 1,000-deal `V3_DEV` eval (~25 min). Check all Section 9 early-warning metrics.
2. **Nights Wed–Thu (16–17 Dec):** Launch **Ablation A (`v3.0-myopic`)** (3 copies × 20M steps, `gamma=0.99, gae_lambda=0.95`, legacy reward) and evaluate on `V3_DEV`. Lock the winning `(gamma, gae_lambda, reward)` recipe.
3. **Nights Fri–Sat (18–19 Dec, buffer/tuning):** If `v3.0` vs `v3.0-myopic` reveals one clear hyperparameter fix (e.g., `gamma=0.995`, entropy floor, `n_epochs`), run one quick 3-copy 20M validation pass (1–2 nights).
4. **Daytime Mon–Sun (14–20 Dec):** Implement **`v3.1` Entity-Centric Actor-Critic** (shared `key_emb`, DeepSets/1-layer attention over all entity sets for both actor and critic, zero menu floats in trunk) and **hand size > 8 support** (`hand_card` cap `12`, dynamic hand-play head replacing `slot_head.py:67`).

### Week 3 (Mon 21 Dec – Sun 27 Dec): Verify & Train `v3.1` (3 Copies × 30M)
1. **Daytime Mon–Tue (21–22 Dec):** Run all 5 automated invariant tests on `v3.1`, 1-round tiered code review (blockers only), and a 5-min Mac speed smoke comparing 2 vs 3 concurrent lanes (`NATIVE_THREADS`/`TORCH_THREADS`).
2. **Nights Wed–Sat (23–26 Dec, 3–4 nights; shift around holiday nights as needed):** Train **`v3.1` (3 copies × 30M steps)** with nightly `--resume` and `AO1` from step 0 *(estimate: 3–4 nights at 250–350 steps/s/lane)*. Check 5M and 15M dev curves mid-run.
3. **Daytime Sun (27 Dec):** Evaluate `v3.1` 30M finals on `V3_DEV` (~35 min) and compare head-to-head against `v3.0` (**Ablation B: entity architecture + hand size > 8**).

### Week 4 (Mon 28 Dec – Sun 3 Jan): Focused Iteration & Halfway Milestone Gate
1. **Nights Mon–Fri (28 Dec – 1 Jan, 3–4 nights):** Run **one** focused follow-up driven by Week 3's readout:
   - If `v3.1` beats `v3.0` and is still climbing at 30M → extend `v3.1` to **50M steps** (2–3 nights) or test one capacity/targeting improvement (e.g., factored two-step Tarot targeting if Arcana packs are underused).
   - If pure PPO stayed **< 3% wins** with ~0 Vouchers/Tarots → build and run a short **pre-PPO BC warm-start** + PPO pass.
2. **Daytime Sat–Sun (2–3 Jan — 3 Jan Milestone Gate):** Publish a short interim lab-notebook entry and dashboard update for the owner comparing `v3.0`, `v3.0-myopic`, and `v3.1` against `shop13c + AO` and `LHF2RR78AOa4`. Decide whether to proceed to Week 5's late-start curriculum or switch to BC warm-start.

### Week 5 (Mon 4 Jan – Sun 10 Jan): Mixed Late-Ante Curriculum (Ablation C)
1. **Daytime Mon–Tue (4–5 Jan):** Lift the `--joker-layer` + `--late-starts` restriction (`scripts/train_ppo_baseline.py:594-595`), wire `scripts/late_starts.py` cleanly onto `obs v3`, and record a fresh Ante 4–7 state bank from the winning 3 Jan checkpoints on disjoint training deals (<15 min on Mac).
2. **Nights Wed–Sat (6–9 Jan, 3–4 nights):** Run **Ablation C** — branch **3 copies with 40% mixed late starts** (refreshing the state bank once at +10M) vs. **3 matched full-run copies** for +20M steps.
3. **Daytime Sun (10 Jan):** Evaluate both arms on `V3_DEV` (full Ante 1 starts) — check Ante 6–8 clear rates, overall win rate, AND verify zero Ante 1–3 economy regression.

### Week 6 (Mon 11 Jan – Sun 17 Jan): Failure-Driven Polish & Freeze January Champion
1. **Daytime Mon–Tue (11–12 Jan):** Run an automated failure audit on Week 5's champion over `V3_DEV` (per-ante survival, boss-by-boss loss table, Voucher/Tarot/Planet/Blue Seal usage, cash curve, Ante 8 Boss score/target ratio).
2. **Nights Wed–Sat (13–16 Jan, 3–4 nights):** Execute **one targeted `v3.2` improvement** attacking the #1 remaining bottleneck from the failure audit (e.g., fixing a specific boss/shop gap, longer LR/entropy schedule, or a clean `AO2` vs `AO1` test per `AGENTS.md:111`).
3. **Daytime Sun (17 Jan):** Evaluate `v3.2` on `V3_DEV`, pick the winning **January Champion Recipe**, and lock its commit hash.

### Week 7 (Mon 18 Jan – Sun 24 Jan): Confirmatory Training (6 Fresh Copies)
1. **Daytime Mon (18 Jan):** Write a 1-page **Confirmatory Pre-Registration** (frozen commit, 6 fresh independent training/deal seeds, untouched `V3_CONF_2 = 1300000–1300999` + 300-seed panel, win-rate promotion gate). Complete 1-round fresh review (non-Sol) and get owner launch approval.
2. **Nights Tue–Thu (19–21 Jan, 3 nights):** Train **Confirmatory Wave 1 (copies 1–3 × 30M steps)** *(estimate; 2 nights if MLP+ won, 3–4 nights if entity net won)*.
3. **Nights Fri–Sun (22–24 Jan, 3 nights):** Train **Confirmatory Wave 2 (copies 4–6 × 30M steps)** *(estimate)*.

### Week 8 (Mon 25 Jan – Sun 31 Jan): Confirmatory Eval, Close-Out & 31 Jan Report
1. **Nights Mon–Wed (25–27 Jan, buffer + eval):** Buffer for any slipped Wave 2 nights, then run confirmatory evaluation on the Mac: **6 copies × 1,000 `V3_CONF_2` deals** + **6 copies × 300 panel deals** = 7,800 games (~1–1.5 hours total, *estimate*).
2. **Daytime Thu–Fri (28–29 Jan):** Run all close-out integrity checks (`ao_check.py`, `gzip_data_csv.py check`, zero masked/dead-end/truncations), 1-round result verification directly from `results.json.gz`, and a failure audit of the 6 confirmatory copies.
3. **Daytime Sat–Sun (30–31 Jan — 31 Jan Milestone):** Record CSVs in `data/`, rebuild and publish results page + lab notebook entry (`AGENTS.md:113-124`), write `retention.md` (with any file-removal path list submitted to the owner for approval), and present the **31 Jan Milestone Report** setting February's path toward the 50% Red Deck bar.
