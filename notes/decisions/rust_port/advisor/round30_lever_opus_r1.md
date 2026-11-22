# Round 30 choice of lever: Opus seat, council round 1 (Opus 5.5, high)

Written 23 Nov 2026 for the brief `notes/decisions/rust_port/round30/lever_brief.md` (sha256 5eca343d...). Read-only:
no games, no training, no code edits. Every number marked **(recomputed)** comes from my own pass over the 40 raw
Stage B outs in `/home/lostcase/personal_projects/balatro_rl/archive/round29/out/B??_{control,treatment}/ckpt/*.jsonl.gz`
(3,000 control games LH2RR78AOa4 and 1,282 treatment games LHF2RR78AOa4, deals 980000-980999), or over the committed
`blinds.csv.gz` / `runs.csv` rows named beside it. Numbers marked **(file)** are taken from the file named. The scratch
scripts are `/tmp/round30_lever_opus/a1.py`-`a12.py` (one core, nice 19; scratch only, not part of the record). My
recomputed control totals match entry 68 exactly: losses by ante 231 / 615 / 936 / 580 / 230, 104 wins, 334 games
reaching Ante 8, Acorn + Vessel + Heart = 59 + 52 + 46 = 157 Ante 8 losses.

## Recommendation

**Round 30 = DC, a scripted boss-reroll rule:** buy the Director's Cut voucher when the shop offers it and the agent can
pay, then use its reroll ($10, once per ante) at blind select when the coming boss is on a short list of deadly bosses,
frozen before any fresh game. The list: The Wall, The Needle and The Water at Antes 5-7, and Violet Vessel, Amber Acorn
and Crimson Heart at Ante 8. Arm `LHF2RR78DCAOa4` against `LHF2RR78AOa4`. Everything else stays as it is: the three
shop13c finals, obs v2, greedy, LH v2 + LHF, R / RR / RR78 and AO version 1.

Why this lever, in plain terms. The boss of each ante is fixed by the deal and does not depend on how the agent plays.
Round 29 checked the boss list against all 6,239 control boss fights, and they agreed (file:
`round29/stageB/secondaries.md:48`). So the boss is in effect a random draw, and comparing win rates by boss measures
what the boss itself costs this agent. That cost is very large. Among games that reach the Ante 8 Boss, the agent wins
67% against Verdant Leaf and 64% against Cerulean Bell, but 26% against Crimson Heart, 17% against Amber Acorn and 5.5%
against Violet Vessel. The real game sells a way to avoid a boss: Director's Cut. The engine implements it, but our
wrapper drops the action, so the agents have never used it. No council and no experiment has proposed it (prior-art
check under "Open risks"). On the records, a reroll at the Ante 8 Boss is worth about 1.4-1.8 points of win rate if
every game owned the voucher. With the voucher's real availability (about a third of games), I forecast **+0.5 points
of win rate (range +0.3 to +0.8)**. That is about the size of RR78's descriptive win gain (66 against 51 wins in
1,800 games on 966000-966599, +0.8 points; panel 28 against 22 of 900, +0.7; README row "Round 27"), which came with
only +0.049 blinds. It is far above LHF's +0.03 [-0.22, +0.29]. RR78 is the precedent for judging a late lever on wins
rather than blinds. DC is also a reasonable answer to "a boss-aware check at Ante 8", made by avoiding the boss rather
than fighting it.

**What differs from the earlier negatives.**
- **shop22 (RB):** RB scored joker trades against the coming boss with a one-hand score, and that score cannot see The
  Wall, The Needle or The Water. DC acts on exactly those bosses and uses no scorer.
- **Round 24:** it looked for useful trades among the offers already in the shop and found few. DC makes no trade.
- **Round 28 (B1):** B1 spent last-shop cash on more rerolls and trades and changed 3 boss outcomes. DC spends $10 on
  the boss draw itself, at every ante from 5 to 8.
- **AOV (shop19):** AOV redeemed a package of 16 scoring and economy vouchers, with Director's Cut excluded because it
  had no action, and read null. DC redeems one voucher, for its one action.

What it is not: a path to 50%. The 50% bar needs much stronger boards (see "deck strength" below), and that is the
learning lane's job (shop26 Stage C, then training with the scripted stack on). DC is the cheapest large win gain the
records show, and every later evaluation keeps it.

## Hypothesis and scope

**Hypothesis.** With the Director's Cut reroll used against deadly bosses, the fixed shop13c finals under LHF2RR78AOa4
win more often, because (a) at Ante 8 a reroll replaces Vessel, Acorn or Heart (wins 6-26%) with a random other
showdown boss (expected about 40%), and (b) at Antes 5-7 it replaces The Wall, The Needle or The Water (lost 33-93%)
with an average boss (lost 20-50%). Blinds change very little (estimate below): this lever is judged on wins.

**Scope.** A test-time scripted rule (no training, never a reward term) on the three pinned copies, Red Deck, White
Stake, jackdaw 0.2.3 on the Mac. Public information only: the shop's voucher, the boss the blind-select screen shows,
the agent's cash, and the frozen list. The rule never reads the no-play voucher or boss lists (those serve only the
experiment's design).

**The "deck strength at Antes 7-8 limits wins" hypothesis, tested against the records (recomputed).**

Evidence for it:
- The best single hand at each Big Blind (no boss effect), as a share of the target, falls steadily: median 1.25 at
  Ante 3, 0.90 at Ante 4, 0.61 at 5, 0.46 at 6, 0.39 at 7, and 0.45 at 8 among survivors (`a4.py`). Scoring falls
  behind the target from Ante 4 on.
- Big Blind deaths, which have no boss effect, number 99 / 264 / 209 / 31 at Antes 5-8: 603 of 3,000 games (20%).
- Most losses are close. The median share of the target scored in a lost fight is 0.69-0.82 at Antes 5-7 (`a2.py`).
- Win rate is very sensitive to broad scoring power. This is a **model**, not a measurement. I applied a uniform
  multiplier m to every blind's chips and flipped the lost fights it would clear (`a7.py`, `a8.py`). For m = 1.10
  (10% more score everywhere), the hazard model gives +2.55 points. The hazard model multiplies, blind by blind, the
  measured chance of surviving that blind, so it treats a flipped game as average from then on (optimistic). The
  pessimistic bound counts only the first flip, continues it at the win rate of *narrow* winners of that blind
  (hands_left = 0), and gives +1.07. For m = 1.05: +1.15 vs +0.51. So any lever worth about 10% of scoring
  across Antes 5-8 would be worth +1 to +2.5 points. No scripted rule found so far comes close (PAO, XAO, FAO, OH, RB,
  B1 and AOV were null or stopped).
- LHF's saved games that reached Ante 8 won 6 of 44 (14%), against 31% for control games that got there (file: entry
  68). That fits weak decks.

Evidence that qualifies it:
- **At Ante 8 the boss, which the deal fixes independently of the deck, explains much of the outcome.** Ante 8 Boss
  win rates (recomputed, control): Leaf 38/57 (67%), Bell 35/55 (64%), Heart 16/62 (26%), Acorn 12/71 (17%), Vessel
  3/55 (5.5%). Leaf and Bell supply 73 of the 104 wins but only 112 of the 300 Ante 8 Boss fights.
- Acorn and Heart have the same 100,000 target as Leaf and Bell. Hands of the same type in the same game score, against
  that game's Ante 8 Big Blind: Acorn 0.45, Heart 0.60, Leaf 0.98, Bell 1.00, Vessel 1.05 (medians, `a3.py`). The
  previous Opus note found 0.47 / 0.42 on Round 27 and shop25 (file: `next_after_round27_opus_r1.md:58`). Acorn and
  Heart beat these boards through board fragility (the joker order is shuffled; one joker is disabled per hand), not a
  higher target. Vessel is pure strength: it needs three times the target.
- At Antes 5-7 the boss spread is just as wide. The Wall is lost 57% / 83% / 93% at Antes 5 / 6 / 7 and The Needle 49%
  / 89% / 81%, against ante averages of 21% / 42% / 50% (`a9.py`).

**Reading.** "Deck strength limits wins" holds in the broad sense: boards fall behind the targets from Ante 4, and
that gap is what the 50% bar has to close. But at the margin, the largest *cheap* factor in the records is the boss
draw. It is random, its effect is huge, and the game sells a way to avoid it. The evidence that would settle deck
strength as *the* limit is counterfactual board scoring on recorded states: the best affordable offer, Planets for the
main hand, enhancements, fed into the fight outcomes. Round 24 tried part of that and found little to act on among
existing offers. That belongs to a facts pass for the learning lane, not to Round 30.

## Forecast and exposure

**Ante 8 part (the clean part).** The Ante 8 Boss ends the game either way, so a saved fight is a won game. A reroll at
Ante 8 picks uniformly among the four showdown bosses not yet used (engine, read: `jackdaw-core/src/select.rs:162-201`,
`get_new_boss`: least-used showdown bosses, the current one now counted as used). Gain per fight = loss rate of the
current boss minus the mean loss rate of the others. If every game owned Director's Cut and rerolled Vessel, Acorn
and Heart:
- in-sample, Round 29 control: 43.1 wins per 3,000 = **1.44 points** (`a9.py`);
- held out, list fixed from Round 29 and rates from other blocks (`a10.py`): Round 27 LH2RRAOa4 on 966000-966599,
  25.7 per 1,800 = **1.43 points**; the panel row LHF2RR78AOa4, 16.0 per 900 = **1.78 points**. The panel row
  LH2RR78AOa4 gives 17.9 per 900, but it shares deals with the LHF row, so it is not independent.

**Antes 5-7 part (less clean).** A saved fight lets the game continue, and that game may still die later. If every
game owned the voucher and rerolled Wall, Needle and Water, the held-out Round 27 rates save 37.0 / 34.7 / 21.8 fights
per 1,800 at Antes 5 / 6 / 7 (`a10.py`). Their value in wins depends on the continuation:
- pessimistic, at the win rate of narrow winners of that boss blind (2.3% / 4.4% / 16.3%, `a8.py`): about **0.33
  points**;
- optimistic, at the average win rate after beating that ante's boss (4.7% / 8.8% / 24.6%): about **0.56 points**.

A game that avoids a deadly boss is an ordinary deck facing an ordinary boss, not a deck that nearly lost, so the truth
is probably nearer the optimistic end. I still use the range.

**Availability (exposure).** Each ante's shop shows one voucher. In shop19's records Director's Cut was 341 of 5,412
voucher offers at Ante 4+ visits, 6.3%, about 1 in 16 (file: `rust_port/shop19/facts/out/money.txt:65`; all 16 base
vouchers appear). Cash is not the obstacle from Ante 3 on. The share of shop visits with at least $10 at entry is 22%
at Ante 1, 77% at Ante 2 and 96-99% at Antes 3-8. The share with at least $35 (the $10 price above the $25 floor) is
77-89% at Antes 4-8 (recomputed, `a12.py`, `visits[].dollars_in`). With one draw per ante and a buy from Ante 2:
P(owned by the Ante 8 Boss) is about 35%, by Ante 7 about 28%, by Ante 6 about 23%, and by Ante 5 about 17%. **This is
an estimate (independent draws, 1 in 16), not a measurement.** No Round 29 record holds the offer stream. Measuring it
is fact F1 below.

**Win forecast.** Ante 8: 0.35 x 1.43-1.78 = +0.50 to +0.62. Antes 5-7: about 0.2-0.28 x 0.33-0.56 = +0.07 to +0.16.
Gross about **+0.57 to +0.78 points**. Costs to subtract:
- the $10 price and $10 per reroll (below the floor this loses interest and RR78 trades);
- an input the network has never seen set: the owned-voucher channel `global[90:122]`. AOV carried the same caveat and
  read null, not harm (README row shop19, AOV 14.40 / 14.34 / 14.39 vs AO 14.52 / 14.25 / 14.39);
- rerolls that land on another deadly boss (already inside the "others" average).

**Central forecast +0.5 points (range +0.3 to +0.8), about +4-5 wins per 900 panel games (28 -> about 32).** For
scale: Round 29's +0.153 blinds came with +0.03 [-0.22, +0.29] points; Round 27's +0.049 blinds came with a
descriptive +0.7 to +0.8 points (README row "Round 27").

**Blinds forecast: tiny.** An Ante 8 save is worth one blind and an Antes 5-7 save about three. That gives about +0.03
to +0.05 blinds per game. **Blinds cannot be the primary for this lever.** It is the reverse of LHF, which gained
blinds and not wins.

**Exposure, by stage:**
- games that buy the voucher: about 35% (estimate, F1);
- games that use a reroll (owner, reaching a deadly boss alive): about 0.35 x 188/300 x 10% at Ante 8 (2.2% of all
  games), plus about 0.2 x (13-16% of fights) x reach rates at Antes 5-7 (about 4-5% of all games), so **about 6-7% of
  games**;
- deals where the arms can differ at all: about 35-40% (DC offered at an affordable visit).

## Measure and cost

**Primary.** The win difference DC minus control, paired by deal: for each deal, the mean over the three copies of
(win_treatment - win_control), then the mean over deals, with a 95% deal-level interval, as Round 29 did. **Declared
secondaries (descriptive):** Ante 8 Boss win rate by arm and by boss; rerolls by ante and boss, before and after;
voucher buys by ante; blinds P with its interval, used as a harm bound; cash at shop entry and RR78 trades by ante; and
seconds per game.

**Why wins are expensive here.** "Win discordance" is the share of paired games where exactly one of the two arms
wins; it sets the noise of a paired win comparison. A treatment game diverges at the voucher purchase (money changes
the shop), not at the boss. About 35% of games diverge that way, but only 6-7% ever use a reroll, so most of the
divergence is noise around the effect. Win discordance in treated deals is therefore near the level of an independent
replay. As a reference level I measured the cross-copy, same-deal win discordance in the control: 152 of 3,000 copy
pairs, 5.1% (`a12.py`), against 15 of 3,000 (0.5%) in Round 29. A treatment arm with a higher win rate can exceed it.
Taking 5.1% in every played treated game, the per-deal variance of the copy mean is about 0.051/3. Then:
- **Effect within the played set +1.4 points** (population +0.5 at a 35% share): **about 680 screened deals** for 80%
  power at two-sided 5%, i.e. 4,080 games (about 1,950 fresh deals scanned without play). At Round 29's measured rate
  (4,282 games in about 14 h of play on the Mac at 12 workers, about 11.8 s per game wall; file: entry 68 "Costs"),
  that is **about 13-14 Mac hours**.
- With full controls on every deal instead (no proven screen; Round 29 style): about 1,950 deals x 3 control +
  2,040 treatment = 7,900 games, **about 26 Mac hours**.
- **Effect within the played set +0.9 points** (population +0.3): about 1,800 screened deals, 10,800 games, **about
  35 Mac hours** with the screen. That is beyond a sensible block. **Flag:** at the low end of the forecast the win
  effect sits at the edge of a feasible block. The fallback judgement is mechanism-level: the Ante 8 Boss win rate by
  arm among games that reach it (a near-randomized comparison, because the boss is fixed by the deal), the reroll
  counts, and blinds as a harm bound.

Positive correlation between the copies' differences within a deal would raise these numbers. Stage A on spent deals
should measure the real discordance first. The panel row afterwards adds about 2.6 Mac hours (file: entry 68).

A question for the plan council, not part of my recommendation: a third, buy-only arm (it buys Director's Cut and never
rerolls) would separate the purchase's noise and cost from the reroll's effect. It is a second contrast against the
named baseline, so it needs the council's explicit consent under "one change from the named baseline".

**Build cost (to count in the plan).**
1. A scripted step at `blind_select` (no rule acts there today; file: `round29/facts/engine_facts.md:240-247`), calling
   the engine's RerollBoss, which the wrapper drops (type 21; file: `engine_facts.md:234-236`,
   `shop19/build/voucher_checks.md:52,89`).
2. Voucher purchase: `scripts/voucher_rule.py` already redeems as a scripted step for AOV; Director's Cut is on its
   EXCLUDED list (file: `engine_facts.md:246`).
3. Its own LHF admission (the pinned code admits LHF only on the Round 29 routes).
4. AO stays (never drop); AO2 stays out.
5. The usual sparse-treatment checker, receipts and the AO check.

## Facts and stop rules before a plan

No games unless marked.
- **F1. The no-play voucher list (blocking).** In the engine, each ante's voucher is drawn from the voucher pool by
  `pick_from_current_pool` (read, `jackdaw-core/src/pools.rs:283-286`). If no voucher is redeemed and no blind is
  skipped (Voucher Tag), the sequence should depend only on the deal, like the boss list. Build it the way
  `scripts/boss_list.py` was built (engine method plus replica), and check it against any recorded offers stream
  (shop19's `money_games` outs, or Round 28's offers stream). Report the share of deals where Director's Cut is offered
  at an Ante 2-8 visit, by first ante. **Stop: if under 20% of deals, the Ante 8 part falls below +0.3 points; stop
  and take the next alternative.**
- **F2. RerollBoss through our path (blocking).** It has never run in this project (audit P1:
  `external/taggarttufte_audit.md:175,260`). Check:
  - legal only with Director's Cut or Retcon and at least $10;
  - $10 debited; `boss_rerolled` set; once per ante;
  - the new boss drawn from the least-used set; the blind record and obs v2 show the new boss.
  Cite the Lua lines next to `select.rs:110-138`. A one-deal probe in the style of `engine_probe.out` Part 5, outside
  any verdict block. **Stop on any mismatch.**
- **F3. Freeze the deadly list** from spent records only: Round 29 Stage B control, both panel rows and Round 27. The
  held-out check above already replicates the direction on two other blocks. Write the per-ante gain table into the
  plan.
- **F4. Cash policy** (one choice, frozen): buy at the first offer with cash ≥ $10 from Ante 2, or keep the $25 floor
  (≥ $35). Reroll at the start of the ante (blind select before the Small Blind), or at the Big Blind select when the
  voucher was bought that ante. Facts: cash at visits, computed above.
- **F5. The screen or full controls.** Round 29's engine facts found no proof that the agents cannot skip a blind
  (SkipBlind is reachable), though 0 skips were measured in 2,425 games (file: `engine_facts.md:254-260`). The plan
  either proves the voucher screen or plays full controls (about 2x the Mac hours), with hash-sampled check pairs as in
  Round 29.
- **F6. Stage A pilot on spent deals (Mac, a few hours; needs F1 first).** For example the DC-offered deals of
  980000-980999, replayed with the rule. The Round 29 records hold no offers stream, so those deals can be listed only
  from F1's voucher list. Measure: buys, rerolls by ante, the boss mix after rerolls, win discordance, seconds per game. Size
  Stage B from it. **Stop:**
  - if the projected N for the population effect exceeds about 2,500 scanned deals with full controls (or 1,000
    screened deals);
  - if rerolls fire in fewer than about 30 games per copy in the pilot;
  - if early purchases visibly cost blinds before any reroll (Ante 2-4 blinds lower in DC games than in their controls
    by more than the pilot's noise).
- **F7. Loophole review before freeze.** See "Open risks". The council records its call, and the owner is told plainly
  what DC does before any fresh game.

## Relation to shop26 Stage C

- **No overlap in mechanism.** Stage C trains (copy jokers, reorder in training, a copier teacher) and plans the
  AO2-vs-AO test LHF2RR78AOa4 vs LHF2RR78AO2a4. DC is a test-time rule at blind select and in the voucher slot. It does
  not touch jokers, AO or training.
- **Shared pieces, built once.** Both need an LHF admission on new routes. The two threads should agree on one
  admission mechanism (named routes with their own receipts) rather than two. DC's arm keeps AO version 1. The AO2
  test's arm must not include DC, and DC's arm must not include AO2: one change each from LHF2RR78AOa4.
- **Mac time.** Stage C training is Mac-only (about 1.5-1.8 h per lane) and its evaluation is about 1.1-1.9 h per
  1,000 games per copy (file: shop26 `stageC_prereg.md` section 7). DC's Stage A plus Stage B is about 15-30 Mac
  hours. Use the `mac-claim` rows in the campaign log; neither thread starts a Mac job while the other's claim is open.
  DC's facts (F1-F3) need only Linux.
- **Deals.** DC needs its own unseen block, disjoint from:
  - Round 29's 980000-982499;
  - shop26's 971000-971999, 973000-973999, 934000-939999 and 925500-926999;
  - the AO2 test's proposed 944000-949999.
  Candidates to verify at freeze: 983000-986999 (the campaign log records a seed_offset scan of 980000-986999), or
  Round 28's unspent 977000-979999 through an amendment of its permission row.

## Alternatives ranked (by plausible win effect per Mac hour)

1. **DC boss reroll** (recommended). +0.5 points [+0.3, +0.8], exposure about 35-40% of deals, about 15-30 Mac hours.
2. **LHJ: LH plays the Amber Acorn fight from public information** (the joker set seen before the flip, the order
   sampled, judged across samples as LHF does).
   - Verified gap: LH v2 steps aside under gate J (`scripts/lookahead_hand_rule.py:269-276`). Recomputed: 16 LH
     decisions at Acorn against 227-296 at each other Ante 8 boss; 71 of 3,000 games meet Acorn and win 17%.
   - On boards with no xMult joker or polychrome, same-type hands keep 0.63 of their Big-Blind value, against 0.41-0.42
     with them (`a6.py`; 22 / 49 games, small). So part of the loss is play and most is the shuffle, which a hand
     player cannot undo (joker moves are masked in the blind).
   - Forecast +0.1 to +0.2 points, the same as the previous Opus estimate of +1.5-3 wins per 1,800 (file:
     `next_after_round27_opus_r1.md:66-68`). Measurable only with the Acorn boss screen (about 10 Mac hours for about
     300 Acorn fights).
   - It works well after DC or with it (DC removes about a third of Acorn fights). Not first.
3. **No-games facts passes on Linux, alongside DC, not instead of it.**
   - Audit P1, the reachability readout (it includes the Director's Cut / Retcon question).
   - Counterfactual board scoring on recorded Ante 6-8 states: where would 10% more score come from?
   They cost no Mac time and inform the learning lane. On their own they move no wins.
4. **A stronger deck by Ante 7 through a scripted shop or economy rule.** The right long-run target (the sensitivity
   model above), but no concrete rule has evidence behind it. PAO (Planets for the most-played hand) -0.023 ± 0.134
   and XAO / FAO / FSAO were null (README row shop15, line 77); OH -0.169; RB stopped on exposure; Round 24 found
   "little to act on"; B1 stopped (median boss-entry cash $27 -> $3, 3 outcomes changed); AOV null. Planets are used
   1.06 per game and Tarots 0.11 (recomputed). That gap is real, but PAO says a naive rule does not close it.
5. **A learning lever in Round 30.** No: shop26 Stage C is the learning lane with an approved plan. A second training
   round on the same copies and the same Mac would collide with it. Teacher rounds on three copies have not resolved
   effects of this size (shop12, shop18: README rows 74, 80).
6. **House refinement in LHF.** 13 same-state losses against 23 saves; recovering all 13 at about 3.5 blinds is about
   +0.015 blinds per game (file: entry 68) and about 0 wins.
7. **P5 (a faster LH) / P6 (LHF's sampling check).** Infrastructure and decision quality. Fold P6 into whichever plan
   rebuilds the LHF admission. P5 pays off when a plan needs many more games.

## Open risks

- **Is boss avoidance a loophole?** Director's Cut is a standard voucher in the real game, priced at $10 a roll, and a
  win still means beating a real Ante 8 showdown boss at its real target. The nearest precedent cuts the other way:
  AOV excluded Hieroglyph and Petroglyph because they "lower the ante: blinds beaten would rise without better play"
  (file: `shop19_plan.md:137-142`). DC does not inflate blinds. It raises wins by choosing an easier final fight,
  which human players do. I judge it honest, but it changes *which* boss the wins come from. The council should record
  that judgement, and the owner should hear it in plain words before any fresh game.
- **Exposure is an estimate until F1.** The 1-in-16 rate rests on shop19's offer counts (Ante 4+ visits). Antes 2-3
  are inferred.
- **The win effect may sit at the edge of a feasible block** (the "Measure and cost" flag). Stage A measures the real
  discordance before Stage B is sized.
- **The input shift.** A redeemed voucher sets an observation channel the network never saw set. AOV read null with
  the same caveat, but that was on another stack.
- **The engine path is new.** RerollBoss has never run through our wrapper and rules (F2).
- **The per-boss rates come from about 55-71 fights per Ante 8 boss.** The held-out blocks replicate the direction
  and size (Ante 8 always-owned gain 1.43-1.78 points), but the list should stay short and be frozen from spent data.
- **Prior-art check (done for this note).** I searched `notes/`, `README.md` and `site/lab_notebook.html` for Director's
  Cut, Retcon, RerollBoss and Boss Tag. The voucher appears only as excluded from AOV ("no action"), in the Round 29
  boss-list proof (as a harmless no-op), in the rust-port action-table notes (type 21 masked), and in audit P1. No
  council and no experiment has proposed using it.

## Reproduce (no games; stdlib Python, nice 19, one core)

- **Extraction.** For each line of `archive/round29/out/B??_control/ckpt/*.jsonl.gz` (3,000 games), keep the `row`
  fields seed, won, blinds and visits, and from each `blinds` row: ante, slot, blind_key, target, chips, outcome,
  entry_dollars, hands_left. From `hands`, keep the per-blind hand totals and types (joined on blind_no). Copy = the
  digit after `_s` in the file name.
- **Losses by ante, Ante 8 boss win rates, Wall / Needle / Water rates:** count `blinds` rows with slot Boss by (ante,
  blind_key) and outcome.
- **Same-type ratio:** for games with both an Ante 8 Big and Boss row, each Boss hand's total divided by the mean total
  of the same hand type at that game's Big Blind; median per boss. The xMult split uses `owner_habits_rule.XMULT` plus
  a few more xMult keys and polychrome editions on the Boss `entry_board`.
- **LH at Ante 8 bosses:** `lh_log` rows with ante 8 and the game's Ante 8 boss key.
- **Best-hand-to-target:** the maximum hand total at each Big Blind divided by its target, by ante.
- **Hazard model and pessimistic bound:** per blind_no, the reach count and the chips/target of lost fights. The hazard
  model is the product over blinds of (1 - share of lost fights with ratio x m < 1). The pessimistic bound adds one
  flip per game at P(win | that blind beaten with hands_left = 0).
- **Held-out reroll gain:** `data/round27_rr78_966000/shop_baseline/*shopLH2RRAOa4/{runs.csv,blinds.csv.gz}` and
  `data/jackdaw_0.2.3/shop_baseline/*shopLHF2RR78AOa4/` (and `*shopLH2RR78AOa4/`). Per ante, the loss rate of each
  listed boss minus the pooled loss rate of all other bosses at that ante, times the fights met, times P(win | that
  ante's boss beaten).
- **Discordance:** for each deal, every pair of copies, the share of pairs with different `won`. **Cash at visits:**
  `row.visits[].dollars_in` by ante.

RECOMMENDATION: Round 30 should test DC, a scripted rule that buys the Director's Cut voucher when offered and uses its $10 boss reroll against a frozen short list of deadly bosses (Wall, Needle and Water at Antes 5-7; Vessel, Acorn and Heart at Ante 8), as LHF2RR78DCAOa4 against LHF2RR78AOa4 with the deal-paired win difference as the primary, after a no-play voucher list, a RerollBoss path check and a spent-deal Stage A that can stop it.
