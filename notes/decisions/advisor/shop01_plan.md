# shop01 plan (fresh advisor, 1 Nov 2026)

Written by a Claude Fable sub-agent that did not propose shop01 and had not seen the work. Inputs: `AGENTS.md`,
`notes/decisions/shop01_facts.md`, `notes/decisions/advisor/ft01_closeout.md` section 3, `notes/campaign_protocol.md`,
`notes/decisions/handoff.md`, `notes/decisions/ft01_preregistration.md` (as the format), the scripts named below, jackdaw
42404f6's `env/observation.py` and `env/gymnasium_wrapper.py`, `data/jackdaw_42404f6/eval_summary.csv`, notebook entries
26, 27, 33, 36. One diagnostic of my own (section E, 21 s of one core). Owner constraints honoured: Python jackdaw
42404f6, no Rust, no upstream filing, comparisons only with `data/jackdaw_42404f6/` rows, 6 workers, nothing built
before the owner sees this. Items I did not verify are marked **(unverified)**.

## Short answer

Keep shop01's question (can the network make shop C's decisions itself, so an agent plays whole runs with no script)
and its baseline (ft01_sK@1M, K = 1, 2, 3), but do not run it as "behaviour cloning into the shared 640 logits with a KL
anchor". Three verified facts of the interface make that recipe likely to fail for reasons that have nothing to do with
the hypothesis:

1. In the shop phases an action index has no fixed meaning (facts section 5; my diagnostic: index 0 is Reroll in 111
   of 178 shop tables and NextRound in the rest). The network never sees the mask, only the result of masking.
2. Jokers inside a Buffoon pack are encoded as face-down playing cards (facts section 6; re-checked on five packs,
   every row has `face_down = 1` and nothing else). One in five of C's jokers comes from a pack; that choice cannot be
   learned from this observation at all.
3. Joker identity is one float (`center_key_id / 299`) per slot and the trunk is a 3875 -> 64 -> 64 MLP shared with
   hand play (facts sections 5-6). Training it on shop rows moves hand play, and `train_bc.py` has no anchor.

The fix that addresses all three is the pattern the project already proved on hand play: a **per-action scoring head**
for the shop phases (`slot_head.py` is the model), fed from per-action features the wrapper computes from the action
table (`hand_features.py`'s menus are the model), with ft01's trunk, hand-play head and critic **frozen**. Hand play is
then unchanged bit for bit, which turns the "hand play must stay within 0.5" check into a free identity check, and the
shop head sees what it needs: which type and which item each index points at, including the jokers in a pack.

This is more than one change in code, but it is one change in the experiment: "the network makes the shop decisions,
cloned from C". Each added piece repairs a verified defect of the observation or action interface, not a strategy idea,
and each has its own test before any label is collected (section B, "Prerequisites"). The alternative, running the plain
recipe first, would most likely give a weak clone and a FAILS reading that the facts already predict, and the project
would build these pieces anyway a week later.

Shop C's own blind spots (fading jokers over-bought, growing jokers under-valued, deck-gated jokers never seen, no
Tarots or Standard packs; facts section 11) are **out of scope** for shop01 and are named in the pre-registration as the
reason its win rate cannot pass about 1%; one readout tracks whether the clone copies them. Section G gives the reasons.

## A. Is shop01 still the right experiment, and what changes

**Still right.** The aim is the win rate; every hand-play route lands at 1% wins with shop C and 0 wins without it
(`eval_summary.csv`: every own-shop row has `win_rate 0.0`). No agent has ever won a game on its own. The gap between an
agent's own shop and shop C is 3.4 to 8 blinds (run07 7.63-7.87 vs 11.21-11.74; ft01 3.12-3.24 vs 11.06-11.29). Putting
the shop into the network is the step every later step (PPO on the shop, L3) depends on, and C labels for free.

**What changes from the ft01 close-out proposal:**

| Proposal (ft01_closeout section 3) | This plan | Why |
|---|---|---|
| BC into the shop indices of the shared 640-logit table | A per-action shop head (`ShopHeadPolicy`, subclass of `SlotHeadPolicy`) that *replaces* the base logits in the shop phases (`obs["global"][3]` or `[4]` set) and leaves every other phase untouched | Index meaning shifts with legality; the base shop logits were never trained, so nothing is lost by replacing them |
| Hand play "held near its start" by KL or L2 | Everything except the shop head is frozen; the +C panel of shop01_sK must reproduce ft01_sK@1M + C game for game | Exact protection, checked for free; no new loss to tune |
| jackdaw's observation as is | Prerequisite fix in our wrapper: a `shop_actions` observation key (per action slot: type, target item's features, with pack jokers encoded by `encode_joker`) | Pack jokers invisible; joker id a scalar; the head needs per-action features the way the slot head needs per-slot cards |
| Cost 5 h collection, 30 min panels | 1.1 h per 3,000 games, 3-9 min per panel (facts section 4) | Measured |
| DAgger beta decaying 1 -> 0 over the collection | Three fixed rounds: beta 1 (3,000 games), 0.5 (1,500), 0 (1,500), student = the seed-1 model so far | Beta = 0 from the start sees only Ante 1-2 shops (facts section 4) |
| Seed-1 gate at 7.0 own-shop blinds | 8.0 (above every from-scratch own-shop row, max 7.87) plus an earlier clone-quality gate on held-out agreement after round 0 | A clone that does not beat a from-scratch own shop is not worth two more seeds |

**Rejected alternatives, briefly.**
- *The plain recipe (shared logits + KL anchor), as the cheaper first try.* Rejected for the three facts above; the
  pack-joker fact alone caps it. Owner decision 1 keeps it on the table.
- *Start from run10_sK instead of ft01.* run10's own shop is trained and bad (7.59-7.76), so its shop logits would fight
  the clone, and with a frozen trunk the base does not matter for the shop; ft01's hand play with C (11.06-11.29) is
  inside run10 + C's range on ca0c061 (11.14-11.76) and is the project's documented line. Keep ft01_sK@1M.
- *Give the network C's with/without value as an observation feature (entry 26's proposal).* Not in the main recipe: it
  would make the clone a threshold fit on C's own number and tie the agent to the 32-hand valuation at every decision
  (0.16 s per decision, facts section 4). It is the pre-registered fallback (section B, "Fallback arm shop01v") and an
  offline readout: C's values are recorded with the labels at no cost, so "how much of C is explained by identity and
  board, how much only by its valuation" can be read from held-out agreement without any evaluation tooling.
- *A separate 64 -> 640 shop head from the frozen latent, no new features.* The latent was trained for hand play; a
  linear head on it cannot recover which shop item index 2 is. Not viable with a frozen trunk.

## B. The recipe

**Baseline, named.** ft01_sK@1M, K = 1, 2, 3: `runs/ft01_sK/ckpt/ppo_1000000_steps.zip`. Rows on 42404f6
(`data/jackdaw_42404f6/eval_summary.csv`): own shop 3.24 / 3.23 / 3.12; + C 11.06 / 11.24 / 11.29 (CI half-width 0.57 /
0.54 / 0.54); wins + C 4 / 2 / 4 of 300.

**Prerequisites, each with its own check, built and tested before any label is collected.**

P1. `ShopActionsWrapper` (in `scripts/hand_features.py` or a new `scripts/shop_view.py`, outside `HandSummaryWrapper`,
inside any scripted-shop wrapper): adds `obs["shop_actions"]`, shape (32, F), zero outside the shop phases. Row i
describes action index i of the current table: type one-hot over the ten shop types (Reroll, NextRound, SkipPack,
BuyCard, SellJoker, SellConsumable, UseConsumable, RedeemVoucher, OpenBooster, PickPackCard; the swap types get an
all-zero row and stay masked), log cost and affordable (BuyCard / RedeemVoucher / OpenBooster from the item; Reroll
from `current_round.reroll_cost` and `free_rerolls`), the target's row (shop_item 9 floats for Buy / Redeem / Open,
joker 15 for SellJoker, consumable 7 for Sell / UseConsumable, and for PickPackCard the card's `encode_joker` row when
the card is a Joker, else its `encode_playing_card` row), the target's `center_key_id` as an integer column (for the
embedding), and the entity index. F about 45. Cap 32: my diagnostic saw at most 20 entries in 183 shop tables (mean
13.5, p95 19) and no card-targeted consumable in the shop; the wrapper logs and counts any table longer than 32
(`shop/table_over_cap`), and the test asserts the cap holds over 50 recorded C games **(cap chosen from 6 games;
confirm on the round-0 data)**.
Check: `tests/test_shop_view.py`: on recorded states, row i's type and entity equal `env.action_table[i]`'s; a Buffoon
pack's rows carry the pack jokers' `center_key_id` and sell value (today every such row is `[0,...,0,1,0,...,pos,0,0]`);
every other observation key is bit-identical to the key without the wrapper (so ft01 loads unchanged).

P2. `ShopHeadPolicy(SlotHeadPolicy)` in `scripts/shop_head.py`: a features extractor that leaves `shop_actions` out of
the 3,875-input flatten (so every ft01 parameter copies 1:1), and a head
`shop_head(features_i, context) -> logit_i` for i < 32, shared across slots like `slot_head`: input = the row's F
features, a learned embedding of the target's center key (299 x 8, zero for no target), and a context vector (the 64
latent, `obs["global"][10:30]` scalars, the five held-joker rows (75), consumable rows (14), the pack rows' count) ->
64 -> 64 -> 1 (Tanh). In the shop phases `logits[:32] = shop_head(...)`, `logits[32:] = large negative` (masked anyway);
in every other phase the logits are `SlotHeadPolicy`'s exactly. ~25k new parameters **(unverified count)**.
Check: `tests/test_shop_head.py`: with ft01's weights loaded, the action distribution in `blind_select`,
`selecting_hand` and `round_eval` equals the loaded `SlotHeadPolicy`'s bit for bit on 200 recorded states; in the shop
phases the head's output changes with the row features; `MaskablePPO.load` round-trips the class through the env
factory with `shop_actions=True` (`check_for_correct_spaces` passes).

P3. `train_bc.py` extensions (flags default off so slot01 / gapw01 runs stay bit-identical, `tests/test_gap_weight.py`'s
pattern): `--init runs/ft01_sK/ckpt/ppo_1000000_steps.zip` (copy every parameter whose name and shape match, report the
rest), `--train-only shop_head` (every other parameter `requires_grad = False`, critic loss off), `--phases shop
pack_opening` (loss on those rows only), `--policy shop`. With the trunk frozen the latent of every row can be computed
once and cached, so an epoch is a pass over a 64-float latent plus the shop features, not the 3,875-input trunk.
Check: a 2-game smoke; a test that after training every non-head parameter equals the init bit for bit.

P4. `scripts/record_shop_labels.py` (a mode of `record_teacher.py` or its own file, reusing `play_and_record`'s shape):
the student acts everywhere; in the shop phases C's choice is computed first (the label) and taken with probability
beta per decision, else the student's greedy action; C shadows every action through `record_action` (the smoke's loop,
`logs/shop01_label_smoke.py`). Per shop decision: every observation key (with `shop_actions`), mask, label, acted,
phase, ante, C's rule string, and C's value for each legal joker Buy / Pick (`Valuation.add` on the cached board; NaN
elsewhere) as `c_value` (32,). One npz per game, resume by file, prefix `SHOP<round>`, `config.json` with the prefix
so `train_bc.load_games`' EVAL refusal stays meaningful.
Check: on 6 beta = 1 games the recorded labels reproduce `scripted_shop.play_seed`'s events for the same seeds
(blinds, steps, jokers at end identical); `illegal_labels == 0`.

P5. Registration: `scripted_shop.RECIPE_FLAGS["shop01"] = dict(discard_menu=True, actions=640, shop_actions=True)`,
`evaluate.make_env(shop_actions=...)`, `reevaluate.ROWS` `shop01_sK` (greedy; `runs/shop01_sK/final.zip`), `scripted_shop`
arms A and C for `--run shop01 --versus ft01@1M`. Test as `tests/test_ft01_tooling.py`.

P6. `scripts/shop01_lanes.sh`: the whole pipeline as one resumable systemd unit (skip a step whose output exists; `mkdir`
lock), gates computed by the script, not by an agent (trail review ft01, flag 5). Steps: round 0 -> BC r0 (seed 1) ->
clone-quality gate -> round 1 -> BC r1 (seed 1) -> round 2 -> final BC seed 1 -> own-shop panel seed 1 -> seed-1 gate
-> final BC seeds 2, 3 -> panels -> + C panels. A fired gate writes `runs/shop01_gate_<name>.fired` with the number and
exits; nothing later runs until an amendment row removes the file.

**Training data (the labels).**
- Round 0: 3,000 games, prefix `SHOP0`, seeds 0-2999, beta = 1 (C acts in the shop; the student's hand play is ft01_s1's
  for the collection; the data is shared by the three seeds, as teacher01 / slot01 / gapw01 shared theirs). About 80k
  shop decisions (27 per game, facts section 4), about 14k BuyCard labels, about 3k pack decisions.
  Why the seed-1 hand player: hand play is frozen, so the only seed-specific part of the data would be ft01_sK's hand
  play; the three ft01 copies play alike (11.06-11.29 + C). Seeds then differ by head initialisation and batch order
  only, which is what "copies of a recipe" has meant for the clone experiments.
- Round 1: 1,500 games, prefix `SHOP1`, student = `runs/shop01_r0_s1/final.zip`, beta = 0.5 per decision.
- Round 2: 1,500 games, prefix `SHOP2`, student = `runs/shop01_r1_s1/final.zip`, beta = 0.
- Final BC for each seed K on rounds 0 + 1 + 2 (about 160k decisions **(estimate)**): `--init ft01_sK@1M --seed K`.
- Held-out: 10% of games by seed in every round (`train_bc`'s split), so held-out agreement is on unseen games and
  includes student-driven states. Agreement is reported **per label type** and on the **hard set** (label is BuyCard,
  SellJoker, OpenBooster, PickPackCard or UseConsumable), because NextRound and Reroll are 70% of C's labels (facts
  section 3: 11.05 + 8.10 of 27.2) and would mask everything else.
- Epochs / lr: fixed before the freeze from the round-0 smoke on a 300-game subset; the thread states them in the
  pre-registration with `--keep-best` off (teacher01 learned that keep-best inflates the held-out number).

**Why three fixed rounds, not a decaying schedule.** Round 0 covers C's state distribution to Ante 8 (facts section 3:
decisions by ante 1723 / 2081 / 1817 / 1311 / 742 / 324 / 114 / 46). Rounds 1 and 2 add the states the student's own shop
reaches, which is what cloning alone misses (entry 36's lesson). Fixed rounds keep the data set describable and the
student that generated each round named.

**Label semantics the pre-registration must state.** C is stateful (facts section 7). "One reroll per visit" is
observable: `obs["global"][21]` is `reroll_cost / 10`, which reads 5 before and 6 after the visit's reroll (my diagnostic,
178 shop decisions, no exception). The jokers-seen list for the pack estimate is not observable; the clone learns the
average. Labels given while C had a two-step plan pending were 7 of 183 in my diagnostic (3.8%) **(6 games)**; the
recorder stores the rule string so this share is reported.

**Fallback arm shop01v (pre-registered, built only if the clone-quality gate or the seed-1 gate fires).** Same recipe
with `c_value` appended to each action row, both in training and at evaluation (the wrapper then runs C's `Valuation`
per board; adds about 0.16 s per shop decision). Own registration `shop01v_sK`. It is the test of the ft01 close-out's
"the fix is features". Owner decision 3.

## C. Verdict rule, headline, readouts, gates

**Primary (paired per panel seed, 300 seeds, offset 100000, greedy, 42404f6).** `shop01_sK` own shop minus
`ft01_sK@1M + C`, K = 1, 2, 3; per-seed 95% CI 1.96 sd / sqrt(300); copies-mean over K with its CI from the per-panel-seed
mean of the three differences (ft01's form). Non-inferiority at -1.0, kept:
- **REACHES C:** every seed's mean above -1.0 and the copies-mean CI entirely above -1.0.
- **FAILS:** the copies-mean CI entirely below -1.0.
- Otherwise **NO MEASURED READING**.
Why keep -1.0: the per-seed half-width will be about 0.55 (the + C rows' own), so -1.0 is about two half-widths; and a
clone within 1.0 of C still sits 2.3 or more blinds above every own-shop row ever recorded (run07_s1 7.87). A tighter bar
(-0.5) would need more panel seeds than the panel has. A stopped seed counts as not above -1.0.

**Prediction, stated now (low confidence; no shop clone exists in the project).** Per seed -1.5 to -0.3 against ft01 + C,
copies-mean about -0.8: own-shop rows 9.5 to 11.0. Reasoning: Reroll / NextRound (70% of decisions) follow an observable
rule; buys depend on a valuation the head must approximate from identity, cost, ante and the held board; pack picks
become learnable with P1; the seen-list and the 32-hand noise are not learnable.

**Headline beside it: own-shop win rate.** Wins (blinds >= 24) per seed with Wilson 95% CIs, pooled over 900, against
C's pooled 10 of 900 with ft01 hand play (4 + 2 + 4). Prediction: 3 to 9 of 900 (0.3% to 1%). The write-up must say
that shop01 cannot lift the win rate above C's level; its result is the first agent that wins any run without a
script, and the starting point for PPO on the shop (shop02), which is the first experiment that could.

**Secondary readouts, each with a prediction.**
1. Held-out agreement with C, final model, per label type: NextRound >= 0.85, Reroll >= 0.80, BuyCard (exact target)
   >= 0.55, OpenBooster >= 0.6, PickPackCard >= 0.6 (0 is the ceiling without P1), SellJoker >= 0.4; hard set >= 0.5.
2. Round-0 vs final held-out agreement on round-2 (student-state) games: the final model higher by >= 0.05 (DAgger did
   its job); if lower, reported, not acted on.
3. Own-shop decision mix per game from the panel events (`scripted_shop --record` jsonl, as facts section 3):
   BuyCard 3.5-5.5 (C 4.73), OpenBooster 0.7-1.5 (C 1.12), SellJoker 0.3-1.2 (C 0.74), Reroll <= 1.2 per visit;
   jokers held at death 3-5; mean xMult at death 0.1-0.3 (ft01 + C 0.18, closeout claims).
4. Deaths by ante, own shop vs ft01_sK@1M + C (closeout: 18 / 34 / 44 / 69 / 73 / 41 / 13 / 4 for seed 1 + C): the
   own-shop histogram within 15 games per ante of the + C one for Antes 1-4.
5. **Hand-play check:** `shop01_sK + C` reproduces `ft01_sK@1M + C` on 300 of 300 games (blinds, steps, jokers at end).
   Prediction: identical. Any difference is a bug in P2 and stops the experiment.
6. Dead ends, truncations and `shop/table_over_cap` in the own-shop panel: 0.
7. Offline: held-out agreement of a round-0 BC with `c_value` as an extra feature (no evaluation tooling needed): hard set
   >= 0.75. The gap to readout 1 is the share of C that only its valuation explains.
8. Panel speed: own-shop games about 2-3 s per game per worker (the smoke's beta = 0: 2.1 s).
9. Fading-joker share of joker buys (Popcorn + Ice Cream), own shop vs ft01_sK@1M + C, paired on the panel: within 3
   points of C's (section G).

**Gates, enforced by `shop01_lanes.sh` (protocol step 4; trail review ft01 flag 5).**
- G0, clone-quality, after BC r0 (seed 1): held-out hard-set agreement below 0.40 -> stop, write the file, advisor round
  (the likely reading: the features do not carry C's valuation; next is shop01v).
- G1, seed 1, after its own-shop panel: mean blinds below 8.0 -> stop before seeds 2 and 3, advisor round. (From-scratch
  own-shop rows: run07 7.63-7.87, run10 7.59-7.76.)
- G2, hand-play identity (readout 5) on seed 1, checked by the script against `runs/ft01_1M_shopC_panel`'s jsonl before
  seeds 2 and 3: any differing game -> stop.
- Collection monitoring (logged, not stop rules): illegal labels > 0; dead ends > 0; wall time above 2x the estimate.

## D. Cost and schedule (8 cores, total workers 6)

| Step | Size | Time | Source |
|---|---|---|---|
| Tooling P1-P6, test-first | 6 pieces | 2-3 agent days | estimate; slot01's head + wrapper took about that |
| Round 0 collection | 3,000 games, 6 workers | about 70 min | 8 s/game/worker (facts section 4) |
| BC r0, seed 1 | 80k rows, head only, cached latents | 15-40 min **(unverified)** | train_bc took 40-55 min for 29k rows through the whole net |
| Round 1 | 1,500 games | about 35 min | C labels every decision (3.8 s/game) plus play |
| BC r1 | 120k rows | 20-50 min **(unverified)** | |
| Round 2 | 1,500 games | about 35 min | |
| Final BC x 3 seeds | 160k rows each | 1-2.5 h total **(unverified)** | sequential, 2 torch threads |
| Panels: own shop x 3, + C x 3 | 300 games each | 10-30 min + 20-30 min | 3-9 min each (facts section 4) |
| Readouts 1-4, 7 | | about 1 h | |
| **Box total** | | **about 6-8 h**, one unit, sequential | |

Memory: no trainer with 8 envs; the collection is 6 processes each holding one model (about 0.5 GB) **(unverified)**;
no hand pool. Nothing else runs on the box. Heartbeat armed before the unit starts (protocol step 3).

Build order: P1 (wrapper + test) -> P2 (policy + identity test) -> P4 (recorder; its 6-game check needs P1) -> P3
(train_bc; 2-game smoke) -> P5 (registration) -> P6 (lane script, dry-run test on a temp folder) -> 300-game round-0
smoke to fix epochs / lr -> pre-registration frozen by a fresh advisor -> launch.

## E. What would make this plan wrong, and the cheapest early check

1. **The head cannot learn C's buys from identity + board (agreement on BuyCard stuck under 0.4).** Cheapest check: the
   300-game round-0 smoke before the freeze (6 min of collection, a few minutes of BC); if BuyCard agreement is under 0.3
   there, the pre-registration makes shop01v the main arm instead of the fallback.
2. **The frozen latent plus raw context is not enough and the trunk needs to move.** Shows in the same smoke as a
   train / held-out gap that does not close with epochs. Unfreezing is a pre-registered amendment, not a quiet change;
   if taken, the hand-play identity check becomes the +/- 0.5 band check and costs a + C panel per seed.
3. **Student-driven states break C's labels** (pending plans, `_seen`): the recorded rule strings show the share; 3.8%
   in 6 games. If above 10% in round 1, report it; the label is still C's best action from that state.
4. **The 32-row cap is too small** (a shop with many legal actions): `shop/table_over_cap` > 0 in round 0. Fix: raise
   the cap before the freeze (max seen 20).
5. **The wrapper changes an existing observation key** (P1 test fails): then ft01 would not load unchanged; fix before
   anything else.
6. **Own-shop games hit dead ends** the student causes (e.g. opening a pack it then cannot act in): readout 6; the
   RunWrapper records them; if > 0 in the seed-1 panel, diagnose before seeds 2-3.
7. **Panel pairing is weak** (own-shop and + C games diverge after the first shop, so the paired CI is near the
   unpaired one): expected; the CI stated above already assumes it.

Diagnostic run for this note (`/tmp/shop01_adv/diag.py`, 6 games, seeds 900010-900015, ft01_s1@1M hand play, C in the
shop, 21 s on one core): blinds 17 / 11 / 9 / 14 / 14 / 11; 183 shop decisions; shop-phase table length max 20, mean 13.5,
p95 19; action types in those tables: SellJoker 682 entries, SwapJokersLeft/Right 506 each (masked idle), OpenBooster
245, NextRound 178, BuyCard 159, Reroll 111, RedeemVoucher 52, PickPackCard 10, SkipPack 5, SellConsumable 4,
UseConsumable 4; card-targeted consumables in the shop 0; `reroll_cost` 5 on 110 not-yet-rerolled decisions and 6 on all
68 rerolled ones; five Buffoon packs, every pack row `face_down = 1`, rank 0; C's rules: leave 76, reroll 56, buy 27,
pack 5, pick 5, planet 4 + planet_use 4, swap_sell 3 + swap_buy 3; labels under a pending plan 7.

## G. Shop C's blind spots: out of scope for shop01, named as its ceiling

Facts section 11 and `notes/design_ideas.md` "Shop C's horizon: one hand now" (e96b5c5). I re-counted them from
`data/jackdaw_{42404f6,ca0c061}/shop_baseline/*+shopC/events.csv`: BuyCard by key Popcorn 3,561, Ice Cream 3,432, Banner
3,380, Blue Joker 2,900, Abstract 2,871, Gros Michel 2,823; BuyCard by set Joker 90,337 and Planet 5,979, nothing else;
Lucky Cat, Glass Joker, Steel Joker, Stone Joker: 0 rows of any kind. The thread's figures hold.

**Confirmed: out of scope for shop01.** Reasons:
1. shop01's question is whether the network can make C's decisions itself. Its primary rule measures distance from C
   (non-inferiority at -1.0), so a clone that copied C's fading-joker habit exactly would be a success under this
   experiment and a failure under none. Changing what the teacher buys changes the teacher; that is a different
   experiment with its own baseline (C) and its own panel rows.
2. The blind spots are a ceiling on C, not a reason the clone falls short of C. They explain why the win rate cannot pass
   about 1% with ft01's hand play (C's own pooled 10 of 900), and the pre-registration must say so in the hypothesis:
   "a perfect clone reaches C's level, about 11.1-11.3 blinds and about 1% wins, and no further, because C values one hand
   on today's board and never changes the deck".
3. Mixing a horizon fix into shop01 would break the identity between label and teacher that makes the clone-quality
   gate (G0) and readout 1 readable: with a changed teacher there is no recorded + C row to pair against.
4. The owner's deck-building idea (play towards Steel or Glass; sell bridge jokers; plan for the X-mult jokers the
   plan unlocks) is a strategy idea. Under AGENTS.md it may enter as a feature, a teacher or a baseline, never as a
   reward term. shop01 is pure behaviour cloning with no reward at all, so there is nothing to add it to even by
   mistake; the rule matters for shop02 (PPO on the learned shop), where the critic, not the reward, must carry the
   value of a deck plan.

**One readout inside scope (added to section C as readout 9).** Fading-joker share of the clone's joker buys, own-shop
panel events, against C's on the same panel: Popcorn + Ice Cream as a share of joker buys (C: 6,993 of 90,337 = 7.7%
pooled over both jackdaw versions; compute the ft01_sK@1M + C figure from `runs/ft01_1M_shopC_panel`'s jsonl for the
paired number). Prediction: the clone's share within 3 points of C's. It reads whether the clone copies C's habit,
which it should if it is a clone; a much lower share would mean the head is not using joker identity, a much higher
one that it over-generalises "cheap joker with chips or mult". Nothing in the verdict depends on it.

**Candidate next steps, listed for the hand-off, not decided here.**
- shop02: PPO from shop01 with the shop head and critic unfrozen, the first experiment that can move the win rate above
  1%; whether it learns to sell Popcorn by Ante 4 is a direct test of "the value function sees past one hand".
- A longer-horizon teacher (C with a rest-of-run valuation; entry 25 showed the economy term, not the horizon, caused
  stage 2's loss), re-cloned with the same tooling: shop01's pipeline makes a new teacher a data change, not a code
  change.
- Tarot, Spectral and Standard-pack valuation by the same before-and-after score of the deck, and a deck-plan feature
  or teacher built from the owner's note. These are features or teachers; they are listed so the next pre-registration
  names them, not so shop01 grows.

## H. Order of work: shop01 first, or a better teacher (C3) first

Added at the owner's request (facts section 12; `design_ideas.md` "Shop C's horizon", e6024e1). The owner wants the agent
eventually to modify the deck (Lucky, Steel, Stone cards have value on their own; The Hanged Man trims the deck so a
Blue Seal card shows up more), worries C leaves too little money for jokers plus Tarots, and wants growing jokers valued
over the run and Popcorn / Ice Cream discounted past Ante 2-3. All of it enters as a feature, a teacher or a baseline,
never as a reward term.

**Facts that bear on a C3's feasibility** (checked in the code unless marked):
- C's `Valuation` deals 32 hands from the whole card pool (deck + hand + discard, `scripted_shop.py:162`) and scores the
  best structural combo with the rest of the hand held (`pure_score.Scorer`), so a before/after test on the pool would
  count Steel (held X1.5), Stone (+50, always scores), Lucky (+20 mult at 1 in 5, "independent" rng), Glass, and a thinner
  pool after The Hanged Man. It does not count anything paid in money or at round end: Lucky's $20, Gold cards, Blue
  Seal's Planet. Those would need a new term, and stage 2's money term is the one that cost 1.1 blinds (entry 25).
- Stage 2 already values a joker over three rounds of three hands with jackdaw's round-end step between them
  (`Valuation._sequences`, `SEQ_ROUNDS, SEQ_HANDS = 3, 3`), so Popcorn fades inside that test. C2s (sequence on, money
  term off) bought Popcorn 189 times against C's 216 per 900 games and scored 11.42 / 11.71 / 11.45 against C's 11.21 /
  11.74 / 11.38: C2s minus C +0.21 +/- 0.29, -0.03 +/- 0.27, +0.07 +/- 0.30, no measured difference (entry 26). A horizon
  of one ante did not move the panel. A run-long horizon is untested; its expected gain is unknown and, on this
  evidence, not large. Stage 2 costs 0.38 s per valuation against 0.03 (`shop_baseline_stage2_panel.txt`), about 26 s per
  game: a 300-game panel at 6 workers about 22 min per seed, 1.1 h for three.
- **Using a Tarot needs card targets chosen from the hand.** `UseConsumable` with a targeting Tarot expands into card
  combinations (`gymnasium_wrapper._enumerate_actions`, `_TARGETED_ENTITY_SOURCES`), and in the shop there is no hand: my
  diagnostic saw 0 card-targeted entries in 183 shop-phase tables. So a teacher that buys The Chariot must also act in
  `selecting_hand` to use it, which is outside C's phases (`SHOP_PHASES`), outside the shop head's slots, and inside the
  student's hand play that shop01 freezes. Picking a Tarot inside an Arcana pack also carries card targets
  (`PickPackCard` with `target_indices`); whether a hand is dealt during a shop pack opening in jackdaw I did not check
  **(unverified)**. Either way, deck modification is a hand-play-phase skill as much as a shop skill.
- **The observation has no deck-wide enhancement or seal counts.** Hand cards carry enhancement and seal
  (`encode_playing_card` features 3 and 5); `global` has deck size, discard size and the discard pile's rank/suit
  histogram, nothing about the deck's enhancements (facts section 12, from the encoder's feature list). A clone of a
  deck-building teacher would need a deck-summary feature (the wrapper can compute it from `raw["deck"]`) before it could
  learn when a Steel plan is under way.
- **Money.** With C, dollars entering each shop (ft01 + C, `visits.csv`): Antes 1-4 about $8-13, Ante 6 $27, Ante 8 $65.
  The owner's worry holds for Antes 1-4 (a $3 Tarot competes with a $4-6 joker); late money is unspent. A reserve cost
  about 1 blind (entry 24) and the economy term more (entry 25), both measured when only jokers were worth buying.
- Deck-gated jokers (Lucky Cat, Glass, Steel, Stone Joker) are excluded from the shop pool until the deck holds the
  enhancement (jackdaw `pools.py:445`); 0 of them in about 20k C games.

### Option 1: shop01 as planned, then a better teacher re-cloned with the same tooling
- **Answers:** can the network make a scripted shop's decisions itself (the L2 question), with C as the teacher.
- **Cost:** 2-3 agent days of tooling (P1-P6), 6-8 h of box time (section D). A later C3 re-clone is a data change:
  about 1.1 h per 3,000 label games plus BC and panels, 3-4 h.
- **Risk:** low on the experiment's own terms (the gates catch a bad clone early); the ceiling is C's, about 1% wins.
- **Win rate:** none from shop01 itself; it removes the crutch and makes shop02 (PPO on the learned shop) possible,
  which is the first experiment that can move the win rate.
- **Reuses:** builds everything; every later teacher inherits P1-P6.

### Option 2: C3 first, measured as ft01_sK + C3 against + C on the panel, then shop01 clones C3
Two sizes of C3, because they differ by an order of magnitude in cost:
- **C3-joker (run-long or fading-adjusted joker value; Planets as today; no deck changes).** Tooling 1-2 agent days
  inside `scripted_shop.py` (a new arm, frozen thresholds, pilot on the 30 non-panel pilot seeds as entry 24 did);
  box time about 10 min for the pilot and about 1.1 h for the three-seed panel if it uses the sequence valuation, 20-30
  min if it stays at stage-1 cost. **Answers:** whether a longer joker horizon helps this hand play at all. **Risk:**
  real, and measured: stage 2 lost 1.1 blinds and C2s gained nothing; a "better" teacher can be worse. **Win rate:**
  unknown; the +C arms have all landed at 0.7-1.1% wins regardless of shop variant (entries 24-26, 36). **Reuses:**
  nothing of shop01's tooling; it is a scripted-shop experiment of the kind the project has run three times.
- **C3-deck (Tarots, Arcana / Standard packs, Hanged Man trimming, deck-gated jokers).** Tooling 1-2 agent weeks: the
  controller must act in `selecting_hand` to use a Tarot (a new phase split between teacher and student, in training,
  recording and evaluation), the before/after deck test with pack-opening card targets, money rules that survived
  entries 24-25, and, for the clone later, a deck-summary observation and a head that covers card targets (the shop head
  of this plan does not). Box time for the panels is small (about 1-2 h); the pilot and tuning rounds are agent time.
  **Answers:** whether deck building with this hand play reaches past the Ante 5-8 wall. **Risk:** high: four or five
  changes to the teacher at once, each with a stage-2-sized chance of losing a blind, and the measurement would not say
  which one did what unless they are added one arm at a time (entry 26's lesson), which multiplies the tooling.
  **Win rate:** this is the one route on the table that could in principle raise the ceiling above 1% (multipliers by
  Ante 8), but as a scripted teacher, not yet as the agent. **Reuses:** none of shop01's; it changes what shop01 would
  later need (hand-phase actions, deck features).

Under either size, shop01 then clones C3 with the same tooling and the same rules, with `ft01_sK + C3` as the paired
baseline row (it would exist on 42404f6 from the C3 panel). The delay to the L2 question is the C3 work: 1-2 days or
1-2 weeks, plus one more panel round.

### Option 3 (hybrid, recommended): shop01's tooling now, a C3-joker pilot beside it, shop01 clones whichever teacher wins
- Build P1-P6 (2-3 agent days). The box is idle during tooling; in parallel a second thread writes **C3-joker** as a
  new arm of `scripted_shop.py` with frozen, pre-registered thresholds (not tuned on the panel), pilots it on the 30
  pilot seeds, and runs the three-seed `ft01_sK@1M + C3` panel on 42404f6 (about 1.1 h). Pre-registered rule, run08's
  per-seed form: all three paired CIs of (+ C3 minus + C) above zero -> shop01's teacher is C3 and its baseline row is
  + C3; otherwise C, as planned. No panel seed is used for tuning. Scope limit, fixed now: C3-joker changes joker
  valuation only (a fading discount by remaining rounds; growth credited over remaining rounds; no money term, no deck
  changes, no Tarots), so a difference from C has one cause.
- **Answers:** both questions on their own baselines, and the clone question against the better of the two teachers.
- **Cost:** shop01's unchanged (2-3 days, 6-8 h) plus 1-2 agent days and about 1.5 h of box time for C3-joker; the
  label collection starts when the C3 panel is read, so shop01 is delayed by at most the C3 tooling, which runs in the
  same days.
- **Risk:** C3-joker loses or ties (likely, on C2s's evidence): then nothing is lost but 1-2 days, and the pre-registered
  rule sends shop01 to C. Two threads at once means two campaign logs for the owner to follow.
- **Win rate:** as option 1 unless C3-joker wins, in which case the clone's ceiling is C3's.
- **Reuses:** shop01's recorder and head take any teacher; the C3 panel tooling is `scripted_shop.py`'s own.
- **Deck modification (C3-deck) is deferred past shop01 in every option.** It is a hand-play-phase skill (Tarot targets)
  plus a deck observation plus money rules, three changes with their own pre-registrations. It is the project's best
  candidate for raising the ceiling and should be the next design note after shop01's verdict, built one arm at a time
  as entry 26 taught, with the deck-summary feature as its first observation change. It never enters a reward.

**Recommendation:** option 3. **Owner question:** which order: (1) shop01 then C3, (2) C3 first (joker-only or deck), or
(3, recommended) shop01 tooling now with a C3-joker pilot beside it and a pre-registered rule choosing shop01's teacher?

## F. Decisions that are the owner's

1. **Architecture.** (a) Per-action shop head on a frozen ft01, with the observation prerequisites P1-P2 (recommended);
   (b) the close-out's plain recipe, BC into the shared logits with a KL anchor, cheaper to build (about 1 day) but
   blind to pack jokers and to index shifts. Recommendation: (a).
2. **Pack-joker fix locally in our wrapper** (recommended; the owner has deferred upstream filing) vs. wait for
   upstream. Recommendation: local, documented in the wrapper docstring as `honest_view.py` documents the face-down fix.
3. **C's valuation as a feature.** (a) Not in the main recipe; recorded for readout 7; shop01v built only if G0 or G1
   fires (recommended); (b) include from the start (the fastest route to a C-level own shop, but it ties the agent to
   the 32-hand valuation and the clone becomes a threshold fit). Recommendation: (a).
4. **DAgger rounds.** (a) Three fixed rounds, 6,000 games, about 2.5 h of collection (recommended); (b) round 0 only
   (saves about 2 h; the clone never sees its own states). Recommendation: (a).
5. **Shared label data across seeds** with ft01_s1's hand play in the collection (recommended, as every clone
   experiment did) vs. one collection per seed (3x the collection cost, no expected difference since the hand players are
   alike).
6. **Primary bar** -1.0 non-inferiority (recommended) vs. -0.5.
7. **Seed-1 gate at 8.0** own-shop blinds (recommended) vs. the proposal's 7.0.
8. **Scope of C's blind spots** (section G): out of scope for shop01, named as the ceiling, one readout (recommended)
   vs. widen shop01 to a changed teacher now. Recommendation: out of scope.
9. **Order of work** (section H): shop01 first, C3 first, or the hybrid. Recommendation: the hybrid (option 3).
10. **Budget:** 2-3 agent days of tooling plus 6-8 h of box time, all before any PPO on the shop. The step after a
   REACHES C is shop02: PPO from shop01 with the shop head (and critic) unfrozen, the first experiment that can move the
   win rate above 1%.

## Claims to check

`eval_summary.csv` (42404f6): ft01_sK@1M own 3.24 / 3.23 / 3.12, + C 11.06 (0.57) / 11.24 (0.54) / 11.29 (0.54), wins
0.0133 / 0.0067 / 0.0133; run07 own 7.87 / 7.63 / 7.77, + C 11.21 / 11.74 / 11.38; run10_s1 own 7.70; run08_s1 own 2.99,
+ C 11.54; gapw01_s1 own 2.90, + C 10.97. Facts section 3: ft01 + C decisions per game 27.2 (NextRound 11.05, Reroll
8.10, BuyCard 4.73, OpenBooster 1.12, PickPackCard 0.99, SellJoker 0.74); own shop 6.8 (Reroll 3.58, NextRound 3.24).
Facts section 4: beta = 1 6.5-8 s/game/worker, 0.16 s per C label; 300-game panel 3-9 min. `observation.py`:
`encode_playing_card` returns only `v[7] = 1, v[12] = pos` when `card.base is None` (line 394); `encode_joker` line
420; `encode_shop_item` line 531; `v[21] = reroll_cost / 10` line 779; `_PHASE_IDX` shop 3, pack_opening 4 (line 137).
`gymnasium_wrapper._enumerate_actions` (line 330): types in id order, entities in index order; `_ENTITY_INFO` shop_item
max 10, pack_card max 5, joker 5. `slot_head.py`: head 136 -> 64 -> 1, zero-initialised last layer, off outside hand
play. `train_bc.py`: `build_model` always fresh; loss over all rows; holdout by seed; EVAL refusal. `record_teacher.py`:
per-decision beta coin, label before action. `scripted_shop.py`: `SHOP_PHASES`, `ShopController._pending`, `_seen`,
`rerolled()`, `record_action`; `_verdict` lines 877-883; `RECIPE_FLAGS` line 804. `trail_review_ft01.md` flag 5:
gates never self-enforcing. `ft01_closeout.md` section 3: the proposal, its -1.0 rule, 7.0 gate, 5 h estimate.
