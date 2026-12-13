# Independent System Audit: `balatro_rl`

- **Repository audited:** `/home/lostcase/personal_projects/balatro_rl` (branch `main`, HEAD `548855dd0`, clean)
- **Target goal:** Red Deck, White Stake Balatro win (beat Ante 8 Boss = 24 blinds beaten); project promotion bar to Blue Deck is **≥ 50% win rate** on the 300-seed panel in two consecutive evaluations (`AGENTS.md:11-15`).
- **Constraints respected in all proposals:** No strategy terms in the reward (`AGENTS.md:122`); scripted joker reorder (`AO`) stays in every arm (`AGENTS.md:97-111`).

---

## Executive Summary

The current deployed baseline (**`shop13c_s{1,2,3}` + `LHF2RR78AOa4`**) achieves a **3.11% win rate** (28/900, Wilson 95% CI `[2.16%, 4.46%]`, **16.00 mean blinds**) on the 300-seed evaluation panel (`100000–100299`) and **3.50% win rate** (105/3,000, CI `[2.90%, 4.22%]`, **15.88 mean blinds**) on 1,000 fresh deals (`980000–980999`). Without hand-written test-time scripts, the underlying learned neural network (`shop13c` arm A) wins only **0.78%** (7/900, **14.40 mean blinds**), and even the newest 30-copy trained generation (`shop26c` Stage C C2-O, with AO1) wins **1.87%–2.22%** (**14.61–14.64 mean blinds**).

The core finding of this audit is stark: **the learned neural network has been effectively stagnant since ~11 Nov 2026 (`shop03`/`shop04c`), while virtually all recent progress has come from stacking slow, hand-written test-time scripts on top of three frozen `shop13c` checkpoints.** Those scripts now make **48.2% of all active gameplay decisions** (56.7% of all hand play, 62.6% of all shop rerolls, 100% of joker reorders) and cost 73–115 worker-seconds per game. Meanwhile, the neural agent itself is handicapped by a tiny 2×64 Tanh MLP trunk ingesting 3,875 raw unnormalized floats, severe observation blind spots (invisible upcoming bosses, invisible skip tags, ordinal joker IDs, truncated entity caps), broken/missing actions (Arcana/Spectral packs truncated past row 32, `BuyAndUse` and `RerollBoss` deleted, hand reordering masked), a short credit-assignment horizon (`gamma=0.99, gae_lambda=0.95`), silent warm-start trainer no-ops, and an experimental protocol that has inverted effort toward heavyweight pre-registered micro-diagnostics instead of bold RL iteration.

---

## 1. Current Best Agent: Real Win Rate and Per-Ante Survival

### Identity of the Current Baseline
- **Backbone weights:** `shop13c_s{1,2,3}/final.zip` (6.0M cumulative PPO steps, frozen since 14 Nov 2026; commit `f5b67c5b7`, `notes/decisions/handoff.md:15`).
- **Deployed arm:** `LHF2RR78AOa4` (`scripts/rust_scripted_shop.py:132-133`), which layers four test-time scripts onto `shop13c` under `obs_version="v2"`:
  1. **`AO`**: exact main-stage `+Mult`/`×Mult` joker reorder at shop exits in Antes 3–8 (`scripts/joker_order_rule.py:4-41`).
  2. **`LH2a4`**: depth-2, 8-draw Monte Carlo lookahead hand/discard player from Ante 4 onward (`scripts/lookahead_hand_rule.py:4-32`, `scripts/rust_scripted_shop.py:106`).
  3. **`RR78`**: score-checked 1-joker swap plus up to 5 rerolls at shop exit in Antes 4–8, subject to a `max($25, interest_cap)` cash floor (`scripts/replacement_rule.py:5-53, 82`).
  4. **`LHF`**: public-information belief-sampled lookahead on the four face-down-card bosses (Wheel, House, Mark, Fish) in Antes 4–7 (`scripts/lhf_rule.py:1-32`).

### Summary Table: Network Alone vs. Progressive Script Layers
All 300-seed panel numbers come from `data/jackdaw_0.2.3/eval_summary.csv` and `data/jackdaw_0.2.3/per_seed.csv` (3 copies × 300 deals `100000–100299` = 900 games, greedy, obs v2). Fresh-deal numbers come from `data/round29_lhf_980000/pairs.csv` (`980000–980999`, 3,000 games) and `data/jackdaw_0.2.3/shop26c/C2O/eval_summary.csv` (`939000–939999` + `974000–974999`, 30,000 games/arm).

| System (obs v2) | Dataset & Source | Mean Blinds (s1 / s2 / s3) | Wins | Win Rate (Wilson 95% CI) |
|---|---|---:|---:|---:|
| **`shop13c` Arm A (network alone)** | 300-seed panel (`eval_summary.csv:134,136,138`) | **14.40** (14.19 / 14.50 / 14.51) | 7 / 900 | **0.78%** `[0.38%, 1.60%]` |
| **`shop13c` + AO** (+ joker reorder) | 300-seed panel (`eval_summary.csv:135,137,139`) | **14.70** (14.62 / 14.82 / 14.66) | 8 / 900 | **0.89%** `[0.45%, 1.74%]` |
| **`shop13c` + LH2AO** (+ Ante 5+ LH) | 300-seed panel (`eval_summary.csv:161-163`) | **15.08** (14.89 / 15.13 / 15.21) | 13 / 900 | **1.44%** `[0.85%, 2.46%]` |
| **`shop13c` + LH2RRAOa4** (+ Ante 4+ LH + RR4–6) | 300-seed panel (`eval_summary.csv:218-220`) | **15.84** (15.78 / 15.70 / 16.05) | 22 / 900 | **2.44%** `[1.62%, 3.67%]` |
| **`shop13c` + LH2RR78AOa4** (+ RR7–8) | 300-seed panel (`eval_summary.csv:221-223`) | **15.88** (15.82 / 15.72 / 16.09) | 28 / 900 | **3.11%** `[2.16%, 4.46%]` |
| **`shop13c` + LHF2RR78AOa4 (CURRENT BASELINE)** | 300-seed panel (`eval_summary.csv:224-226`) | **16.00** (15.95 / 15.82 / 16.25) | 28 / 900 | **3.11%** `[2.16%, 4.46%]` |
| **`shop13c` + LHF2RR78AOa4 (CURRENT BASELINE)** | 1,000 fresh deals (`round29_lhf_980000/pairs.csv`) | **15.88** (15.94 / 15.87 / 15.82) | 105 / 3,000 | **3.50%** `[2.90%, 4.22%]` |
| **`shop26c` C2-O P (15 plain copies, AO1C)** | 2,000 fresh deals (`shop26c/C2O/eval_summary.csv`) | **14.64** (range 14.28–14.96) | 560 / 30,000 | **1.87%** `[1.72%, 2.03%]` |
| **`shop26c` C2-O O (15 AO1-train copies, AO1C)** | 2,000 fresh deals (`shop26c/C2O/eval_summary.csv`) | **14.61** (range 14.04–14.85) | 666 / 30,000 | **2.22%** `[2.06%, 2.39%]` |

*(Note: `shop19` 18 copies on the reused 300-seed panel hit 14.63 arm A / 14.94–15.01 AO with 2.30%–2.67% wins, and 14.71–14.74 AO with 1.96%–2.06% wins on 1,000 fresh deals `data/shop19_fresh950000/eval_summary.csv`.)*

### Per-Ante Survival (Reached vs. Cleared)
An ante $k$ is **reached** when `blinds >= 3*(k-1)` and **cleared** when `blinds >= 3*k`. Computed directly from `data/jackdaw_0.2.3/per_seed.csv` (900 panel games) and `data/round29_lhf_980000/pairs.csv` (`world_blinds`, 3,000 fresh games):

| Ante | `shop13c` Arm A (Panel, N=900) Reached / Cleared | `shop13c` + AO (Panel, N=900) Reached / Cleared | `LHF2RR78AOa4` (Panel, N=900) Reached / Cleared | `LHF2RR78AOa4` (Fresh, N=3,000) Reached / Cleared | Cond. Clear % (Fresh Baseline) |
|---:|---|---|---|---|---:|
| **1** | 900 (100.0%) / 884 (98.2%) | 900 (100.0%) / 884 (98.2%) | 900 (100.0%) / 884 (98.2%) | 3,000 (100.0%) / 2,922 (97.4%) | 97.4% |
| **2** | 884 (98.2%) / 848 (94.2%) | 884 (98.2%) / 848 (94.2%) | 884 (98.2%) / 848 (94.2%) | 2,922 (97.4%) / 2,823 (94.1%) | 96.6% |
| **3** | 848 (94.2%) / 813 (90.3%) | 848 (94.2%) / 812 (90.2%) | 848 (94.2%) / 812 (90.2%) | 2,823 (94.1%) / 2,696 (89.9%) | 95.5% |
| **4** | 813 (90.3%) / 688 (76.4%) | 812 (90.2%) / 701 (77.9%) | 812 (90.2%) / 743 (82.6%) | 2,696 (89.9%) / 2,486 (82.9%) | 92.2% |
| **5** | 688 (76.4%) / 407 (45.2%) | 701 (77.9%) / 435 (48.3%) | 743 (82.6%) / 575 (63.9%) | 2,486 (82.9%) / 1,882 (62.7%) | 75.7% |
| **6** | 407 (45.2%) / 155 (17.2%) | 435 (48.3%) / 184 (20.4%) | 575 (63.9%) / 305 (33.9%) | 1,882 (62.7%) / 982 (32.7%) | 52.2% |
| **7** | 155 (17.2%) / 38 (4.2%) | 184 (20.4%) / 54 (6.0%) | 305 (33.9%) / 121 (13.4%) | 982 (32.7%) / 383 (12.8%) | 39.0% |
| **8** | 38 (4.2%) / **7 (0.8%)** | 54 (6.0%) / **8 (0.9%)** | 121 (13.4%) / **28 (3.1%)** | 383 (12.8%) / **105 (3.5%)** | **27.4%** |

**Takeaway:** The agent handles Antes 1–3 well (>90% clear), then hits an exponential scaling cliff from Ante 5 onward: half of Ante 6 entrants die, 61% of Ante 7 entrants die, and 73% of Ante 8 entrants die. In `Round 31`'s failure analysis of Round 29's baseline (`README.md:92`), Ante 8 Boss losses scored a **median 52% of target chips** (109 of 236 scored under half) — confirming the bottleneck is deck/joker/economy scaling, not marginal last-hand play.

---

## 2. Learned Network vs. Hand-Written Scripts

### Decision Share in the Current Baseline (`LHF2RR78AOa4`)
Measured directly across the 900 recorded panel games in `data/jackdaw_0.2.3/shop_baseline/shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4/{runs,events,blinds,lh_decisions}.csv.gz`:

| Decision Category (900 Panel Games) | Network | Hand-Written Scripts | Script Share |
|---|---:|---:|---:|
| **Hand play / Discard (`selecting_hand`)** | 17,861 (Ante 1–3 + 159 LHF asides) | **23,355** (LHF v2, Ante 4–8) | **56.7%** |
| — *of which LHF overrides the network's choice* | — | **15,565 / 23,355** | **66.6% override** |
| **Active shop/pack actions** (excl. `NextRound`) | 18,511 | **10,519** (9,210 RR78 + 1,309 AO) | **36.2%** |
| — *Shop Rerolls* | 4,561 | **7,632** (RR78) | **62.6%** |
| — *Joker Sells* | 2,457 | **789** (RR78) | **24.3%** |
| — *Joker Reorder Swaps* | 0 (masked out) | **1,309** (AO, across 660 exits) | **100.0%** |
| **All active gameplay decisions** (hand + active shop/pack) | 36,372 | **33,874** | **48.2%** |
| **All engine steps excl. forced `CashOut`** (`SelectBlind` + `NextRound` included) | 66,000 | **33,874** | **33.9%** |
| **All engine steps** (total `114,274`) | 80,400 | **33,874** | **29.6%** |

Even the remaining 43.3% of hand play (Antes 1–3) is heavily assisted by exact pre-computed Rust engine scoring (`obs["menu"]`, `obs["menu_high"]`, `obs["menu_discard"]`, `obs["menu_discard_ratio"]`), whose learned linear bias weights in `shop13c_s{1,2,3}` are `[1.42–1.55, 1.22–1.36, 0.16–0.39, 0.35–0.49, 0.58–0.83]` (`scripts/scored_menu.py:79`).

### Has the Network Itself Improved Recently?
**No.** Tracing every trained network on obs v2 shows a hard plateau since **`shop03`/`shop04c` (10–11 Nov 2026)**:

| Generation (Cumulative Steps) | What Changed in Training | Panel Arm A (Blinds / Wins) | Panel Arm AO (Blinds / Wins) | Fresh Deals AO (Blinds / Wins) | Promoted? |
|---|---|---:|---:|---:|---|
| `shop02` (1M, v1, `4a367be47`) | PPO on `shop01b` shop head, trunk frozen | 13.25 / 0.56% (v1) | — | — | Yes |
| `shop03` (2M, v1, `d355304fb`) | Unfrozen +1M on Rust 0.2.3 | 13.79 / 0.89% (v1) | — | — | Yes |
| `shop04c` (3M, v1 -> eval v2, `a93d01076`) | Plain +1M (v1); `shop04s` Spectral failed | 14.04 / 0.56% | 14.36 / 1.00% | — | Yes (base) |
| `shop08c` (4M, v1 -> eval v2) | Plain +1M; `shop08r` swaps failed (-0.04) | 14.17 / 1.56% | 14.48 / 1.44% | — | No |
| `shop10v` (4M, v2) | +1M plain on obs v2 from `shop04c` | 14.02 / 0.78% | 14.29 / 1.00% | — | Base for shop11–12 |
| `shop12c` / `shop12t` (5M, v2) | Plain vs. LH v2 imitation teacher | 14.13 / 1.22% (`t`: 14.29) | 14.43 / 1.11% (`t`: 14.53) | — | `c` kept; `t` NMR |
| **`shop13c`** / `shop13l` (6M, v2, `f5b67c5b7`) | Plain vs. late-start replay | **14.40 / 0.78%** (`l`: 14.47 / 1.89%) | **14.70 / 0.89%** (`l`: 14.78 / 2.33%) | — | **`c` frozen ever since**; `l` NMR |
| `shop18c/t/d` (7M, v2) | Teacher v2 vs. plain vs. fresh deals | — | 14.64 / 14.73 / 14.75 | 14.51 / 14.57 / 14.76 (2k) | None promoted |
| `shop19` R / F (7M, 18 copies, `2f0df1cff`) | Replay vs. fresh deals (`--reseed`) | 14.63 / 14.63 | 15.01 / 14.94 | 14.71 / 14.74 (1k; 2.0%) | Diagnostic only |
| `shop26c` C2-O P / O (7M, 30 copies, `e43d1218c`) | Plain vs. AO1-in-training; `OT` copier teacher failed | — | — | 14.64 / 14.61 (2k; 1.87% / 2.22%) | None promoted |

**Conclusion:** Between `shop04c` (3M steps) and `shop26c` (7M steps, 30 copies), the network's fresh-deal performance with AO moved by roughly **+0.25–0.30 blinds total**, and **zero** trained algorithmic interventions (`shop04s`, `shop08r`, `shop12t`, `shop13l`, `shop18t`, `shop26c O`, `shop26c OT`) cleared their pre-registered bar. The entire +1.60 blinds and 4× win-rate lift on `shop13c` (14.40 / 0.78% → 16.00 / 3.11%) is scripted.

---

## 3. Observation, Action Space, and Masks

### What the Network Sees (and Cannot See)
The observation dict (`shop13c_s1/final.zip`, `native/crates/balatro_native/src/env.rs:20-28`, `scripts/hand_features.py:213-226`, `scripts/rust_shop_view.py:374-385`) has **14 keys**:
- **Fed into the flattened trunk (3,875 floats total):** `global` (235), `hand_card` (8×15 = 120), `joker` (5×15 = 75), `consumable` (2×7 = 14), `shop_item` (10×9 = 90), `pack_card` (5×15 = 75), `entity_counts` (5), `hand_summary` (61), plus five 640-float sparse hand-play menus (`menu`, `menu_high`, `menu_hidden`, `menu_discard`, `menu_discard_ratio` = **3,200 floats**, 82.6% of the trunk input).
- **Fed only into the shop actor head (stripped from the trunk and critic by `ShopFreeExtractor`, `scripts/shop_head.py:67-72`):** `shop_actions` (32×62 = 1,984).

**Critical observation blind spots (all verified in code and live probes):**
1. **Upcoming Boss Blind and offered Skip Tags are 100% invisible.** Probing `make_env(obs_version="v2")` at Ante 1 `blind_select` on deal `100000` (Boss `bl_window`, Small tag `tag_coupon`, Big tag `tag_polychrome`) vs. deal `100001` (Boss `bl_hook`, Small tag `tag_uncommon`, Big tag `tag_foil`) yielded **0 differing floats across all 14 observation keys**. `global[135:159]` encodes *already-held* tags, not the tag offered for skipping; `obs_compat.py:20-23, 131-141` copies `BLIND_COLS` (`[18, 122:130]`) from the *previous* round when out of round, so the network enters every shop and blind select blind to the upcoming boss.
2. **Most Boss Blinds are indistinguishable even during the fight.** `global[122:130]` encodes only `(boss, disabled, mult/4, debuff_H, debuff_D, debuff_C, debuff_S, debuff_face)` (`scripts/obs_compat.py:131-141`). Live probe confirmed `bl_hook`, `bl_pillar`, and `bl_psychic` produce identical `[122:130] = [1, 0, 0.5, 0, 0, 0, 0, 0]` — as do The Eye, Mouth, Flint, Arm, Ox, Tooth, Serpent, Verdant Leaf, Crimson Heart, Cerulean Bell, and Amber Acorn.
3. **Joker/consumable/shop-item identities are single alphabetical scalars (`id / 299`) outside the shop actor.** `ShopHeadPolicy.key_emb` (`scripts/shop_head.py:89, 131-135`) is used *only* in `shop_logits` (actor only, `shop`/`pack_opening` only). During `selecting_hand` and `blind_select`, and in the **entire critic (`value_net`) across all phases**, card identities are raw floats `center_key_id / 299` (`scripts/rust_shop_view.py:141, 169, 185`). Moreover, jackdaw encodes pack Jokers/Tarots/Planets/Spectrals as face-down playing cards in `pack_card` (`scripts/shop_view.py:4-6`), so the critic is effectively blind inside Booster packs.
4. **Tarot/Spectral target cards are invisible in `shop_actions`.** `scripts/rust_shop_view.py:368-370` encodes only `NCARDS = len(fa.card_target) / 5`, never *which* hand cards are targeted. Every 2-card targeting row of Empress, Death, Hanged Man, Strength, etc. has an **identical** feature vector and therefore an identical logit; greedy play blindly defaults to the lowest indices `(0, 1)`.
5. **Joker conditional/target state is stripped.** `encode_joker` (`scripts/rust_shop_view.py:154-163`) sums all numeric fields of `ability["extra"]` into a single log-scaled scalar and drops all string fields — hiding target rank/suit/hand-type for Idol, Castle, Ancient Joker, Mail-In Rebate, To Do List, and Obelisk history.
6. **Hard entity caps drop cards silently.** `env.rs:22-24` caps `hand_card` at 8, `joker` at 5, and `consumable` at 2. In `shop26c` (`notes/decisions/rust_port/shop26/stageC/closeout/failure_facts.txt:50, 71`), **3,290 of 60,000 games** ended with 6 or 7 jokers (via Negative jokers); jokers 6+ are completely invisible in `obs["joker"]`.
7. **No deck enhancement/edition/seal summary.** `public_view.py:365-377` tallies only remaining ranks and suits (`hand_summary[28:46]`), omitting Steel, Glass, Gold, Lucky, Seal, and Edition counts in the draw pile.
8. **Stale `DiscardsLeftMemo` bug silently zeroes the discard menu.** Ported verbatim from a bug in Python jackdaw `42404f6` (`scripts/rust_view.py:151-168`, `scripts/discard_menu.py:27-29, 106`, `scripts/public_view.py:396`, `native/crates/balatro_native/src/discard.rs:39-64`), `DiscardsLeftMemo` only updates on a `PlayHand`. Before the first `PlayHand` of an episode (Ante 1 Small Blind) — and at the start of *any* blind following a blind whose last `PlayHand` had 0 discards left — `memo` is `0`, silently zeroing `menu_discard` and `menu_discard_ratio` even when 4 discards are available!
9. **Over-broad Gate F zeroing.** Under Wheel, House, Mark, or Fish (even if disabled!), `public_view.py:8-11, 312-318, 365-377` zeroes rank/suit tallies, discard histogram, draw proximity, outs, and the entire discard menu.

### Action Space and Masks: Decisions the Network Literally Cannot Make
1. **`ActionType.RerollBoss` (21) and `ActionType.BuyAndUse` (22) are completely deleted from enumeration** (`scripts/compat_env.py:57, 279-280`, `native/crates/balatro_native/src/table.rs:34, 144-145`). The agent can *never* use Director's Cut/Retcon to reroll a lethal boss, and can *never* Buy & Use a Planet/Tarot/Spectral directly from the shop (blocking Planet/Tarot buys whenever the 2 consumable slots are full).
2. **All card/joker reordering (`ActionType` 15–20) is masked out** (`scripts/balatro_wrappers.py:78, 269-272`, `table.rs:69-71, 237-241`). The agent can never reorder jokers (making `AO` mandatory) and never reorder hand cards (breaking Death tarot left-to-right copying, Raised Fist, Photograph/Hanging Chad, and Steel/Glass ordering).
3. **Arcana and Spectral packs are catastrophically truncated by `N_ROWS = 32`.** `ShopHeadPolicy._logits_from_latent` (`scripts/shop_head.py:155-156`) only scores indices `0..31` and sets indices `32..639` to `-1e8`. Because a single targeting Tarot (e.g., Empress, Death, Hanged Man, Sun/Moon/Star/World) expands to 36–92 action rows over an 8-card hand, **10 of 10 Arcana packs opened in a live probe of seeds `100000–100049` overflowed row 32 (38 to 185 legal actions)** — rendering later pack cards (`c_death`, `c_temperance`, `c_hermit`, `c_hanged_man`, `c_world`) completely unselectable (`logit = -1e8`)!
4. **Hand size > 8 disables `SlotHeadPolicy` and randomly drops combos.** When `hand_size > 8` (Juggler, Paint Brush, Palette, Troubadour, Turtle Bean), `SlotHeadPolicy` turns completely off (`scripts/slot_head.py:67`), `hand_card` drops cards 9+ (`env.rs:22`), and `CARD_COMBO_BUDGET = 218` (`compat_env.py:46, 102`, `table.rs:32, 116`) randomly drops 43%+ of combos (e.g., 218 of 381 for 9 cards), scrambling slot indices.
5. **`SellJoker` and `SellConsumable` are deleted during `round_eval`** (`compat_env.py:60, 290-291`, `table.rs:168-170`).
6. **In-blind `UseConsumable` sits in unheaded shifting slots (436–639).** Outside `shop`/`pack_opening`, `ShopHeadPolicy` is inactive and `SlotHeadPolicy` pads `0` past index 436 (`scripts/slot_head.py:35, 126`), leaving in-blind consumables to raw shifting `action_net` indices.
7. **De facto dead legal actions:** Across 60,000 games of `shop26c` C2-O (`failure_facts.txt:49, 70`) and 900 panel games of `shop13c` arm A, **`RedeemVoucher` was chosen 0 times**; across 900 panel games, **`SkipBlind` = 0**, **`SellConsumable` = 0**, and **`PickPackCard(Tarot)` = 3 (0.003/game)**.

---

## 4. Training Setup, Hyperparameters, Reward, Deals, and Silent Bugs

### Steps, Lineage, and Hyperparameters
Inspected directly from `shop13c_s{1,2,3}/final.zip` (`data` JSON) and `manifest.json`:
- **Lineage & steps:** `gapw01` (BC on 29,198 lookahead+C hand decisions) → `ft01` (1M PPO on Python `ca0c061`, shop C) → `shop01b` (DAgger BC of shop C, 6,000 games; `num_timesteps` reset to 0) → `shop02` (+1M PPO, trunk frozen, `42404f6`, obs v1) → `shop03` (+1M, unfrozen, Rust `0.2.3`, obs v1) → `shop04c` (+1M, obs v1) → `shop10v` (+1M, obs v2) → `shop12c` (+1M, obs v2) → `shop13c` (+1M, obs v2; **`num_timesteps = 6,006,272`**, `_n_updates = 24,440`). `shop19` and `shop26c` add +1M to 7.0M. On the Mac, 1M native Rust steps takes only **~21 minutes** (`README.md:75`).
- **Network architecture (`shop13c_s1/final.zip`):** **593,720 total parameters** — SB3 default **`[64, 64]` Tanh MLP** for both actor (`policy_net`) and critic (`value_net`). **83.5% of all parameters (496,000)** sit in two giant `(64, 3875)` linear input projections compressing 3,200 mostly-zero menu floats + 675 unnormalized state floats into 64 Tanh units. `slot_head` is `136 → 64 → 1` (8,833 params); `shop_head` is `64 → 64 → 1` with `key_emb(300, 8)` (38,673 params).
- **PPO hyperparameters:** `gamma = 0.99`, `gae_lambda = 0.95`, `learning_rate = 1e-4` (constant, never annealed), `ent_coef = 0.01`, `clip_range = 0.2`, `vf_coef = 0.5`, `max_grad_norm = 0.5`, `n_epochs = 10`, `n_steps = 512`, `batch_size = 1024`, `n_envs = 5` (`scripts/shop03..shop26c_mac_lanes.sh`), no `target_kl`, no observation/reward normalization (`VecNormalize`).
- **Discount horizon mismatch:** Winning runs span ~150–250 steps (mean 107 steps at 14.4 blinds; 127 at 16.0 blinds). At `gamma = 0.99` and `gae_lambda = 0.95`, `gamma * gae_lambda = 0.9405`, giving a **TD credit half-life of only 11.3 steps** and `<4.6%` weight 50 steps ahead — far too myopic for Ante 1–4 economy, vouchers, and scaling jokers that pay off in Antes 6–8.
- **Reward (`scripts/balatro_wrappers.py:214-219, 379-400`, `obscompat.rs:74-79`):** `+1.0` per blind beaten, `+1.0` per new ante, `+10.0` win, `-1.0` loss, `-0.02` per agent step, `0.0` truncation. Two structural side effects: (i) every active shop step (`BuyCard`, `Reroll`, `OpenBooster`, `UseConsumable`, `RedeemVoucher`) pays `-0.02` immediate penalty relative to exiting with `NextRound`; (ii) `SkipBlind` forfeits the `+1.0` blind reward directly while providing zero skip-tag visibility.

### Training Deals, Trainer Bugs, and Settings That Silently Do Nothing
1. **Silent CLI flag drop on every warm start (`scripts/train_ppo_baseline.py:888-896`):** When `--init-from` or `--resume` is set (every single run since `shop02`), `overrides` forwards *only* `--resume-lr`, `--resume-ent-coef`, and (if `--reseed`) `--seed`. Passing `--lr`, `--ent-coef`, `--gamma`, `--n-steps`, `--batch-size`, `--n-epochs`, `--net-arch`, `--activation`, or `--menu-init` **silently does nothing** — no error, no warning, and `manifest["args"]` still logs the ignored CLI values!
2. **Silent `--seed` no-op from `shop02` through `shop18` (`scripts/train_ppo_baseline.py:518-522`, commit `5a741f444`):** Until `shop19` added `--reseed`, `MaskablePPO.load` restored the parent zip's saved `seed` and re-seeded torch, numpy, and the env from it, ignoring `--seed` (which caused entry 58's `shop18d` misattribution, corrected in entry 59).
3. **Six-fold replay of identical training deals (`native/crates/balatro_native/src/env.rs:206`, `scripts/shop03..shop13_mac_lanes.sh`):** Because `episode_count` resets to `0` at every launch and `seed_prefix` stayed `TRAIN{K}x{worker}`, every 1M continuation in `shop02 → shop03 → shop04c → shop10v → shop12c → shop13c` (plus `shop04s`, `shop08`, `shop12t`, `shop13l`, `shop18c/t`) replayed the **exact same training deal stream from episode 0**! Only `shop19` introduced `--deal-seed`.
4. **Non-divisible rollout/minibatch sizing (`n_envs=5, n_steps=512, batch_size=1024`):** Every Mac lane since `shop03` (`scripts/shop03..shop26c_mac_lanes.sh`) creates a rollout buffer of **2,560 steps**, split into minibatches of `1024, 1024, 512` — an asymmetric half-sized tail minibatch on every single PPO epoch.
5. **Stale Adam optimizer moments carried across warm starts (`train_ppo_baseline.py:454, 671`):** `--init-from` restores Adam's `m_t`/`v_t` buffers even across `obs v1 → v2` transitions, frozen→unfrozen transitions, and reseeded runs.
6. **Stale `DiscardsLeftMemo` in obs v2 (`rust_view.py:151-168`, `discard.rs:39-64`):** Silently zeroes `menu_discard` / `menu_discard_ratio` on Ante 1 Small Blind and after any 0-discard blind.
7. **Catastrophic forgetting in `shop26c` OT (`scripts/shop_teacher.py:32, 130-135`, `failure_facts.txt:24-29`):** After the copier imitation loss shut off at update 195, updates 196–391 drove median held-out `P(sale)` down ~20–40× (from `0.025–0.166` to `0.0006–0.0036`).

---

## 5. How Experiments Are Judged: Is the Protocol Helping or Slowing Progress?

### Where the Protocol Has Helped
The project's rigor is genuinely admirable in three specific ways: it caught real simulator/leakage bugs (`run05` live-state mutation, `shop09` obs v1 hidden-info channels L1–L7, `shop18d` seed bug); it prevented false positives (`shop26c` C1 showed `+0.434` on 3 fixed copies, which properly failed to replicate at `-0.030, p=0.69` on 15 vs. 15 copies in C2-O, `README.md:93`); and paired deal evaluation gives sharp precision (`±0.08–0.12`) on fixed-checkpoint rules.

### How the Protocol Is Now Severely Slowing Progress
The quantitative trail shows that **process overhead has eclipsed RL engineering**:
1. **Massive bureaucratic-to-ML ratio:** In 18 days (`2026-11-08` to `2026-11-26`), the Rust campaign produced **1,444 rows** in `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (136 review rows, 81 advisor rows, 45 council rows, 39 freezes, 36 amendments, 50 corrections), **>10,385 lines** of pre-registrations, **259 advisor/council files (22,191 lines)** in `notes/decisions/rust_port/advisor/`, **94 single-round scripts (56,789 lines = 63.0% of all 90,145 lines in `scripts/*.py`)**, and **233 test files (85,395 lines)**. Over that entire span, the neural policy itself (`scored_menu.py` + `slot_head.py` + `shop_head.py` = **411 lines**) had **zero architectural upgrades**.
2. **Structurally underpowered 3-copy training tests kill real ideas while over-testing trivial scripts:** `shop19` (`2f0df1cff`) proved copy-to-copy spread is `s = 0.144` (CI `0.103–0.237`; `shop26c` C2-O measured `s = 0.201`), requiring **15–40 copies per arm** to detect `+0.15` blinds. Every 3-copy trained experiment (`shop04s`, `shop08r`, `shop12t`, `shop13l`, `shop18t`) was foredoomed to `NO MEASURED READING` — including `shop13l` (late starts), which **nearly tripled panel wins (8 → 21)** yet was discarded because its 3-copy `mean_blinds` CI spanned zero (`README.md:75`).
3. **Compute inverted toward slow script evals instead of fast RL training:** 1M PPO steps take **21 minutes** on the Mac (`README.md:75`), whereas evaluating 3,000 games of `LHF2RR78AOa4` takes **~14 hours** (`README.md:90`). Rounds 28–33 (`B1`, `LHF`, `DC`, `LD`, `Round 32`, `Round 33`) spent ~7 days of wall-clock time, dozens of Mac hours, and 3–5 code-review rounds per pass on zero-training diagnostics/scripts that yielded **+0.153 blinds and +0.0003 win rate total** (`Round 29`, `README.md:90`), while `Round 32` burned 11+ Mac hours and returned **0 validated cells** (`README.md:94`) and `Round 33` required 5 review rounds on watchdog bookkeeping only to stop at Gate 3 (`+0.2373` vs `+0.24`, `round33/results/gates.txt`).
4. **The "one tiny change from the frozen baseline" local minimum:** Requiring every experiment to be a single incremental perturbation from `shop13c` with a 400-line pre-registration and a 3-round council makes bold, coupled RL changes (entity-embedding architecture + obs v3 + action-space fixes + `gamma=0.998` + 30M-step fresh training) practically impossible to run.
5. **Reused panel & single-lineage lock-in:** All `shop13c` copies stem from 3 legacy obs-v1 Python-engine ancestors, and 50+ evaluations on `100000–100299` exhausted the 300-seed panel as a confirmatory test set.

---

## 6. Ranked List of the 10 Biggest Shortcomings (with Evidence & Concrete Fixes)

### 1. Severely Under-Capacity, Mis-Structured Neural Architecture (64×64 MLP, Raw 3,875-Dim Input, Shop-Blind Critic)
- **Evidence:** `shop13c_s1/final.zip` has 593,720 params: SB3's default `[64, 64]` Tanh MLP where 83.5% (496,000) of params sit in two `(64, 3875)` input matrices fed 3,200 mostly-zero menu floats + 675 unnormalized state floats. `ShopFreeExtractor` (`scripts/shop_head.py:67-72`) strips `shop_actions` from both trunks (so the critic never sees `shop_actions` or real pack card identities, `scripts/shop_view.py:4-6`), and `key_emb` (`shop_head.py:89, 131-135`) is absent from hand play, blind select, and the critic — leaving joker/consumable/shop IDs as raw ordinal floats `id/299` (`scripts/rust_shop_view.py:141, 169, 185`).
- **Concrete fix:** Build a clean entity-centric actor-critic (`256–512` hidden width, LayerNorm + SiLU/ReLU): embed every Joker, Consumable, ShopItem, PackCard, and HandCard via shared `key_emb` + attribute MLPs and pool/attend across entities (DeepSets or 2-layer Transformer) for **both** actor and critic; remove the 3,200-float menu arrays from the trunk (pass menu features only into the per-slot hand head); give the critic pooled `shop_actions` and real pack-card encodings.

### 2. Severe Observation Blind Spots on Public Game State
- **Evidence:** Live probe on deals `100000` vs `100001` at Ante 1 `blind_select` shows **0 differing floats** — neither the upcoming Boss Blind nor the offered Small/Big skip tags appear in `obs`. `global[122:130]` (`scripts/obs_compat.py:131-141`) leaves `bl_hook`, `bl_pillar`, `bl_psychic`, `bl_needle`, `bl_water`, `bl_eye`, `bl_mouth`, `bl_leaf`, `bl_heart`, `bl_bell`, `bl_acorn` indistinguishable; `env.rs:22-24` drops jokers >5 (affecting 3,290/60,000 `shop26c` games, `failure_facts.txt:50, 71`) and hand cards >8; `public_view.py:365-377` omits deck enhancement/edition/seal counts; `rust_shop_view.py:154-163` drops joker string targets (Idol, Ancient, Castle, To Do List, Mail-In Rebate).
- **Concrete fix:** Ship **obs v3** (strictly public-only): add upcoming-ante boss one-hot (28 bosses), active boss one-hot, offered Small/Big skip-tag one-hots (24 tags each), deck counts by enhancement/edition/seal, joker target rank/suit/hand-type encodings, expand entity slots (`joker` 8+, `hand_card` 12+, `consumable` 4+), and preserve face-up public tallies under Gate F without leaking hidden cards.

### 3. Truncated and Incomplete Action Space (32-Row Pack Cutoff, Target-Blind Tarots, Deleted `BuyAndUse`/`RerollBoss`, Masked Hand Reordering)
- **Evidence:** `scripts/shop_view.py:39` and `scripts/shop_head.py:155-156` assign `logit = -1e8` to every shop/pack action past index 31; live probe showed **10/10 Arcana packs** in `100000–100049` have 38–185 legal actions, making pack cards 1–4 (`c_death`, `c_temperance`, `c_hermit`, `c_hanged_man`) unselectable. `rust_shop_view.py:368-370` omits `card_target` identities, giving all targeting combos identical logits. `compat_env.py:57, 279-280` and `table.rs:34, 144-145` delete `RerollBoss` (21) and `BuyAndUse` (22); `balatro_wrappers.py:78, 269-272` masks hand swaps (17–18); `slot_head.py:67` shuts off `SlotHeadPolicy` when `hand_size > 8`.
- **Concrete fix:** Re-enable `ActionType` 21 (`RerollBoss`) and 22 (`BuyAndUse`); replace the flat 32-row shop/pack table with a variable-length or factored action head (step 1: choose shop/pack item; step 2: select target hand cards from `hand_card` embeddings) so Arcana/Spectral packs are never truncated and targeting sees card identities; replace fixed 8-card `SlotHeadPolicy` with a dynamic hand-card set scorer up to 12+ cards; allow bounded hand reordering (or ordered targeting for Death) while retaining `AO` for joker ordering.

### 4. Myopic Credit Assignment (`gamma=0.99`, `gae_lambda=0.95`) and Reward Mechanics That Penalize Skipping and Shop Activity
- **Evidence:** `shop13c_s{1,2,3}/final.zip` uses `gamma=0.99, gae_lambda=0.95` (TD half-life 11.3 steps, `<5%` credit at 50 steps vs. 150–250 step wins). `balatro_wrappers.py:214-219, 379-400` gives `+1` per blind, `+1` per ante, `+10` win, `-1` loss, `-0.02` per agent step: skipping a blind forfeits `+1.0` directly (`0` skips in 900 panel games), and multi-step shop investment pays `-0.02`/step against `NextRound`.
- **Concrete fix:** Without adding any strategy terms to the reward: increase `gamma` to `0.997–0.999` and `gae_lambda` to `0.98`; re-balance reward weights so terminal wins dominate early shaping (e.g., ante-cleared + larger `r_win` instead of per-Small/Big-blind `+1` that punishes skipping); remove `-0.02` on non-idle shop/pack actions (use a clean per-visit cap on free/looping moves instead); add PopArt or `VecNormalize` return normalization for critic stability.

### 5. Training Stagnation on a 6M-Step Obs-v1 Legacy Lineage with Tiny 1M Budgets and Six-Fold Deal Replay
- **Evidence:** `shop13c` (`num_timesteps = 6,006,272`) descends from Python-engine obs-v1 models (`gapw01 → ft01 → shop01b → shop02 → shop03 → shop04c`) and replayed `TRAIN{K}x{worker}_0..` from counter 0 six consecutive times (`env.rs:206`, `scripts/shop03..shop13_mac_lanes.sh`). Every continuation from `shop04c` through `shop26c` ran only +1M steps (~21 min on Mac, `README.md:75`) at constant `lr=1e-4`, staying flat at 14.0–14.7 blinds.
- **Concrete fix:** Once items 1–4 land, train fresh obs-v3 networks **from scratch** for **20M–50M+ steps per copy** (hours, not weeks, on native Rust + batched training), using strictly disjoint, non-repeating deal streams (`--deal-seed` + persistent episode offset), cosine/linear LR decay, and `AO` active in training from step 0.

### 6. Learned Shop Collapse: Cash Hoarding, Zero Voucher/Tarot/Deck-Building Play, and 50% Undo of Scripted Upgrades
- **Evidence:** In `shop26c` C2-O (`failure_facts.txt:37-52`), median shop-entry cash climbs from `$76` (Ante 5) to `$153` (Ante 8, p90 `$193`), 74–75% of Ante 8 visits enter with `$50+` and buy no joker/planet and open no pack, **`RedeemVoucher` = 0 in 60,000 games**, 98.0% of Blueprint opportunities are passed over (1,579/1,611), and Tarot buys average `0.01/visit`. In Round 33 (`handoff.md:12`), the agent later **sold 49.91% of R's score-checked joker upgrades**.
- **Concrete fix:** Address root causes in items 1–4 (shop/pack-aware critic, `BuyAndUse`, full Arcana pack visibility, higher `gamma`, zero shop step penalty) plus phased entropy scheduling (higher initial entropy annealed down) and AO-in-training from step 0 so the agent actually explores vouchers, packs, Planets, and Tarots and learns to keep high-synergy jokers.

### 7. Over-Reliance on Slow, Brittle Test-Time Scripts (`LHF`, `RR78`) That Mask Network Stagnation
- **Evidence:** In `LHF2RR78AOa4` (900 panel games, `data/jackdaw_0.2.3/shop_baseline/shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4/`), scripts make **48.2% of active gameplay decisions** (56.7% of hand play with 66.6% override rate; 62.6% of shop rerolls; 100% of joker swaps), provide 100% of the lift from `shop13c` arm A (14.40 / 0.78% → 16.00 / 3.11%), and cost 73–115 worker-s/game (`README.md:82, 90`). Four separate attempts to distill scripts back into the network (`shop12t`, `shop18t`, `shop26c OT`, `Round 33`) failed or stopped.
- **Concrete fix:** Keep `AO` (project rule) as the sole permanent scripted layer inside both training and eval; halt adding new heuristic shop/hand scripts onto frozen `shop13c`; if decision-time search is desired later, invest in neural-guided search (learned value + prior with Gumbel/MCTS self-play) where search directly trains the network, rather than hand-coded Python lookahead bolted onto a frozen MLP.

### 8. Trainer Bugs and Silent No-Ops
- **Evidence:** `scripts/train_ppo_baseline.py:888-896` silently ignores `--gamma`, `--n-steps`, `--batch-size`, `--n-epochs`, `--lr`, `--ent-coef`, `--net-arch`, `--activation`, and `--menu-init` on `--init-from`/`--resume` while logging them in `manifest["args"]`; `--seed` was silently ignored before `shop19`'s `--reseed` (`5a741f444`); `n_envs=5, n_steps=512, batch_size=1024` yields a half-sized 512-step tail minibatch every epoch (`shop13c_s1/final.zip`); `--init-from` carries stale Adam state across obs/architecture/seed changes (`train_ppo_baseline.py:454, 671`); `DiscardsLeftMemo` (`rust_view.py:151-168`, `discard.rs:39-64`) silently zeroes the discard menu before the first play and after 0-discard blinds.
- **Concrete fix:** Make `train_ppo_baseline.py` fail loudly when any non-default training flag is passed on `--init-from`/`--resume` without explicit override support; add `--reset-optimizer`; assert `(n_envs * n_steps) % batch_size == 0`; replace `DiscardsLeftMemo` with live `game.discards_left > 0` in obs v3.

### 9. Heavyweight Experimental Protocol Overhead Bottlenecking RL Iteration
- **Evidence:** 18 days of the Rust campaign generated 1,444 campaign TSV rows, >10,385 lines of preregs, 259 advisor files (22,191 lines), 94 one-off `shopNN_*/roundNN_*` scripts (56,789 lines = 63% of `scripts/`), and 85,395 lines of tests — while training zero new architectures and spending ~10 days on zero-training script/diagnostic rounds (`B1`, `LHF`, `DC`, `LD`, `Round 32`, `Round 33`) that added +0.15 blinds and +0.0003 win rate. Meanwhile `shop19` showed 3-copy trained runs (`s = 0.144–0.201`) cannot even resolve `+0.15`-blind effects.
- **Concrete fix:** Split the workflow into two explicit tracks: (a) **Fast exploratory RL track** (brief hypothesis, one shared eval harness, 3–5 copies targeting large >+2–5 blind / +5–15% win-rate leaps, no per-round 500-line checker scripts or multi-round councils), and (b) **Confirmatory pre-registration track** reserved strictly for promoting a new champion recipe or recording headline numbers on a fresh held-out deal block.

### 10. Optimizing `mean_blinds` Instead of `win_rate` / Late-Ante Scaling
- **Evidence:** The system already clears Antes 1–3 at >90%, then collapses in Antes 5–8 (`per_seed.csv`, `round29_lhf_980000/pairs.csv`), losing Ante 8 Bosses at a median 52% of target chips (`README.md:92`). Optimizing `mean_blinds` rewarded `Round 29` LHF (`+0.153` blinds, **`+0.0003` win rate**) while discarding `shop13l` (late starts: panel wins **8 → 21**, `+163%`, `eval_summary.csv:128-139`) as `NO MEASURED READING` on `mean_blinds`.
- **Concrete fix:** Gate major RL recipe candidates on **win rate (Ante 8 clear) and Ante 6–7 survival** on 1,000+ fresh deals alongside `mean_blinds`, so architectural and RL changes that build late-game ×Mult/economy/deck scaling are rewarded rather than drowned out by Ante 4–5 noise.
