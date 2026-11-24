# Round 32 choice of lever, Opus seat, round 1

Written 24 Nov 2026 by the Opus seat (claude-opus-5-5, high) against `round32/lever_brief.md`. Read-only work: no
code edits, commits, games or Mac access. Scratch scripts and the 3,000-game extract are in `/tmp/round32_lever_opus/`
(`load.py` builds the Round 29 filled world from `archive/round29/out/` by `pairs.csv` `source`; `a1.py` to `a8.py` are
the diagnostics). "Recomputed" means I computed the number from raw records with the named script. Everything else is
quoted from the named file.

## 1. Recommendation

**I agree that Round 32 should be a shop-records facts pass on spent deals, but its scope must change.** The
working proposal, as the Round 31 verdict seats framed it, asks one question first: were affordable jokers skipped
before the Ante 7-8 Bosses? The project has already answered that question four times, and the answer has always been
"rarely". The pass should instead record what existing streams cannot show: the full shelf at every shop decision
(including non-joker offers and pack contents), the cash, the deck's enhancements, and the hand levels. Those are the
gaps Round 30's records pass listed as blockers (`round30/facts/trackS.md` section 2). Then a capped same-state score
estimate should run on the offer classes that pass an exposure floor.

The evidence behind the rescope:

1. **One-joker trades run out of headroom as the board fills.** R and RR already score every allowed sell-one,
   buy-one pair at every agent shop exit in Antes 4-8, across up to six shelves per exit. Recomputed per exit
   (`a7.py`, best `r` over the exit's evaluations; 17,359 exits):

   | Ante | Exits | Exits with a swap | Best r, median | Best r, p90 | Exits with best r >= 0.15 |
   |---|---:|---:|---:|---:|---:|
   | 4 | 5,301 | 23.8% | -0.001 | 0.373 | 25.9% |
   | 5 | 5,344 | 15.6% | -0.068 | 0.250 | 16.6% |
   | 6 | 3,950 | 9.5% | -0.114 | 0.149 | 9.9% |
   | 7 | 1,964 | 7.0% | -0.150 | 0.097 | 7.2% |
   | 8 | 800 | 6.9% | -0.157 | 0.098 | 7.2% |

   By Ante 7, the best joker trade on offer lowers R's one-hand score at most exits. The board is full from Ante 3
   (93-99% of boss entries hold 5 jokers, `a4.py`). The table counts exits with at least one scored pair. It leaves
   out the 5,678 evaluations that ended `no_offer` or `free_slot` (`a4.py`). Caveats: R scores a neutral blind on 32 sampled hands, records
   only the best pair per evaluation (`replacement_rule.py:543-551`), and never sells growing, money, copier or
   cash-scaled jokers. Earlier results agree. shop04's offers check found that the agent bought 86-92% of the upgrades
   shop C would buy (`shop04/preregistration.md:206-213`). Round 24 found a 0.10 clear-chance gain at only 6.3%
   [3.5%, 13.0%] of fights (`round24/results/results.md`). Round 30's S2 candidate failed its floor even at f_save = 1
   (`trackS.md` section 4). shop22 (RB, R scored against the coming boss) stopped on low exposure (README row 84).
   Round 28's B1 (spending below the $25 floor on trades at the last shop) found 21 trades and changed three boss
   outcomes in 388 pairs (`advisor/round30_lever_sol_r1.md`, line 57).

2. **Deck building and hand levels are almost absent from the baseline.** Counts over the 3,000 Round 29 world games
   (recomputed, `a2.py`, `a7.py`): Tarot buys 430 (0.14 per game), Arcana packs 73, Standard packs 121, Spectral packs
   11, Celestial packs 400, Planets used 3,262 (1.09 per game), vouchers redeemed 0. Buffoon packs, by contrast, were
   opened 4,833 times. In Antes 4-7, the average game spends $63 of about $81 on rerolls (RR $47.5, the network
   $15.6), $14.9 on jokers, $1.8 on Planets, $1.1 on packs and $0.3 on Tarots (`a6.py`). The main hand at Ante 5 and
   later is Pair, Two Pair or High Card in nearly every game, winners included (`a5.py`). The owner's own plan is to
   "spend money on building the deck" because "+chips and +mult alone do not reach the blind targets" by Ante 8
   (`notes/design_ideas.md:58-63`). Deck-gated jokers (Steel, Glass, Lucky Cat, Stone) cannot appear while the deck
   holds no enhancements (`design_ideas.md:54-57`). Deck building has not been tested on the current baseline. The
   only test, C3 v1 (shop C plus Arcana packs valued by C's before/after deck test), ran on the retired 42404f6 engine
   with a much weaker agent (about 11 blinds). It gave no measured difference, +0.18 ± 0.27, with 0.73 enhanced cards
   at game end (README row 61, entry 38).
   shop15's Planet rule (PAO) had low exposure (39 / 81 / 58 of 300 games) and no measured reading (README row 77).

3. **The records cannot yet tell "not offered" from "declined" for these classes.** No Round 29 Stage B job ran with
   the offer log (`trackS.md` section 2: "Games with any offer-menu row: 0 of 3,000"). The five Round 30 manifests in
   `archive/round30/` all say `"offer_log": false`. Round 31 sent offer collection to this pass instead
   (`round31_plan.md:350-352`). No stream records the deck, hand
   levels or consumables. Round 30's Planet candidate S1 failed only because the offer menu was missing.

So the pass is still needed, but most of its value lies in the non-joker offers, the cash at each decision and the
deck state, not in joker offers before the last bosses.

**Objections, marked for reconciliation:**
- **O1 (blocking).** The pass must not centre on joker offers before the Ante 7-8 Bosses. Records already rank that
  lever low (item 1 above). It must cover every offer class in the Ante 2-7 shops.
- **O2 (blocking).** The light offer log is not enough on its own. Its rows carry keys, costs, sort_ids, editions and
  the action that led there, but no cash, board, deck or hand levels. It fires only at `phase == "shop"` over three
  shelf areas, so pack contents are missing (`rust_scripted_shop.py:1560-1580`, `:1898`). The reviewed build must
  add the fields in section 3.
- **O3 (blocking).** The log must pass an on/off identity check on the LHF/RR route before its records are used
  (section 4). It has never been checked there.
- **O4 (not blocking).** Sample size: I propose half the spent block first (1,500 games), extending only on a stated
  condition. A full 3,000-game pass is also acceptable.

## 2. Hypothesis and questions

**Hypothesis.** The baseline loses late bosses because its build stops growing once the five joker slots are full.
The money above the $25 floor goes mostly to rerolls for one-joker trades, whose headroom shrinks every ante. Affordable
non-joker investments that compound (Planets for the main hand, enhancement Tarots, Arcana, Standard and Celestial
packs) are on offer in the Ante 2-6 shops, and the agent declines them. If the pass confirms this, a scripted
deck-building or hand-level rule is the next lever (later a teacher). If it does not, because such offers are rare or
unaffordable before RR spends the money, the lever is the economy or the order in which money is spent, and the
buying rules are ruled out. In either case, the next shop lever is chosen on measured exposure and a same-state
effect, not on a story.

**Terms.** *r* is R's relative gain in its one-hand score after a trade (0.15 means 15% higher). *AUC* is the
chance that an estimator ranks a random cleared board above a random lost one (0.5 is a coin toss, 1.0 is perfect).
*f_save* is the expected rise in the chance of clearing a blind when the lever acts. *E_max* is the forecast win
gain if f_save were 1, so it is an upper bound used to rule levers out cheaply.

**Which cells, and why.** A save converts to a win only if the game then passes every later blind. The table below
gives, for each late cell, the losses, P(win | that blind cleared) from the funnel, and the product. The product is
an upper bound, because rescued games are weaker than average and Round 31's 9 saves gave 0 wins (recomputed,
`a3.py`, `a8.py`):

| Losing cell | Losses | P(win after clearing it) | Single-cell headroom (wins of 3,000) |
|---|---:|---:|---:|
| Ante 5 Boss | 475 | 0.056 | 26.5 |
| Ante 6 Big | 273 | 0.066 | 18.1 |
| Ante 6 Boss | 606 | 0.107 | 64.8 |
| Ante 7 Big | 241 | 0.149 | 35.8 |
| Ante 7 Boss | 323 | 0.274 | 88.6 |
| Ante 8 Boss | 236 | 1.000 | 236.0 |

More games end at the Ante 5-6 Bosses (1,081) than in Antes 7-8 (877). Even so, the total single-cell headroom of
the Ante 7-8 cells in the table is about 360 wins, against 109 for the Ante 5-6 cells (Ante 6 Big included). Per
save, an Ante 8 Boss save is worth about 9 times an Ante 6 Boss save. A build lever does not act on one cell, though.
It raises the pass rate at every later blind, and the effects multiply. The conditional pass rates are 0.80 (Ante 5
Boss), 0.85 (Ante 6 Big), 0.62 (Ante 6 Boss), 0.75 (Ante 7 Big), 0.54 (Ante 7 Boss) and 0.31 (Ante 8 Boss) (`a3.py`).
So the pass records **every shop decision in Antes 2-7, where the build forms**, and reads outcomes at the Ante 5-8
Boss and Big cells, weighted by the conversion column. Ante 8 shops are recorded too, because they cost almost
nothing extra.

**The questions, each with the decision it feeds.** "Qualifying" means: the offer is on display, its price leaves at
least $25 after buying (the interest floor RR already keeps), and the agent did not take it during that visit.
"Declined by the network" and "declined by a rule" are told apart by the log's `after` field and the event `rule`
field. A shelf the network rerolled away (`after` = Reroll with an empty rule) counts as a network decline. A shelf
that RR rerolled away (`after` = Reroll:RR) counts as a rule decline.

- **Q1. Hand levels.** In how many games was a Planet for the game's main hand type, or a Celestial pack, a
  qualifying offer at an Ante 2-6 shop, by copy and by later outcome cell? How often did the network decline it, and
  how often did RR spend the money first? *Feeds:* a hand-level rule (buy and use the main-hand Planet; open Celestial
  packs) before RR's rerolls. *Rules it out:* if E_max (section 6) is below the floor, or the exposure is below 15%
  of games that lose at an Ante 5-8 cell in any copy.
- **Q2. Deck building.** The same for enhancement and deck-shaping Tarots (The Chariot, Empress, Hierophant, Lovers,
  Justice, Devil, Tower, Magician, Strength, Death, Hanged Man) and for Arcana, Standard and Spectral packs, with the
  pack contents when one was opened. *Feeds:* the owner's deck-plan rule (for example a Steel plan through The
  Chariot), sized by how often the first enhancement is reachable by Ante 4. *Rules it out:* the same test as Q1.
- **Q3. Money order.** At each Ante 3-7 visit: the cash on entry, the cash when the first qualifying non-joker offer
  appeared, and the cash RR spent afterwards in the same visit. *Feeds:* a "spend before RR rerolls" ordering change,
  or an economy lever (money earlier) if qualifying offers appear mostly when cash is below the floor. *Rules it out:*
  Track S already found the same median entry money in losses and clears at the Ante 7 Big ($28 against $29,
  `trackS.md` section 1). If cash at the qualifying offers looks the same, the economy lever is out.
- **Q4. Shelves R never saw.** Joker offers on shelves the network rerolled past before the exit, which R's exit
  check never scored. Count them, and score a capped sample in Phase 2. *Feeds:* moving R's check to every network
  reroll. *Rules it out:* fewer than 5% of sampled shelves hold a pair R would pass.
- **Q5. State at the losing cells (association only).** Enhanced cards in the deck, hand levels and xMult jokers at
  entry to each Ante 5-8 Boss and Big, losses against clears within the same cell. *Feeds:* the choice of the Phase 2
  sample. It proves nothing causal on its own (`trackS.md` section 3, "A cause").
- **Q6. Reachability (zero cost, Phase 0).** The network never redeemed a voucher or skipped a blind in 3,000 games
  (recomputed: 0 voucher events in `a2.py`; every game entered the Ante 1 Small and Big, `a3.py`). Sol's Round 30
  r2 note says RedeemVoucher is reachable on this route (`advisor/round30_lever_sol_r2.md`, second bullet), and
  shop19's AOV rule redeemed vouchers on it (README row 81). Whether SkipBlind is masked has not been
  checked. *Feeds:* a P1 note (`external/taggarttufte_audit.md` section 5). A blind-skip-for-tags lever is listed as
  an alternative only if SkipBlind turns out to be reachable.

## 3. Scope

- **Deals.** Spent only: 980000-980999, the Round 29 world. Phase 1 plays **980000-980499 on all three copies (1,500
  games)**. It extends to 980500-980999 only if a class's Phase 1 exposure lands within ±30% of its floor, because a
  borderline count is where a doubled sample changes the ranking. No fresh deal and no reserved block is used.
- **Copies and arm.** The three shop13c finals on obs v2, greedy, arm **LHF2RR78AOa4** (the reference). AO stays on.
  Nothing new acts: the pass only observes. The pinned code admits LHF only on the Round 29-31 routes, so the build
  adds a Round 32 replay admission of its own (brief, "Hard constraints").
- **Games.** All games in the deal range, not only losses. Clears and wins are needed as the denominator, as Track S
  did.
- **Shops.** Every shop and pack decision in Antes 1-8. The analysis reads Antes 2-7.
- **What is recorded per shop or pack decision** (light log plus additions, built and reviewed):
  - offers: area, slot, key, set, cost, sort_id, edition (as now), plus **pack contents** at pack-phase decisions;
  - the action that led there and the action taken, with its rule (as now: `after` and the bought rows);
  - **cash**, the spendable amount, and the interest cap at the decision;
  - **the board**: joker keys, editions and order, read from the snapshot;
  - **the deck summary**: card count, and counts by enhancement, edition and seal;
  - **hand levels** for the 12 hand types, and **consumables held**;
  - **every pair R scored** at an exit (sell key, buy key, mean_old, mean_new, r, lb), which R already computes and
    now discards (`trackS.md` section 1, last paragraph).
  The code already reads `deck`, `hand_levels`, `pack_cards`, `jokers` and `dollars` from the snapshot's `raw`
  (grep of `rust_scripted_shop.py` and `replacement_rule.py`). The build must confirm where consumables live. These
  are reads only: no new game call and no valuation during play. The hook must also fire in the pack phase, because
  today it fires only at `phase == "shop"`.
- **Phase 0 (no games, Linux, before the build is frozen).** Run the joins that existing records allow (cash flow,
  reroll spend, R per-exit headroom, hand types, Planet and Tarot use), the Q6 mask check, and the Q5 board half.
  Freeze the class definitions and floors in the pre-registration before Phase 1's data exist.
- **Phase 2 (capped, after Phase 1).** A same-state estimate for the classes that pass Phase 1's floor. Use Round 24's
  clear-the-target estimator: the engine plays the next blind from the cloned shop state under a fixed public policy.
  It ranked observed boards at AUC 0.975 (`round24/results/results.md`). Apply each qualifying purchase on the clone
  and compare it with no purchase. Planets need only "buy and use". Tarots need a target rule. The shop C code has a
  before/after deck valuation (`_deck_valuation`, `arcana_estimate`, `rust_scripted_shop.py:1495-1535`) to adapt or
  replace. Round 24 scored joker trades only, so this is new estimator code either way. Score each state at two
  horizons, the next boss and the following ante's boss, because deck and level investments pay off over several
  antes and a next-blind horizon undervalues them. Round 24 validated only the next blind. Before the second horizon
  is used, check its AUC against the recorded outcomes of the observed boards, with the same 0.70 bar Round 24 used. Sample at most 600 qualifying states before losing Ante
  5-8 cells and 600 matched states before clears, stratified by copy.

## 4. Identity check and stop rules

**Has the offer log ever passed an on/off check on the Rust engine?** Not a full one, and never on this route. Two
different paths were checked, both on network-only routes. (a) shop04's offers check ran the heavier *shadow* path
(`offers=`, shop C valuing every offer) on the shop03 finals. It matched 900 of 900 games to the recorded arm-A rows
and traced 30 games identical with logging on and off (`shop04/preregistration.md:206-208`). (b) The *light* log
(`offer_log=`) was checked once: shop05's acceptance replayed 900 shop04c games with it on, IDENTICAL to the recorded
games on every compared stream, without a per-step state-hash trace (`shop05/preregistration.md:278-283`). **Neither
path has run on the LHF, R, RR or RR78 route.** Every Round 29 Stage B job ran with `offer_log` False (`trackS.md` section 2). Round 31 required the
check before any fresh use and did not reach it (`round31/lever_decision.md:55`, `round31_plan.md:350-352`).

**The check (before any Phase 1 record is read):**
1. **Archive replay.** Every Phase 1 game must equal its archived Round 29 world record on every stream: `row`
   (except `seconds`), events, blinds, hands, lh_log, rr_log including `hash_before` and `hash_after`, ao_log,
   lhf_exec and game_end. Played pairs compare with the treatment record. `control_fill` pairs compare with the
   control record (`data/round29_lhf_980000/README.md`, "Zero fill"). There, LHF should never fire, and Round 29's 84
   skip checks were identical end to end. Round 31's F6 shows the current head reproduces these records: 467 of 467
   (`round31/facts/stageF.md` F6).
2. **On/off at the build head, on Linux.** 30 hash-chosen games played twice, log on and log off, with `trace=`
   recording the engine state hash at every step. Every per-step hash and every stream must be equal.
3. **Coverage.** Every shop decision with a non-empty shelf has offer rows. Every pack decision has content rows. The
   bought rows match the BuyCard events one to one.

**Stop rules:**
- S1: any identity mismatch in check 1 or 2 stops the pass. Turn the log off, find the cause, and do not read any
  record.
- S2: any coverage failure in check 3 stops the analysis of that field until it is fixed.
- S3: cost. Pause and reprice if active Mac time passes 1.5 times the forecast (5.7 h for Phase 1, 9 h for Phase 2).
- S4: the Phase 1 to Phase 2 gate. A class goes to Phase 2 only if it reaches its exposure floor in all three copies
  and its E_max (section 6) clears 0.363 points. If no class passes, the pass closes after Phase 1 with "nothing to
  act on" and the records published.
- S5: Phase 2's estimator extension must leave the live game and every random number generator unchanged around each
  estimate (the `isolation_state` assert pattern, `rust_scripted_shop.py:1673`). Any assert stops Phase 2.
- The Mac power rule applies: on battery, pause, or ask the owner with the 5-minute timer.

## 5. Cost

| Item | Machine | Estimate | Basis |
|---|---|---|---|
| Phase 0 joins and mask check | Linux, 1-2 cores | about 1 h | `/tmp/round32_lever_opus/` loads the 3,000 games in under a minute |
| Build, tests, review | both | 1-2 days of thread time | logging only; LHF admission; Phase 2 estimator later |
| Identity check 2 (30 games on and off) | Linux | about 1 h | 60 games x 103 Mac-seconds x about 2.7 (Round 24: 56.4 s per exit on Linux against 19-22 s on the Mac) over 8 workers |
| Phase 1, 1,500 games | Mac, W=12 | **3.8 active h** (7.7 h for all 3,000) | recomputed from the archived worker-seconds of these exact games, mean 103.0 s, x 1.08 (`a6.py`) |
| Phase 2, up to 1,200 states x (about 3 options + the no-purchase baseline) x 2 horizons | Mac, W=12 | about 4-6 h; first measured on 20 states | Round 24: 19-22 s per scored exit on a Mac core, 32.6 s pooled (`round24/results/results.md`) |
| Disk | both | raw about 60-80 KB per game (offers about 300 rows per game plus snapshots), so about 0.1 GB raw and 20-30 MB compressed for 1,500 games | shop05: 159-174 offer rows per game on a lighter route (`shop05/preregistration.md:282`); this route has about 46 shop events per game (`a6.py`). Measure it in the smoke. |

Round 31's 136.6 s per game was measured on its trigger games, which run longer than average. The 103 s mean of the
whole world is the right base here. Total: about 10 active Mac hours (Phase 1 at 1,500 games plus Phase 2), about
14 with the extension to 3,000 games, and no fresh deals.

## 6. What comes after

**The next lever council** gets a ranked table: one row per offer class (Q1-Q4), with exposure by copy and cell, the
Phase 2 same-state effect, E_max, and the forecast. It picks at most one lever for a pilot. The pilot uses spent deals
with exact pairs, as Round 31 did. A fresh test follows only on the pilot's go gates.

**The threshold for a plan.** Use the floor Round 30 already froze (`trackS.md` section 4): E >= max(0.3, 100 x 2.8 x
0.041 / sqrt(1000)) = **0.363 win-rate points** on a 1,000-deal fresh test. Compute E as the sum over losing cells c
of (qualifying games before c / 3,000) x f_save(c) x conversion(c). f_save(c) is Phase 2's mean rise in the
estimated clear chance over the sampled qualifying states before cell c (not the share of states that rise by 0.10,
which would overstate it). Use half the conversion column
in section 2 until a pilot measures it, because Round 31's saves converted to no wins. In addition:
- the class must recur in all three copies;
- it must not need dropping AO, a reward term or hidden information;
- its pilot must fit 8 active Mac hours, and its fresh test 16 hours, as in Round 31;
- the fresh test takes **983000-985999** (released unplayed by Round 30, and avoided by shop26 Stage C). The guard in
  `rust_scripted_shop.py` must be lifted for exactly that range in the lever's own reviewed build.

A rough check that a lever can clear the floor: a deck or level rule that lifted every late cell's pass rate by 3
points would multiply wins by about 1.36. That is (1+0.03/0.80) x (1+0.03/0.85) x (1+0.03/0.62) x (1+0.03/0.75) x
(1+0.03/0.54) x (1+0.03/0.31), or about +1.3 points from a 3.5% base. A single-cell save rule at the Ante 5-6 Bosses
cannot reach the floor unless its f_save is large: a 10% save rate on all 1,081 Ante 5-6 Boss losses yields at most
about 9 wins of 3,000, or +0.3 points.

## 7. Alternatives, ranked

1. **The rescoped records pass (recommended).** About 8 Mac hours, no fresh deals. It answers the one question no
   earlier round could: whether compounding non-joker investments were on offer and affordable.
2. **The pass as first proposed (joker offers before the Ante 7-8 Bosses).** It costs about the same and adds little.
   R's exit data, Round 24, shop04 and Track S S2 already bound one-joker headroom (section 1).
3. **A scripted deck-building pilot now (the owner's Steel plan), without the facts.** It has a plausible mechanism
   but no exposure basis. Round 30's DC showed that money taken out of the middle antes can cost blinds (entry 70,
   harm rule S2). shop06 showed that breaking the network's own sell-then-buy hurts (-0.29). Run it after this pass.
4. **A training lever (a shop teacher or distillation of R/RR).** shop19 measured a copy-mean spread of 0.144 blinds.
   A +0.15 effect then needs 15 copies per arm (README row 81), which is out of budget until a lever is known to be
   worth teaching. This pass would supply the labels for such a teacher.
5. **More hand play (LD variants, a deeper LH).** Round 31 closed this family: 154 tries at the Ante 8 Boss and no
   save (`advisor/round31_verdict_opus_r1.md`).
6. **Blind skipping for tags.** Never used in 3,000 games. It is unknown whether it is reachable. Check in Phase 0 at
   no cost, and act only if it is reachable.
7. **AO2 into the baseline.** shop26 Stage C owns that test. Out of scope.

## 8. Open risks

- **The estimator's horizon.** Even the two-horizon estimate undervalues investments that pay over three or more
  antes. A Phase 2 "no" for deck building is weaker evidence than a "no" for Planets. The pre-registration should say
  so before the data exist.
- **The network's reaction.** A scripted buy changes what the network does next (shop06: -0.29 from breaking a
  sell-then-buy). Same-state estimates hold the policy fixed for one blind and cannot see this. The pilot must.
- **Survivorship.** Every winner-against-loser contrast in the records (cash, spend, board) is an association between
  selected groups. Phase 0 compares within cells only.
- **Code risk.** The pass adds snapshot reads and an LHF admission to the reviewed route, and Phase 2 adds new
  estimator code. Identity checks 1-2 and S5 are the guards.
- **Mac contention** with shop26 Stage C. Claim Mac time in the campaign log before launch.
- **R's caveats** in section 1 (neutral blind, best pair only, excluded classes). The per-pair logging in section 3
  removes the second one.

VERDICT: AGREE, with the shop-records facts pass rescoped as above (objections O1-O3 blocking, O4 not): spent deals 980000-980499 x 3 copies on LHF2RR78AOa4, every shop and pack decision in Antes 1-8 logged with cash, board, deck summary, hand levels and every R pair, archive and on/off identity checks first, then a capped two-horizon same-state estimate for the offer classes that clear the 0.363-point floor.
RECOMMENDATION: Make Round 32 a spent-deal shop-records facts pass that measures how often hand-level and deck-building offers (Planets, enhancement Tarots, Celestial, Arcana and Standard packs) were affordable and declined in the Ante 2-7 shops, and what each would have added to the next bosses' clear chance, so the next lever council can rank a build lever against the 0.363-point floor.
