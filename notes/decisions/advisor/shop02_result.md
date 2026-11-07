# shop02 result review (fresh Fable sub-agent, 8 Nov 2026, campaign protocol step 6)

**Verdict: REAL, high confidence.** The +2.81 blinds over shop01b (CI +2.41 to +3.20) and the +2.05 over ft01 + shop C
(CI +1.61 to +2.49) are play under the game's rules, measured by the same harness, on the same panel seeds, with hand
play bit for bit the teacher's. I recomputed both statistics from `data/jackdaw_42404f6/per_seed.csv` and they match
`data/shop02/primary.txt` and `vs_C.txt` to the third decimal. I hunted for economy exploits, counting errors, harness
differences and jackdaw mismatches and found none that could produce the gain. Two findings the write-up must carry
in its first paragraph: (1) the gain comes from the economy and the midgame (Antes 2 to 6), and the extra survivors
mostly die at Antes 7 and 8 holding $100 or more that the head never spends; (2) **ft01_s2's hand player sells all of
its jokers during some boss blinds** (The Manacle, The Window, Amber Acorn), a trunk habit that was frozen into every
seed-2 row of this campaign and is recorded nowhere before this note. It costs shop02_s2 blinds, so it cuts against
the result, not for it.

Reviewed read-only. Scratch and outputs under `logs/shop02/result_review/` (`recompute.py`, `mech.py`, `mech2.py`,
`mech3.py`, `replay.py`, their `.txt` outputs). No file under `data/`, `runs/` or `scripts/` was changed. The advisor
tool (Fable) was consulted twice: on the provisional reading before writing, and on the finished note.

**Disclosure.** I replayed six panel games greedily to inspect them (`replay.py`, one torch thread, about 2 s each):
100079 under `shop02_s2`; 100132, 100159, 100221 and 100071 under `shop02_s2`; 100168 under `shop01b_s2`. All six
rows were already recorded and public, each replay reproduced its recorded blinds and ante, and nothing was chosen
from them. No other game was played. No training, no new panel row.

## 1. Numbers (question 2)

Recomputed from `per_seed.csv`, paired per panel seed, 1.96 sd (ddof 1) / sqrt(300):

| seed | shop02 own | shop01b own | d | CI | better / worse / same | vs ft01@1M + C | d | CI |
|---|---|---|---|---|---|---|---|---|
| 1 | 13.07 | 10.27 | +2.80 | +2.26 to +3.34 | 189 / 49 / 62 | 11.06 | +2.01 | +1.40 to +2.62 |
| 2 | 13.06 | 10.44 | +2.63 | +2.10 to +3.15 | 188 / 45 / 67 | 11.24 | +1.83 | +1.27 to +2.38 |
| 3 | 13.60 | 10.61 | +2.99 | +2.43 to +3.55 | 196 / 51 / 53 | 11.29 | +2.31 | +1.72 to +2.90 |
| copies-mean | | | **+2.81** | **+2.41 to +3.20** | | | **+2.05** | **+1.61 to +2.49** |

Frozen rule: HELPS (all three CIs above 0). Non-inferiority vs C at -1.0: REACHES C, and in fact exceeds it. The
prediction (+0.0 to +0.6; vs C -0.7 to -0.2) was missed on the high side by a factor of about five. Each seed's gain is
about 8 standard errors (CI half-width / 1.96, about 0.28) above the prediction's upper bound.

Histograms (`recompute.py`): shop01b's mode is 11 blinds (death at the Ante 4 boss: 64 to 74 games per seed); shop02's
mode is 14 (death at the Ante 5 boss: 60 to 64 games) with a second mode at 17 (Ante 6 boss: 36 to 38). The whole
distribution shifts one ante to the right.

Wins (24 blinds): shop02 5 games over three copies (s1 100060, 100236; s2 100236; s3 100078, 100261) against shop01b's 1
(s2 100281, lost by shop02_s2) and C's 4 / 2 / 4. The sell-rule rows add nothing (shop02c +0.05 +/- 0.07, shop02c3
-0.01 +/- 0.12): PPO had already raised the sell rate past where the rule helps.

## 2. Harness and counting (question 1)

| check | result | evidence |
|---|---|---|
| Arm A panel rows equal the plain `reevaluate.py` rows | identical, 3 of 3 seeds, 300 of 300 games | `mech2.py`; the lane's own check would have stopped the unit otherwise (`scripted_shop.py` main) |
| vs-C baseline reuse (`shop02_sK + C` = `ft01_sK@1M + C`) | `shop01b_sK+shopC` rows equal `ft01_sK@1M+shopC` rows, 3 of 3 | `mech3.py`; trunk gate 4 of 4 per seed in `checks.jsonl` |
| Same env flags for shop02 and shop01b rows | yes: `honest_menu, discard_menu, actions 640, shop_actions` | `reevaluate.py` ROWS; `scripted_shop.py` RECIPE_FLAGS |
| Blinds consistent with ante | every non-won game has 3(a-1) <= blinds <= 3(a-1)+2 and every win has 24; 0 violations in 2,700 games (9 arms) | `mech3.py`; `RunWrapper.step` counts a leave of `selecting_hand` not into game over |
| Dead ends, masked actions taken, step cap | 0, 0; longest game 177 agent steps (cap 600) | rows |
| Honest score check (`HandSummaryWrapper`) | 0 unexplained mismatches in every arm | rows `score_mismatch_unexplained` |
| Deals | panel games are seeded `str(100000 + k)` (`balatro_env.reset`, `kwargs["seed"]`); training deals are `TRAIN<K>x<worker>_<episode>`; no overlap | jackdaw `env/balatro_env.py:100`, `train_ppo_baseline.py` |
| Thread cap | `--worker-threads 1` replay check (20 seeds, 60 rows identical) in the pre-registration | `logs/shop02/threadcap_replay.log` |

Nothing in the harness treats shop02 differently from shop01b or C.

## 3. Economy and rules (question 1)

| check | result | evidence |
|---|---|---|
| Sell value | gain per sell equals `max(1, floor(cost/2)) + extra_value` (jackdaw `card.py:481`, vanilla `Card:set_cost`); dollars gained / cost mean 0.48 in every arm; 2 to 4 sells per arm gain $10 to $20 (Gift Card and Egg raise `extra_value`, vanilla) | `mech2.py` sell gains |
| Interest | `min(money // 5, 5)` per round (`economy.py:270`, vanilla); above $5 only in 4 games, all holding To the Moon (+$1 per $5, vanilla) | `mech2.py` |
| Hand levels (Planets) | base and per-level chips/mult table equals vanilla `game.lua` (Pair 10x2 +15/+1, Two Pair 20x2 +20/+1, Straight 30x4 +30/+3, ...) | `data/hands.py` HAND_BASE |
| Shop slot rates | Joker 20, Tarot 4, Planet 4, Spectral 0, playing card 0, as vanilla | `run_init.py:99-103` |
| Reroll cost | base $5 plus $1 for every paid reroll taken (`reroll_cost_increase`), free rerolls honoured; the per-shop reset was not checked here | `shop.py:549, 888` |
| Vouchers, tags | 0 vouchers redeemed in any arm | events |
| Debt | 0.00 events at negative dollars per game in shop02_s1 and s2, 0.03 in s3 (shop01b 0.03 to 0.06, C 0.01 to 0.09) | `mech3.py` |
| Buy-then-sell in the same visit | 39 / 64 / 49 per 300 games (shop01b 1). Mostly slot swaps (a joker bought, then a weaker one sold once the board is full) and Credit Card ($1 to buy, $1 to sell: a $0 no-op the argmax takes 9 / 26 / 9 times). No money is made | `mech2.py` |
| Jokers lost outside the shop | 0.69 to 0.90 per game (shop01b 0.42 to 0.64): Gros Michel, Ice Cream and Popcorn destructions over longer games, plus seed 2's in-blind sells (section 5) | `mech3.py` |
| Fading jokers | Ice Cream and Popcorn self-destruct at 0 as in vanilla (`jokers.py:1582, 1605`) | code |

The two known jackdaw mismatches (`notes/research/spectral_cards.md`, Ectoplasm and Ankh) involve Spectral cards;
shop02 bought no Spectral (picks: 2 in s1, 0 elsewhere). No mismatch touches anything the head does.

## 4. Mechanism (question 3)

All numbers per game from the arm A events (`mech.py`, `mech3.py`); "per game reaching" divides by games that reached the ante.

**The economy first, then more and better shopping.** Compared with shop01b and C on the same hand player:

| | shop02 s1 / s2 / s3 | shop01b s1 / s2 / s3 | + C s1 / s2 / s3 |
|---|---|---|---|
| rerolls per game reaching Ante 1 / 2 / 3 | 0.24, 0.84, 1.2 / 0.09, 1.2, 2.0 / 0.12, 0.99, 1.35 | 0.71, 1.69, 2.5 (all) | 0.71, 1.7, 2.4 (all) |
| interest per round | 2.44 / 2.37 / 2.61 | 0.52 / 0.5 / 0.6 | 0.58 / 0.6 / 0.6 |
| dollars entering the shop, Antes 3-4 | 31 / 26 / 31 | 12 / 12 / 13 | 12 / 12 / 12 |
| joker buys per game reaching Ante 3 / 4 / 5 | 1.56, 1.23, 0.72 / 1.83, 1.25, 0.80 / 1.64, 1.18, 0.80 | 0.94, 0.25, 0.06 / 1.06, 0.27, 0.12 / 0.86, 0.23, 0.04 | 1.14, 0.40, 0.19 / 1.17, 0.44, 0.17 / 1.14, 0.45, 0.15 |
| SellJoker per game | 2.64 / 3.44 / 3.07 | 0.39 / 0.61 / 0.41 | 0.74 / 0.80 / 0.83 |
| Planet buys per game | 1.63 / **0.11** / 1.7 | 0.16 / 0.17 / 0.06 | 0.30 / 0.29 / 0.31 |
| jokers at end | 4.49 / 4.21 / 4.66 | 4.29 / 4.12 / 4.36 | 4.22 / 4.08 / 4.20 |

The head skips the early rerolls, which puts it near the $25 interest cap by Ante 3 (mean $21 to $24 entering the
Ante 3 shops) and at it by Ante 4 ($5 per round against shop01b's $0.5), and spends that on jokers at Antes 3 to 5, where shop01b and C have almost stopped buying (0.25 to 0.45 buys per game at
Ante 4 against 1.2). It sells three to four times as often, mostly flat jokers (Scholar, Walkie Talkie, Lusty, Greedy,
Smiley, Even Steven). The jokers it keeps are the growing or scaling ones (Banner, Abstract, Blue Joker, Misprint,
Half, Swashbuckler); Ice Cream and Popcorn are bought at Antes 2 to 5 as bridges and are not among the late boards.

**Where the blinds come from.** Of the games that reach an ante, the share that beats it:

| ante | shop02 s1 / s2 / s3 | shop01b s1 / s2 / s3 | + C s1 / s2 / s3 |
|---|---|---|---|
| 2 | 0.93 / 0.95 / 0.95 | 0.87 / 0.88 / 0.88 | 0.88 / 0.89 / 0.87 |
| 3 | 0.93 / 0.95 / 0.95 | 0.88 / 0.88 / 0.89 | 0.82 / 0.87 / 0.86 |
| 4 | **0.81 / 0.80 / 0.85** | 0.54 / 0.55 / 0.52 | 0.66 / 0.66 / 0.67 |
| 5 | 0.49 / 0.51 / 0.52 | 0.26 / 0.26 / 0.31 | 0.46 / 0.40 / 0.48 |
| 6 | 0.32 / 0.33 / 0.30 | 0.10 / 0.19 / 0.22 | 0.34 / 0.28 / 0.23 |
| 7 | 0.16 / 0.11 / 0.11 (n 32 / 35 / 35) | 0.00 / 0.17 / 0.00 (n 3 / 6 / 8) | 0.38 / 0.25 / 0.31 (n 21 / 16 / 16) |
| 8 | 2/5, 1/4, 2/4 | 0/0, 1/1, 0/0 | 4/8, 2/4, 4/5 |

The gain is Antes 2 to 6, largest at Ante 4 (+0.15 to +0.18 over C, +0.27 to +0.33 over shop01b). At Ante 7 shop02 passes
13 of 102 pooled games, C 17 of 53. **Read this with the survivorship caveat:** shop02 carries to Ante 7 boards that C's
play would have lost at Ante 4 or 5, so "shop02's extra survivors die at Ante 7" is the honest sentence, not "shop02 is
worse at Ante 7".

**The money is not converted late.** Share of shop visits entered with $30 or more, and the mean: Antes 3-4 31 to 45%
($26 to $31); Antes 5-6 79 to 88% ($50 to $63); Antes 7-8 86 to 96% ($80 to $88). Money above $25 earns nothing, and
rerolls per visit stay near 0.5 whatever the cash. In the replay of 100079 under shop02_s2 the head enters every shop
from Ante 6 on with $128 to $167, rerolls once and buys nothing. One reading, a hypothesis for the next experiment
rather than a measurement: the critic learned that money predicts survival (it does, through Ante 6) but not that its
marginal value falls to zero at the cap.

**Seed 2 without the Planet lever.** s2 bought 0.11 Planets per game yet scored 13.06, the same as s1 (13.07, 1.63
Planets). Its per-ante pass rates match s1's to two points. It got there with the same economy, more sells (3.44),
more joker buys at Antes 2 to 4 (2.37 / 1.83 / 1.25) and more rerolls (7.3 per game against 6.4). So the Planet lever
is one way to spend the money, not the cause of the gain; the economy is the common factor in all three copies.

## 5. New finding: ft01_s2's hand player sells its jokers at some boss blinds

Sixteen shop02_s2 games end at Ante 4 or later with zero jokers, 14 of them at a boss blind (shop01b_s2 6,
shop01b_s2 + C 6; seeds 1 and 3: 0 to 2). The shop events cannot explain it: in 100079 the head acquired 12 jokers and
sold 7 in the shop, so 5 should remain. The replay shows the five sold in the `selecting_hand` phase, one per agent
step, at Amber Acorn (Ante 8); 100132, 100159 and 100221 show the same at The Manacle and The Window (Ante 4), 100071
at The Manacle (Ante 7), and shop01b_s2's 100168 at The Manacle. Five of the 16 were replayed; the other 11 fit the
same pattern (a boss death with an empty board) but were not replayed. The head writes logits only in the shop and
pack phases (`shop_head.py`); in `selecting_hand` the frozen trunk decides, so this is ft01_s2's hand player,
identical in every seed-2 row of shop01, shop01b, shop01c and shop02 and in the + C rows. A grep of the ft01 and
shop01* reviews for sell-related lines (`advisor/ft01_closeout.md`, `ft01_draft_review.md`, `shop01_result.md`,
`shop01b_result.md`, `shop01c_result.md`) finds only shop-phase sells, so this is new. It loses the game on the spot,
so it depresses shop02_s2 by the extra boss deaths it suffered for surviving longer; it cannot inflate the gain. It
is a reason the trunk should train in the next experiment, and a post-mortem item for the ft01 write-up.

## 6. The always-won seeds (question 4)

| seed | shop02 s1 / s2 / s3 | + C s1 / s2 / s3 | what C did |
|---|---|---|---|
| 100079 | 11 (A4) / 23 (A8) / 11 (A4) | 24 / 24 / 24 | Half Joker at Ante 2, then Ramen, **Bootstraps** (+2 mult per $5) and Stuntman at Antes 5-6, holding $185 |
| 100279 | 23 (A8) / 20 (A7) / 23 (A8) | 24 / 24 / 24 | Scary Face, Stuntman, Green Joker, Misprint, Gros Michel, Card Sharp, Abstract, then **Cavendish** (X3) at Ante 8, never above $14 |

On 100079 two shop02 copies hoarded $85 to $120 by Ante 3-4, bought Ride the Bus instead of Half Joker, and died at the
Ante 4 boss with four and five jokers and the cash unspent; s2 reached Amber Acorn and then its hand player sold the board
(section 5). On 100279 all three copies reached Ante 7-8 with $100 to $168 and died on +chips/+mult boards (Stuntman,
Abstract, Misprint, Blue Joker, Card Sharp) where C's board had an X-mult. The reading: C's one-hand valuation picks
the scaling piece when it is offered, and the last two antes need X-mult, which money alone does not buy. The owner's
note said this (`design_ideas.md`, "by Ante 8, +chips and +mult alone do not reach the blind targets"). Two seeds
illustrate; the pooled Ante 7 rates above are the evidence.

## 7. What the write-up has to say (question 5)

1. The result, with its numbers, the frozen rule, and the missed prediction stated as a miss. The premise ("the
   teacher bounds the gain") was wrong because the head reads the offers and the money and PPO used them; the seed-1
   round questioned that premise at 11:48Z, four hours before the first panel row, so it was caught in the trail.
2. The mechanism as in section 4: economy first (fewer early rerolls, interest at the cap by Ante 3), then more joker
   buys at Antes 3 to 5, three to four times the sells, Planets in two of three copies. These are the ideas in
   `design_ideas.md`; PPO found them from blinds alone with no reward term.
3. The per-ante pass rates with the survivorship caveat, the hoarding figures, and the C always-won seeds as the
   limit of the strategy: shop02 wins the midgame and does not convert the money into late power.
4. The seed-2 hand-player finding (section 5) as a new post-mortem item, with the replays named.
5. Training-time numbers only with their caveats (sampled, training deals), and no translation to panel blinds. The
   training curve's final-250k rise (+0.44 / +0.10 / +0.16) and the extension rule's "no" stand.
6. Wins: 5 own-shop wins over three copies against 1 before, in 900 games; the win rate is still about 0.6% and the
   headline number has not moved in any way that 300 seeds can measure.
7. The disclosure block: the seed-1 pilot (recorded), the six replays here, and that readouts ran as frozen because the
   optional economy readout was not amended in time (the mechanism fields above come from the recorded arm A events, so
   nothing was lost).

## 8. Next experiment (question 5)

Recommendation, in order:

1. **shop03: unfreeze the trunk from `runs/shop02_sK/final.zip`** with the critic that shop02 trained, lr 1e-4, 1M
   steps x 3 seeds, own shop in the loop. Why this and not another head-only run: the three largest remaining
   losses are the trunk's or need the trunk. (a) Seed 2's hand player sells its board at boss blinds (section 5).
   (b) Hand play was trained under C's shop and cannot adapt to the Planet levels and boards the head now builds. (c)
   The head's late hoarding may be partly the critic's doing, but the hand player's inability to use a bigger board
   is the other half. Required in the pre-registration: a hand-play drift readout (agreement of the trunk's
   `selecting_hand` argmax with ft01's on a held-out set; a fall is expected, a collapse is a stop rule), the same
   stop rules and trunk-free checks as shop02, the per-ante pass-rate readout with the survivorship caveat written
   in, wins, and the Ante 7 pass rate as a secondary. **The vs-C reuse breaks:** `shop03_sK + C` no longer equals
   `ft01_sK + C` once the trunk moves, so the + C rows must be played. Prediction to pre-register: a smaller gain than
   shop02's (the economy is found; what is left is conversion), with the first readable signal being the Ante 7 pass
   rate and the zero-joker boss deaths in seed 2 going to about 0.
2. **If the owner wants the cheaper step first: a pre-registered 2M continuation of the heads** as a new experiment,
   not an amendment (the frozen rule said no and should stay said). Seed 1 was still rising (+0.44 over its previous
   250k). It cannot fix section 5 and the hoarding suggests the head has found what the critic can see.
3. **Not recommended now:** any reward or feature change aimed at the hoarding (a money term, an interest-cap
   feature). The owner's rule is strategy ideas enter as features, teachers or baselines, never as reward terms; an
   explicit interest-cap feature is allowed under that rule but should wait until the trunk experiment shows whether
   the hand player can use the money the head already has.
4. **Side item for the ft01 write-up and jackdaw**: name the boss blinds where ft01_s2 sells its board (The Manacle,
   The Window, Amber Acorn) and check whether ft01_s1 and ft01_s3 do it under sampling. It is a hand-player bug,
   and the first candidate for the trunk drift readout in shop03.

## Recommendations

1. Record the verdict as **REAL (high confidence)**: real play, same harness, same rules, no exploit found; the
   numbers recompute exactly.
2. Lead the write-up with the mechanism (economy, then midgame shopping) and its limit (late hoarding, no
   conversion), using the per-ante pass-rate table with the survivorship caveat.
3. Report the seed-2 hand-player finding (section 5) as new, with the six replays named and the fact that it depresses,
   not inflates, the result.
4. State the missed prediction and the wrong premise, and that the seed-1 round flagged it before the panel ran.
5. Keep the extension decision as frozen (no 2M under shop02). A 2M continuation, if wanted, is a new
   pre-registration.
6. Propose shop03 (trunk unfrozen from shop02's finals, critic kept, lr 1e-4) as the next pre-registration, with the
   + C rows played rather than reused and the readouts in section 8.
7. Add the disclosure block (pilot, replays, readouts as frozen) to the notebook entry.
