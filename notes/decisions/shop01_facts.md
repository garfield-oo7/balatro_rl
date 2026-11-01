# shop01: facts gathered before the pre-registration (1 Nov 2026)

Gathered by the shop01 thread under the owner's global instruction: facts first, with evidence, then a fresh advisor
plans. The proposal being sized is `advisor/ft01_closeout.md` section 3: clone shop C's shop and pack decisions into
ft01_sK@1M, with C labelling the states the student reaches (DAgger), hand play held near its start. Simulator: jackdaw
42404f6 (`requirements.txt`, `.balatro`). Comparisons only with rows in `data/jackdaw_42404f6/`. Rows of this work are
in `notes/decisions/shop01_campaign.tsv`.

## 1. Box state
Idle at pick-up (1 Nov 11:11 SGT): only `balatro-site` running, no trainer or panel, last boot 27 Oct 09:41, HEAD
4da8ca9, tree clean. `machine.py`: 8 cores, 14.5 GB, 10.3 GB available, 8 workers. The handoff keeps total workers at 6.
Test suite at pick-up: see the log row (run as unit `shop01-tests`, output `logs/shop01_tests_baseline.log`).

## 2. Reference rows on 42404f6 (`data/jackdaw_42404f6/eval_summary.csv`, greedy, 300 panel seeds)

| Agent | own shop | + shop C | wins + C (of 300) |
|---|---|---|---|
| ft01_s1@1M / s2 / s3 (the starting weights) | 3.24 / 3.23 / 3.12 | 11.06 / 11.24 / 11.29 (CI half-width 0.54-0.57) | 4 / 2 / 4 |
| gapw01_s1-s3 (clone ft01 started from) | 2.90 / 2.86 / 2.77 | 10.97 / 10.75 / 10.49 | 2 / 3 / 3 |
| run07_s1-s3 (PPO from scratch, learned own shop) | 7.87 / 7.63 / 7.77 | 11.21 / 11.74 / 11.38 | 3 / 2 / 2 |
| run10_s1, s3-s6 (PPO from scratch, run10 env) | 7.59-7.76 | not replayed on 42404f6 (ca0c061: 11.14-11.76) | - |
| run08_s1-s3 (trained with C in the loop) | 2.99 / 2.79 / 2.95 | 11.54 / 11.28 / 11.35 | 3 / 3 / 4 |

No agent has won a game with its own shop (win_rate 0.0 in every own-shop row). The lookahead + C and greedy + C rows
exist only on ca0c061 (13.09 and 5.41).

## 3. What ft01's own shop does: it never buys anything
Tallied from the recorded panel events (`runs/*_shopC_panel/ckpt/*.jsonl`, `events` field, 300 games each):

| Agent, arm | shop decisions / game | per game |
|---|---|---|
| ft01_s1@1M, own shop (A) | 6.8 | Reroll 3.58, NextRound 3.24; **no BuyCard, no OpenBooster, no sell** |
| gapw01_s1, own shop (A) | 6.2 | Reroll 3.28, NextRound 2.90; nothing else |
| run10_s1, own shop (A) | 21.6 | NextRound 7.7, BuyCard 6.36 (jokers 4.70, tarots 0.83, planets 0.83), Reroll 1.71, OpenBooster 1.48, PickPackCard 1.51, UseConsumable 0.96, SellConsumable 0.78, SellJoker 0.56, RedeemVoucher 0.33 |
| ft01_s1@1M + C | 27.2 | NextRound 11.05, Reroll 8.10, BuyCard 4.73 (jokers 4.44, planets 0.30), OpenBooster 1.12, PickPackCard 0.99, SellJoker 0.74, UseConsumable 0.30, SkipPack 0.16 |
| run10_s1 + C | 28.2 | almost the same mix as ft01 + C |

So ft01's shop logits were never trained: gapw01 cloned teacher data recorded with C in the shop (no shop labels), and
ft01's PPO ran with C in the loop. Its own-shop 3.2 blinds is what "never buy" gives. The C games reach Ante 8 (ft01 + C
shop decisions by ante 1-8: 1723 / 2081 / 1817 / 1311 / 742 / 324 / 114 / 46); the own-shop games end in Ante 1-2.

## 4. Label-collection smoke (measured here)
`logs/shop01_label_smoke.py`, output `logs/shop01_label_smoke.{log,json}`. ft01_s1@1M on 6 non-panel deals
(prefix SHOPSMOKE, seeds 900000-900005), 6 workers, no hand pool, unit `shop01-label-smoke`. At every shop-phase decision
C's choice is computed and compared with the student's greedy choice under the same mask; C shadows the actions
actually taken through `record_action`.

| Mode | blinds / game | s / game (one worker) | of which C labelling | shop decisions / game | student = C |
|---|---|---|---|---|---|
| beta = 1 (C acts in the shop, student elsewhere: the + C panel's play) | 9.83 | 6.5 | 3.8 (0.16 s / decision) | 23.3 | 0.643 |
| beta = 0 (student acts everywhere, C only labels) | 3.67 | 2.1 | 0.6 (0.07 s / decision) | 8.0 | 0.417 |

Whole smoke: 12 games in 13 s wall on 6 workers. The student's greedy choices were only Reroll, NextRound and SkipPack;
C's labels at beta = 1: NextRound 59, Reroll 43, BuyCard 23, OpenBooster 7, PickPackCard 7, SellJoker 1. The 0.64
agreement is coincidence on NextRound and Reroll, not shop skill.

Recorded + C panels agree on the cost: ft01@1M + C 10.1-10.4 s per game per worker, gapw01 + C 5.1-5.3, run10 + C
6.4-10.5 (jsonl `seconds`). At 6 workers, 3,000 games at beta = 1 take about 3,000 x 8 s / 6 = 67 min and give about
80k labelled shop decisions (27 per game). **The advisor's 5 h estimate is about 4x too high**; a + C or own-shop
panel of 300 games is 3 to 9 minutes at 6 workers, not 30.

## 5. The shop phases and the action table
- C acts in `scripted_shop.SHOP_PHASES = ("shop", "pack_opening")` only. Everything else (blind select and SkipBlind,
  hand play, cash-out, and any SellJoker / UseConsumable the student takes during hand play) stays the student's, in
  training (`shop_in_loop.ScriptedShopWrapper`) and at evaluation (`scripted_shop.play_seed`).
- Action types C uses (`scripted_shop.py:85`): Reroll 5, NextRound 6, SkipPack 7, BuyCard 8, SellJoker 9,
  UseConsumable 11 (only to use a Planet just bought), OpenBooster 13 (Buffoon packs only), PickPackCard 14. It never
  redeems a voucher, never sells a consumable, never buys a Tarot, skips every non-Buffoon pack. Types legal in the
  shop phases that C never takes: RedeemVoucher 12, SellConsumable 10, SwapJokersLeft/Right 15/16 (masked as idle).
- **In the shop phases the action index is not a fixed meaning.** jackdaw's table lists legal actions by type id,
  then entity, so index 0 is Reroll when a reroll is affordable and NextRound when it is not; BuyCard slot 0 moves
  between index 1 and 2 (printed tables, ante 1 seed 900001: `[Reroll, NextRound, Buy 0, Buy 1, Open 0, Open 1]`, then
  after a buy `[NextRound, Buy 0, Sell 0, Open 0, Open 1]`). The network has to infer index meaning from the mask and
  the observation. Hand play does not have this problem (fixed combo order; `slot_head.py`).
- The same 640 logits serve every phase: `action_net` is one `Linear(64, 640)`; shop indices 0-15 are the same outputs
  as PlayHand combos 0-15 in hand play. Only the phase one-hot in `obs["global"][0:6]` tells them apart.

## 6. What the network sees of the shop (jackdaw 42404f6 `env/observation.py`)
- Policy (`ft01_s1` checkpoint, printed): `SlotHeadPolicy`; CombinedExtractor flattens 13 observation keys (3,875
  inputs) into `policy_net` 3875 -> 64 -> 64 (Tanh) shared by every phase, `action_net` 64 -> 640, the slot head
  (hand play only), separate 64 x 64 critic; 554,951 parameters.
- `shop_item` (10 x 9): center-key id as one scalar (key index / 299), card set, log cost, affordable, has_slot,
  edition, eternal, perishable, rental. `joker` (5 x 15): the same scalar id, a cost-based rarity proxy, sell value,
  mult / x_mult / chips / extra (log), position. Joker identity reaches the MLP as **one float in [0, 1] per slot**.
- **Jokers inside a Buffoon pack are invisible.** `pack_card` uses `encode_playing_card`; a joker has no `base`, so it
  is encoded as a face-down card: only feature 7 (face_down = 1) and its position. Checked on three Buffoon packs
  (seeds 900000-900001: j_8_ball, j_mail, j_greedy_joker, j_wily; j_todo_list, j_duo; j_banner, j_trousers): every row
  is `[0,0,0,0,0,0,0,1,0,0,0,0,pos,0,0]`. C's pack choice ("pick the highest-valued joker", 0.99 picks per game, about
  one in five jokers C acquires) cannot be cloned from this observation. A local observation fix (our wrapper, as
  `honest_view.py` does for face-down cards) or an upstream report is needed; upstream filing is not authorised in this
  campaign without the owner.
- No shop valuation is in the observation. C decides from 32 sampled hands per board (with minus without). Entry 26
  proposed giving the agent that value as a feature (the shop's version of the scored menu); it was never built.

## 7. Shop C is stateful, and how a label is taken
`ShopController` (`scripted_shop.py:382-660`) keeps per-run state: `visits` (one per shop entry; `rerolled()` allows one
reroll per visit), `_seen` (jokers offered this run, for the Buffoon pack estimate, `MIN_SEEN` 4, `SEEN_CAP` 12),
`_pending` (a two-step plan: swap = SellJoker then BuyCard; Planet = BuyCard then UseConsumable), the valuation cache
keyed by visit and deck size, and `episode_seed` (the sampling seed: valuation rng `episode_seed * 100 + visit`).
- To label a student-driven game, C must `observe` every state and `record_action` every action actually taken; the
  smoke did this. C's valuation never writes to the live game (`pure_score.score_guard` checks it; run08 verified).
- When the student does not follow a two-step plan, `_pending` is cleared at C's next call and the pending item is
  looked up by identity; if the student's own action happened to make it legal (e.g. the student sold a joker), C's
  next label is the pending buy. A small label-semantics edge case, not a crash.
- C's sampling seed in training is `index * 10_000_000 + episode` (`shop_in_loop.py`), at evaluation the panel seed.

## 8. Tooling that exists and what is missing
- `scripts/record_teacher.py`: records the student's observation, mask, teacher label, reward and return per decision,
  one npz per game, with DAgger (`--student`, `--beta`), refuses nothing itself; prefix TEACH. Its labels are hand-play
  labels (the teacher plays everything except the shop, where C acts). **A shop-label mode is missing**: C as labeller
  in the shop phases, the student acting elsewhere, beta for who acts in the shop.
- `scripts/train_bc.py`: cross-entropy on all recorded decisions plus critic MSE on returns; games split by seed into
  train and held-out; refuses prefix-EVAL folders. **Missing**: starting from existing weights (it always builds a fresh
  model, `build_model`), restricting the loss to shop phases, any anchor for hand play (freeze, KL or L2 to the start,
  or self-distillation on hand-play states), and a separate shop head.
- Registration: `scripted_shop.RECIPE_FLAGS` / `reevaluate.py` rows know ft01 but not shop01.
- Seeds: `train_ppo_baseline.py --seed-in-prefix` deals `TRAIN<K>x<worker>_<episode>`; panel prefix EVAL, offset
  100000; label collection can take its own prefix (e.g. `SHOP<K>`) so it never touches panel deals.

## 9. Cost of the parts (measured or derived above)
| Part | Cost on this box |
|---|---|
| 3,000 label games at beta = 1, 6 workers | about 1.1 h, about 80k shop decisions |
| one 300-game panel, own shop or + C, 6 workers | 3-9 min |
| BC (train_bc, 29k decisions in teacher01/slot01) | 40-55 min per seed; 80k decisions about 2-2.5 h if all decisions; less if only shop rows train |
| PPO with C in the loop (if a later step needs it) | 32 steps/s one run (entry 37) |

## 10. Things that bear on the design (no recommendation here; for the advisor)
1. The shop head is untrained in ft01; the starting own-shop row (3.2) is a "never buy" agent.
2. Pure DAgger at beta = 0 sees only Ante 1-2 shops with no jokers (the student dies there); C's own distribution
   (beta = 1) covers Ante 1-8. The beta schedule decides which boards the clone learns.
3. Index meaning shifts with legality in the shop; the shared 640 logits overlap hand-play combo indices.
4. Pack jokers are invisible; joker identity is one scalar; C's valuation is not observable. The advisor's
   "what would make me wrong" already names the third ("the fix is features"); the first is a hard block on pack picks.
5. Training only shop rows moves the shared trunk, which hand play also uses; train_bc has no anchor today.
6. Win-rate check: C's own pooled win rate with ft01's hand play is 10 of 900 (1.1%); a perfect clone of C reaches
   about that, not more (advisor section 3).

## 11. Shop C's blind spots: shop01 inherits them (added 1 Nov after the owner discussion, design_ideas.md e96b5c5)
`notes/design_ideas.md` section "Shop C's horizon: one hand now". Recounted here from
`data/jackdaw_{42404f6,ca0c061}/shop_baseline/*+shopC/events.csv` (19,843 games with at least one shop event; the note's
20,100 counts every game): most-bought jokers Popcorn 791 + 2,770 = 3,561 and Ice Cream 757 + 2,675 = 3,432 (both fade
every round or hand), then Banner and Blue Joker; growing jokers Spare Trousers 235, Square Joker 337, Hologram 0,
Flash Card 1; deck-gated Lucky Cat, Glass Joker, Steel Joker, Stone Joker 0 each; C's buys are Jokers (90,337) and
Planets (5,979) only, never a Tarot, Spectral or Standard pack. All of the note's figures match.

What it means for shop01: a clone of C copies these choices, so a perfect shop01 reaches C's level (about 11.1-11.3
blinds and about 1% wins with ft01's hand play) and no further. The blind spots are a ceiling on C, not a reason the
clone would fall short of C. Fixing them (a valuation over the rest of the run, Tarot and Standard-pack valuation,
deck-building towards Steel or Glass with the X-mult jokers it unlocks, selling bridge jokers) changes the teacher or
the observation, which is a different experiment. The owner's deck-building idea enters only as a feature, teacher or
baseline, never as a reward term. Proposed scope (for the advisor to confirm or change): out of scope for shop01,
named in the pre-registration as the reason shop01's win rate cannot pass about 1%, and listed as the candidate next
step once the shop is in the network (a better teacher such as a C variant with a longer horizon, or PPO on the learned
shop). One readout inside scope: whether the clone copies C's fading-joker buys (Popcorn and Ice Cream shares of joker
buys, clone against C).

## 12. Deck modification, the economy, growing vs fading jokers (owner, 1 Nov, design_ideas.md e6024e1)
The owner wants the agent eventually taught to modify the deck (Lucky, Steel, Stone cards have value on their own;
The Hanged Man trims the deck so a card such as a Blue Seal shows up more), worries that C leaves too little money for
jokers plus Tarots, and wants growing jokers valued over the run and Popcorn / Ice Cream discounted past Ante 2-3. Strategy
ideas enter as features, teachers or baselines, never reward terms. What the code and data say:

- **C never modifies the deck.** It buys only Jokers and Planets, skips every non-Buffoon pack, never uses a Tarot or
  Spectral (section 11; `scripted_shop._decide`, `_decide_pack`). The deck stays Red Deck's 52 plain cards for the whole
  run unless a joker or boss changes it. A clone of C (shop01) does the same.
- **C's scorer could value a deck change; C just never asks.** `Valuation` deals its 32 hands from the whole card pool
  (deck + hand + discard, `scripted_shop.py:162`), scores each hand's best structural combo with the rest of the hand
  held (`pure_score.Scorer`; jackdaw `scoring.py` Phase 8 scores held cards, `get_chip_h_x_mult`), with Lucky rolls in
  "independent" rng mode. So a before/after test on the pool would count Steel (held X1.5), Stone (+50 chips, always
  scores), Lucky (+20 mult at 1 in 5), Glass, and a thinner pool after The Hanged Man. It would not count end-of-round
  effects (Blue Seal's Planet, Gold card dollars), Lucky's $20, or anything paid in money: stage 1 values score only, and
  `pure_score` runs jokers' round-end step only on request (`pure_score.py:276-348`). Not tested here.
- **What the network sees of the deck.** Hand cards carry enhancement and seal (`encode_playing_card` features 3 and 5).
  The rest of the deck does not: `global` has deck size, discard size and a 52-slot rank/suit histogram of the discard
  pile, and no count of enhanced or sealed cards in the deck **(from the encoder's feature list; not checked
  feature by feature)**. Shop and consumable rows show a Tarot's id as one scalar (section 6).
- **Money with C** (`data/jackdaw_42404f6/shop_baseline/ft01_s*@1M+shopC/visits.csv`, dollars entering each shop, mean /
  median): Ante 1 $8.3 / 9, Ante 2 $8.8 / 9, Ante 3 $10.0 / 9, Ante 4 $13.4 / 12, Ante 5 $18.8 / 16, Ante 6 $26.8 / 23.5,
  Ante 7 $44.6 / 40, Ante 8 $65.3 / 53. Early on C enters each shop with about $9 and spends it on jokers (arm C keeps no
  reserve); from Ante 6 money piles up unspent (entry 27: $20-34 left at death). So the owner's worry holds for Antes
  1-4, where a $3 Tarot or a $4 Arcana pack competes directly with a $4-6 joker; late money is not the constraint.
  Past measurements (a reserve cost about 1 blind, entry 24; stage 2's economy term cost more, entry 25) were taken when
  jokers were the only thing worth buying.
- **Fading and growing jokers**: section 11 (Popcorn and Ice Cream are C's top buys; growing jokers credited one step).

How shop01 relates: shop01 copies C, so it inherits all of this; its ceiling is C's (about 11.1-11.3 blinds, about 1%
wins). What shop01 builds is reusable for a better teacher: the shop head, the `shop_actions` observation (with pack
contents visible) and the label recorder take any teacher, so a teacher that values deck changes, run-long joker value
and fading jokers becomes a new data set, not new code (advisor plan section G). What shop01 does not build: Tarot use
needs card targets chosen in the hand (`UseConsumable` with card combos), which the shop-only head does not cover, and
deck-wide enhancement counts are not in the observation.

## 13. Wins are a property of the seed; deck Tarots are usable inside packs (1 Nov, after advisor/shop_direction_after_c_horizon.md)
- **Every win with shop C falls on 5 panel seeds.** `data/jackdaw_42404f6/shop_baseline/*+shopC/runs.csv`, 15 agents x 300
  games = 4,500 games, 43 wins: seed 100079 15 of 15, 100279 15 of 15, 100230 8, 100276 4, 100093 1 (recounted here).
  Stuntman is in `jokers_at_end` on 42 of the 43 winning boards and on 46 of the 181 boards that died in Ante 7 or later
  (recounted here). So "about 1% of games" means the shop converts the same 4-5 seeds whatever the hand play, and the
  three copies of a recipe re-win the same seeds: pooled per-game intervals over 900 games (Wilson on "10 of 900")
  treat dependent trials as independent. The win readout has to be panel seeds won, paired by seed, with the seed
  list. This also bears on the Blue Deck bar (50% of the panel, two evaluations in a row): it is a count of seeds.
- **Arcana packs deal a hand and carry card targets; Standard packs do not need one.** Checked by forcing
  OpenBooster on SHOPSMOKE seed 900000 with ft01_s1@1M hand play: in a jumbo Arcana pack (Hierophant, Hanged Man,
  Judgement, Death, Star) `raw["hand"]` holds 8 cards, `hand_card` shows 8 rows, and the table has 198 legal actions
  (SkipPack 1, SellJoker 5, PickPackCard 192, each with `card_target` such as `(0,)`, `(1,)`); five Standard packs had
  `raw["hand"]` empty and 3 PickPackCard actions with no target (adding a card). Standard-pack cards are encoded by
  `encode_playing_card` with their enhancement (m_wild, m_bonus, m_stone seen), so they are visible, unlike pack jokers.
  Consequences: a deck-building teacher can stay inside C's phases (shop, pack_opening) for Arcana and Standard packs;
  targeting Tarots bought in the shop stay out (no hand there, masked). The `shop_actions` cap of 32 rows is far too
  small for Arcana packs (198), and a clone of such a teacher needs card-target scoring in `pack_opening`
  (slot-head style) plus a deck-wide enhancement and seal tally in the observation.
