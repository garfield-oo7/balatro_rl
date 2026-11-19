# Balatro RL: the current training and evaluation process (as of 19 Nov 2026, about 13:00 SGT)

Paths are relative to `/home/lostcase/personal_projects/balatro_rl` unless they start with `/`.
"WT" = the work-branch checkout `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`.

## 0. Read this first: what "now" means

- **No network is being trained right now.** The project works with **three fixed trained copies, the
  `shop13c_s1/s2/s3` finals** (trained 14 Nov), and adds **scripted test-time rules** on top of them. Each rule is
  judged on a fresh block of game deals. The last two training experiments (shop18, shop19) gave no measured gain,
  and shop19 showed that 3 copies per arm cannot detect a gain of +0.15 blinds (about 15 copies per arm needed;
  README.md:81). That is why the copies stayed fixed.
- **Current reference recipe: `shop13c` copies + `LH2RAOa4`** (README.md:83, shop21, "LH2RAOa4 is the new reference").
- **`main` is behind the work branch.** `main` (221e5ee0e) ends at Round 24's close. `origin/jackdaw-rust-upgrade`
  (8a1333648) is 49 commits ahead and holds **shop25, whose Stage B is running now**. The top of
  `notes/decisions/handoff.md` on `main` is stale (it still says Round 24 is next); the current handoff is
  `WT/notes/decisions/handoff.md`.
- shop25 = rule **RR** (R plus up to 5 score-checked rerolls at the shop exit, Antes 4-6). Stage A (150 deals,
  descriptive only): RRAO - RAO **+0.591 +/- 0.252** (`WT/notes/decisions/rust_port/round25/stageA/readoutA.txt`).
  Stage B: LH2RRAOa4 vs LH2RAOa4 on 1,250 fresh deals 964000-965249, in 26 chunks
  (`WT/notes/decisions/rust_port/round25/chunks.tsv`); the handoff lists B01-B07 and B26 as done. No verdict yet.

## 1. Environment

- **Game:** Balatro, Red Deck, White Stake, in the `jackdaw` simulator, Rust engine 0.2.3. Training steps the whole
  env stack inside our own Rust crate `native/crates/balatro_native/` (pinned to jackdaw source cb107f4 = v0.2.3 +
  score API 597d581; manifest of shop13c_s1). Evaluation uses the official jackdaw 0.2.3 release wheel (README rows).
- **Vector env:** `scripts/native_vec_env.py` `NativeVecEnv` holds N independent games and steps them on a Rust
  thread pool (docstring lines 1-27). An env that ends is reset in the same step (autoreset). Each env plays its own
  stream of deals `TRAIN<seed>x<env>_<n>` (`scripts/train_ppo_baseline.py` `deal_prefix`, lines 501-506;
  `scripts/native_env.py:60`). Training never sees panel deals.
- **Evaluation** does not use the native vector: it runs one game at a time through the Python wrapper stack
  (`scripts/rust_shop_panel.py` -> `rust_scripted_shop.play_seed`), in parallel worker processes, so the rules of
  section 6 can step in.
- **Episode = one full run**, Ante 1 until a loss or the Ante 8 Boss win (the wrapper ends the episode at the win:
  `scripts/balatro_wrappers.py` note 7; Rust `obscompat.rs:509-512`).
- **Step cap:** 600 engine steps (`--max-steps` default 600, train_ppo_baseline.py:391; `env.rs:241`
  `truncated = step_count >= max_steps`). A cut-off episode gets reward 0 for the cut, not the loss penalty
  (`R_TRUNCATION = 0.0`, obscompat.rs:79). At evaluation, a rule's scripted steps raise the cap so they do not use it up
  (`scripts/joker_order_rule.py` docstring, "Executor").
- **Dead end:** if the simulator offers no legal action, the episode ends as truncated and is logged
  (balatro_wrappers.py note 4; obscompat.rs:526-538).
- **Levels (AGENTS.md):** L1 hand play only, L2 antes with a scripted shop, L3 the full run including the shop.
  The current agents are L3: the network plays its own shop.

## 2. Observation (what the network sees)

Observation version **v2** ("only what a player can see", `scripts/public_view.py` docstring). It is a dictionary
(`scripts/native_env.py:32-55`, and the space saved inside `shop13c_s1/final.zip`):

| Key | Shape | What it is |
|---|---|---|
| `global` | 235 | Run-level numbers: phase one-hot (index 1 hand play, 3 shop, 4 pack: `shop_head.py:56`, `slot_head.py`), hand size (index 15), discard histogram (159:211), draw proximity, interest bracket (229), outs (230:232) (`public_view.py:8-10`). Full layout of all 235: UNVERIFIED here (jackdaw's `observation.rs`; see `site/step1_simulator.html`) |
| `hand_card` | 8 x 15 | The cards in hand |
| `joker` | 5 x 15 | Held jokers |
| `consumable` | 2 x 7 | Held Tarot / Planet / Spectral cards |
| `shop_item` | 10 x 9 | Items on offer in the shop |
| `pack_card` | 5 x 15 | Cards in an opened booster pack |
| `entity_counts` | 5 | How many rows of each of the five tables are real |
| `hand_summary` | 61 | Best score vs chips still needed, whether it clears, best per hand type, cards short of a straight / flush, what is left in the draw pile by rank and suit (never its order) (`scripts/hand_features.py`, `scripts/honest_view.py` docstrings) |
| `menu`, `menu_high`, `menu_hidden` | 640 each | For each PlayHand action slot: lowest and highest possible score / chips needed, and a flag for combos with a face-down card (`scripts/scored_menu.py`, `honest_view.py`) |
| `menu_discard`, `menu_discard_ratio` | 640 each | For each Discard slot: estimated chance that a play clears after the discard, and mean score ratio, from 6 sampled draws (`scripts/discard_menu.py`) |
| `shop_actions` | 32 x 62 | One row per shop action (type, cost, affordable, the item's features, a key id for a learned embedding) (`scripts/shop_view.py`) |

- Size: the main network body reads **3,875 numbers** (everything except `shop_actions`; `shop_head.py` docstring last
  paragraph; my sum of the shapes agrees). The shop head also reads the 32 x 62 = 1,984 `shop_actions` numbers.
- **v2 hiding rules** (`public_view.py:7-29`): with face-down bosses (Wheel, House, Mark, Fish) the deck tallies and
  discard menu are zeroed; with a face-down joker (Amber Acorn) every score-derived channel is off; Stone cards have
  no rank or suit; `times_played` is always 0.

## 3. Action space and masks

- One flat list of **640 actions** (`--actions 640`, `scripts/shop13_mac_lanes.sh:95`). In hand play the slots are
  every 1-5 card combination of the hand as PlayHand, then the same as Discard (218 each for 8 cards), then the rest
  (`scripts/slot_head.py` docstring; balatro_wrappers.py note 5). In the shop the slots are Reroll, BuyCard,
  SellJoker, SellConsumable, UseConsumable, RedeemVoucher, OpenBooster, PickPackCard, SkipPack, NextRound, and
  between blinds SelectBlind / SkipBlind / CashOut (`train_ppo_baseline.py:68` `ACTION_SHARE_TYPES`).
- **Mask:** MaskablePPO only chooses among legal actions. On top of the engine's mask the wrapper removes:
  - **idle actions** (sort hand, swap hand cards, swap jokers: types 15-20), which change nothing and caused run01's
    stall (`balatro_wrappers.py:78` `IDLE_ACTION_TYPES`, `action_masks` at :264; Rust `table.rs:68-69, 228`);
  - under **Cerulean Bell**, every play/discard that leaves out the forced card, and consumable uses the engine
    would refuse (`balatro_wrappers.py` `action_masks` :264 and `bell_guard` :102).
- Joker swaps stay hidden from the network; the AO rule (section 6) makes them at test time.

## 4. Reward

Our own table, the same in Python and Rust (`balatro_wrappers.py:214-219`; `obscompat.rs:74-79, 492-521`):

| Event | Reward |
|---|---|
| each agent step | -0.02 |
| each blind beaten | +1 |
| each new ante reached | +1 |
| win (Ante 8 Boss beaten) | +10 |
| loss | -1 |
| cut off by the step cap | 0 |

- This is a **shaped** reward (progress terms per blind and ante) plus a terminal win/loss term. jackdaw's own
  reward is ignored. The step cost makes an endless stall (-2 discounted) worse than losing (wrapper note 2).
- Project rule: strategy ideas (teachers, late starts, rules) are never reward terms (AGENTS.md; README rows shop12-14).

## 5. Algorithm and hyperparameters

- **MaskablePPO** (sb3-contrib), policy class `ShopHeadPolicy` (`scripts/shop_head.py`), on CPU.
- **Network** (read from `jobs/shop25/run/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/final.zip` and
  `manifest.json`): `net_arch` not set = SB3 default, **two hidden layers of 64, tanh**, separate policy and value
  branches. Added heads:
  - menu bias: `logits += w * menu` channels, 5 learned weights (`scored_menu.py`);
  - slot head 136 -> 64 -> 1, scores each play/discard slot from its own cards (`slot_head.py`);
  - shop head: in shop and pack phases the logits come from a per-row scorer over `shop_actions` with an 8-wide
    joker-key embedding and the offered items (`shop_head.py`, `offers=True`).
- **Values in the saved shop13c_s1 model:** n_envs 5, n_steps 512 (rollout 2,560 steps), batch 1,024, n_epochs 10,
  gamma 0.99, gae_lambda 0.95, clip 0.2, vf_coef 0.5, max_grad_norm 0.5, **learning rate 1e-4, ent_coef 0.01**
  (the lane passes `--resume-lr 1e-4 --resume-ent-coef 0.01`, shop13_mac_lanes.sh:95). The argparse defaults
  (lr 3e-4, 300k steps, n_envs 8; train_ppo_baseline.py:384-390) are NOT the current recipe, and that file's module
  docstring (Discrete(500), jackdaw reward) is out of date.
- **Flags of the current recipe:** `--native --shop-actions --discard-menu --actions 640 --seed-in-prefix
  --obs-version v2 --init-from <parent final.zip>`, +1,000,000 steps per experiment (`LANE_STEPS`, lanes line 88).
- **How the copies were built (a chain of warm starts, each `--init-from` the previous final):** hand play cloned
  from a scripted lookahead teacher (teacher01 / slot01 / gapw01, behaviour cloning, no PPO) -> ft01 (PPO 1M with
  scripted shop C) -> shop01b (shop head cloned from shop C) -> shop02 (PPO 1M on the shop head, hand play frozen)
  -> shop03 (1M, hand play unfrozen, first on Rust) -> shop04c (1M) -> shop10v (1M on obs v2) -> shop12c (1M) ->
  **shop13c (1M)** (README.md:60-65, 66, 72, 74, 75, 86). Verified from a manifest: only shop13c <- shop12c
  (`init_from` sha256 1b829908...). The earlier links come from README rows: UNVERIFIED against manifests. shop13c_s1's
  counter reads 6,006,272 steps, of which the last 1M are shop13c's own.
- **Seeds:** 3 copies per recipe (`--seed 1/2/3`), each with its own training deals. A warm start keeps the parent's
  PPO seed unless `--reseed` (shop19, train_ppo_baseline.py:476).
- **Checkpoints:** warm-start runs save milestone checkpoints; `--keep-ckpt 2` keeps the newest two plus one per
  million steps (train_ppo_baseline.py:406-412, 885-892; AGENTS.md storage rules). Final model `final.zip` with
  `manifest.json` (flags, git commit, engine hash, parent sha256).
- Speed: a 1M-step continuation took about 21 min (README.md:75 "training 21 + 23 min").

## 6. Test-time rules layered on the trained network

Arms are defined in `WT/scripts/rust_scripted_shop.py:49-119`. A rule's steps are "scripted": no step cost, not
counted as agent steps.

| Letter | Meaning | Where | In LH2RAOa4? |
|---|---|---|---|
| **A** | The network plays everything itself, own shop (the plain arm) | ARMS "A" | base |
| **O** (in AO) | **Joker-order rule**: at the network's shop exit in Antes 3-8, reorder the jokers to the order with the highest Mult score (Blueprint/Brainstorm chains included). Skipped with Baseball Card, Ceremonial Dagger, pinned, <2 or >6 jokers | `scripts/joker_order_rule.py` (shop07) | **yes** |
| **LH2** | **Lookahead hand rule v2**: a scripted search replaces the network's PlayHand / Discard choice (8 sampled draws, depth 2), on an honest view (deck order never read, its own random numbers). v2 **steps aside** when cards are face down, a joker is hidden, or the Stone suppression applies: then the network's own choice stands (`LookaheadHandV2.choose` returns None; ARMS comment for "LH2"; README.md:73). The network still picks consumable uses and sales | `scripts/lookahead_hand_rule.py` `LookaheadHandV2` (shop09/shop11) | **yes** |
| **a4** | LH2 acts from **Ante 4** on instead of Ante 5 (`lh_var=(8, 2, 4, False, 8)` = draws, depth, from ante, no peek, to ante) | ARMS "LH2AOa4" (shop20) | **yes** |
| **R** | **Replacement rule**: at the shop exit in Antes 4-6, with a full board and a joker on offer, score every allowed sell-one / buy-one pair on 32 sampled hands; make at most one trade if the new board scores >= 15% higher, a paired lower bound is positive, and $25 stays | `scripts/replacement_rule.py` (shop21) | **yes** |
| C | **Scripted shop C**: a rule-based shop makes every shop and pack decision (joker value = score with it minus without it). The older L2-style arm | ARMS "C", `scripts/rust_scripted_shop.py` | **no** |
| V (AOV) | Voucher rule: redeem a whitelisted voucher when $25 stays | `scripts/voucher_rule.py` (shop19) | no: no measured reading -0.010 +/- 0.088, "set aside" (README.md:81) |
| OH, P/X/F/FS/O | The owner's shop habits and their parts | `scripts/owner_habits_rule.py` (shop14-16) | no: OHAO - AO -0.169 +/- 0.169, no measured reading (README.md:76) |
| AF | Ban on buying Popcorn / Ice Cream | shop06 | no: HURTS -0.29 (README.md:68) |
| AM / AR | Forced extra rerolls while rich | shop05 | no |
| RB | R scored against the coming boss | shop22 | no: stopped for low exposure (README.md:84) |
| RR | R plus up to 5 score-checked rerolls | `WT/scripts/replacement_rule.py` (shop25) | under test now |

So **LH2RAOa4 = shop13c network (own shop, Antes 1-3 hand play) + LH2 hand play from Ante 4 (network's choice when LH2 steps aside) + R at shop exit
(Antes 4-6) + AO joker order at shop exit (Antes 3-8)**. Order at a shop exit: R, then AO, then NextRound
(`replacement_rule.py` docstring).

## 7. Evaluation

- **Greedy play:** the network takes its most probable legal action (`deterministic=True`,
  `WT/scripts/rust_scripted_shop.py:1401`; the shop25 readout says "greedy"). "Sampled" (drawing from the
  policy) was used in older diagnostics, not in current verdicts.
- **Two kinds of deal sets, not comparable with each other:**
  1. **The panel:** 300 fixed deals 100000-100299 (`scripts/rust_shop_panel.py`, `PANEL = dict(seeds=300, offset=100_000)`). 3 copies x 300 = 900
     games. Used for trained recipes up to shop13 (and shop18 as a secondary).
  2. **Fresh blocks:** since shop17, each test-time rule is judged on deals nobody has played (for example
     952000-952449 for shop21), (reason not sourced here: UNVERIFIED; shop17's confirmation on fresh deals 910000-910299 is the first, `notes/decisions/rust_port/shop17_plan.md:101`). A block is "spent" after use;
     the handoff keeps the list of unseen blocks.
- **Paired comparison:** both arms play the same deals with the same copies. Per deal, take the mean over the three
  copies of (arm 1 blinds - arm 2 blinds); the result is the mean over deals.
- **Confidence interval:** 95% half-width = 1.96 x sd / sqrt(N deals) (`notes/decisions/rust_port/shop21_plan.md:296-297`;
  shop13 plan line 62 for the panel, N = 300).
- **Verdict** (shop21_plan.md:299-304), in this order: invalid evidence -> no verdict; exposure gate missed (the rule
  acted in too few games) -> no verdict; else **HELPS** = lower end above 0, **HURTS** = upper end below 0, otherwise
  **NO MEASURED READING**. Strict inequalities. shop25 adds: HELPS also needs the exposure gate in every copy
  (`WT/notes/decisions/rust_port/shop25_plan.md:153-159`).
- **Around the number:** the plan is frozen (sha256 + commit) before data; a small Stage A sizes Stage B and checks
  stop rules; validity gates (no masked action taken, no dead end, no truncation, model and engine hashes pinned,
  games identical until the rule first acts); a loophole review; an independent reviewer (GPT-6.2-Sol, since 19 Nov
  a Sol + Opus council) must AGREE (`notes/campaign_protocol.md`, `notes/minimum_tests.md`).
- **Scope limit stated in every row:** these intervals cover deal luck for three fixed copies, not training luck.
  Wins are reported as counts and called descriptive; no win-rate claim is made.
- **Training comparisons** need the training copy as the unit: shop19 used t(12) over 18 copies (README.md:81).
- Records: `data/jackdaw_0.2.3/` (panel summary, per_seed, win_panel), `data/shop21_rao_952000/` and similar per
  fresh block; `data/runs.csv` covers only the early runs.

## 8. Headline results timeline

Mean blinds beaten per game (24 = a win). "x / y / z" = copies 1 / 2 / 3. Rows on different deal sets or engines are
not directly comparable. Source: README.md results table (line numbers given), unless noted.

| When | Agent | Deals | Blinds beaten | Wins | Source |
|---|---|---|---|---|---|
| 15 Oct | random | panel | 0.00 | 0 | README:94 |
| 15 Oct | run01 (jackdaw reward, idle allowed) | panel | 0.00, learned to stall | 0 | README:95; data/runs.csv |
| 15 Oct | run02 (own reward, idle masked, 1M) | panel | 2.06 +/- 0.24 (best of 4 seeds; others 0.79, 0.66, 0.43) | 0 | README:96-97 |
| Oct | run03 recipe 5M, 4 seeds | panel | 2.90 +/- 0.48 | 0 | README:109 |
| Oct | run04 (full 218-combo table, 2M) | panel | 3.95 +/- 0.23 | 0 | README:107 |
| Oct | run06 (scored menu, 5M) | panel | 7.84 +/- 0.42 | 0 | README:103 |
| Oct | run07 (honest observation, 5M) | panel | 7.76 +/- 0.12 | 0 | README:102 |
| Oct | run07 + scripted shop C | panel | 11.21 / 11.74 / 11.38 | best game reached 24 blinds; win count not read here | README:101 |
| Oct | scripted lookahead + shop C (no training) | panel | 13.09 +/- 0.49 | 2 | README:93 |
| Nov | ft01 + C | panel | 11.06 / 11.24 / 11.29 | 4 / 2 / 4 of 300 | README:60 |
| Nov | shop01b, own shop (cloned) | panel | 10.27 / 10.44 / 10.61 | 1 | README:63 |
| Nov | **shop02**, own shop trained by PPO | panel | 13.07 / 13.06 / 13.60 (HELPS +2.81 +/- 0.39 over shop01b) | 5 of 900 | README:65 |
| Nov | shop03 (Rust engine) | panel | 13.55 / 13.60 / 14.22 | 8 of 900 | README:86; AGENTS.md |
| Nov | shop04c | panel | 13.92 / 14.17 / 14.37 | 8 of 900; 3,000-deal win panel 0.97 / 1.20 / 0.87% | README:66 |
| Nov | shop04c + AO (shop07) | panel | 14.26 / 14.45 / 14.69 | n/a | README:69 |
| 14 Nov | **shop13c** + AO | panel | 14.62 / 14.82 / 14.66 (A: 14.19 / 14.50 / 14.51) | 8 of 900 (2 / 1 / 5) | README:75 |
| Nov | shop13c + LH2AOa4 vs LH2AO (shop20) | fresh 951000-951799 | 14.86 / 15.10 / 15.09 vs 14.71 / 14.87 / 14.97; **HELPS +0.160 +/- 0.077** | 42 vs 40 of 2,400 | README:82 |
| 17 Nov | **shop13c + LH2RAOa4** vs LH2AOa4 (shop21) | fresh 952000-952449 | **15.36 / 15.09 / 15.31** vs 15.08 / 14.71 / 14.95; **HELPS +0.340 +/- 0.086** (CI +0.254 to +0.426) | **44 vs 31 of 1,350** (3.3% vs 2.3%, descriptive) | README:83 |
| 18 Nov | shop22, RB (boss-aware R) | fresh 961100-961249, AO player | stopped: RB differed from R in 24 of 450 games (needed 45); +0.011 +/- 0.058 descriptive | 7 vs 7 of 450 | README:84 |
| 19 Nov | Round 24 facts pass (no games) | replays of shop21 | clear-chance estimate ranks boards well (AUC 0.975) but a one-joker trade helps before only 6.3% of Water/Needle/Wall fights: "little to act on" | n/a | README:85; site/lab_notebook.html `#round24-clear-the-target` (entry 63) |
| 19 Nov | shop25, RR (R + rerolls), Stage A | fresh 963100-963249, AO player | RRAO 15.65 / 15.55 / 15.49 vs RAO 15.21 / 14.83 / 14.88; +0.591 +/- 0.252 descriptive | 11 vs 8 of 450 | WT readoutA.txt (not on main) |
| now | shop25 Stage B | fresh 964000-965249 | running, no verdict | - | WT handoff.md |

Training experiments on the shop13c line that did not move the number: shop12 teacher +0.097 +/- 0.310, shop13 late
starts +0.084 +/- 0.333, shop18 teacher v2 +0.064 +/- 0.135, shop19 fresh vs replayed training deals +0.039
(CI -0.109 to +0.187): all "no measured reading" (README:74, 75, 80, 81).

**Where this leaves the goal:** the bar for moving to Blue Deck is a 50% win rate on the 300-seed panel, twice in a
row (AGENTS.md). The current reference wins about 3% of games on fresh deals (44 of 1,350). The "about 1%" in
AGENTS.md is the older shop03 panel figure (8 of 900). `data/jackdaw_0.2.3/shop_baseline/` on main holds panel rows for shop13c + LH2AO (shop17) but none for LH2AOa4 or
LH2RAOa4, so the current reference has no 300-seed panel number.

## Things marked UNVERIFIED

- Full field-by-field layout of `global` (235).
- Lineage links before shop12c -> shop13c (taken from README rows, not manifests), and how the 6.0M step counter
  splits across the earlier stages.
- Number of shop25 Stage B chunks done right now (the handoff snapshot says B01-B07 + B26).
