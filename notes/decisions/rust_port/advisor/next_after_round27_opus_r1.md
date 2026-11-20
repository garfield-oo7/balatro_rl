# Next experiment after Round 27: design council round 1, Opus seat (Opus 5.5, high)

21 Nov 2026. Read-only design seat. I did not read Sol's note for this round.

**Sources read:**
- AGENTS.md, `handoff.md`, and the README rows shop12 to Round 27.
- `round27_plan.md` sections 1-3 and 9-11, `round27/facts/code_facts.md` Q3, and the Round 27 result notes
  (`advisor/round27_result_{opus,sol}_r1.md`).
- `advisor/next_after_shop25_{opus,sol}_r1.md`, `notes/design_ideas.md`, and `shop26_plan.md` sections 1-6.
- `shop09_plan.md` sections 2, 3 and 10, entry 66 (by grep), and the shop26 campaign-log rows.

All numbers below are my own read-only checks of recorded games, run at nice 19 on one core with no new games. The
scripts are described in the Reproduce section. I consulted the built-in advisor (Fable) twice: before writing, and on
the first draft, and again on the rewrite. Its checks changed the recommendation. My first draft proposed letting LH play the Amber Acorn fight;
the shuffle check below showed that lever is small.

## What the recorded games show

**1. LH v2 is missing from about one boss fight in five, by design.** LH v2 steps aside for the whole blind under gate F
(The Wheel, The House, The Mark, The Fish deal cards face down) and gate J (Amber Acorn hides the jokers)
(`lookahead_hand_rule.py:271-275`; `shop09_plan.md` section 3). LH decision rows per hand plus discard at those bosses
are 0.00 at Antes 4-7 and 0.01-0.02 at Acorn, in both blocks (Round 27 `LH2RR78AOa4` on 966000-966599; shop25
`LH2RRAOa4` on 964000-965249). At Antes 4-7, F bosses are 795 of 4,360 boss fights per 1,800 Round 27 games.

**2. The hand player's gain is absent at the face-down-card bosses.** Loss share at boss blinds, by group, from arms
with and without LH. "Other" leaves out The Wall, The Needle and The Water, which no one-hand score sees.

| Data (same deals within a block) | Antes | F bosses lost | Other bosses lost | F minus other |
|---|---|---|---|---|
| shop17 confirm, AO (no LH) | 5-7 | 43% (81/188) | 33% (247/746) | +10 |
| shop17 confirm, LH2AO | 5-7 | 44% (91/209) | 27% (218/802) | +17 |
| shop19, AO (no LH), 3,000 games | 5-7 | 40% (241/608) | 33% (792/2,380) | +7 |
| shop20, LH2AO (no LH at Ante 4) | 4 | 10% (37/385) | 8% (108/1,399) | +2 |
| shop20, LH2AOa4 (LH from Ante 4) | 4 | 10% (40/388) | 6% (87/1,412) | +4 |
| shop25, LH2RRAOa4 | 4 / 5-7 | 11% / 39% | 4% / 25% | +7 / +14 |

- On the same deals, adding LH lowered the loss share at other bosses by about 6 points at Antes 5-7 (33% to 27%) and
  by 2 at Ante 4 (8% to 6%; the hard bosses 34% to 21%). At F bosses it changed nothing (43% to 44%; 10% to 10%).
- Without LH, F bosses are already 7-10 points harder: that part is the bosses themselves. Under LH arms the gap widens
  to 11-17 points. The extra 5-7 points at Antes 5-7 is the LH gain that F fights do not get.
- The Wheel turns about 1 card in 7 face down, a mild effect. It still loses 37% at Antes 5-7 under shop25's arm, against
  25% for other bosses.
- **An LH that did play F blinds helped there.** LH v1 did not step aside under gate F. It read the exact draw pile, which
  is a leak, but not the face-down hand cards (`shop09_plan.md` section 3; lab notebook, 13 Nov correction). On the
  300-seed panel with the shop04c copies (obs v1), the recorded no-LH arm `+ownshopG0` against `+shopLH` (LH v1 from
  Ante 5, no AO), Antes 5-7: F bosses 43% (81/187) to 35% (70/198); other bosses 32% to 30%; hard bosses 81% to 72%. By
  boss: House 54% to 31%, Mark 31% to 27%, Wheel 41% to 36%, Fish 44% to 46%. That is about 200 F fights per arm, so
  the by-boss figures are noise-level. Because of the leak, about 8 points is an **upper bound** for what an honest LHF
  can recover, and the anchor for the forecast below.
- At Antes 4-7 the network plays more High Card hands at F bosses (High Card share 0.27-0.33 at House, Fish, Mark and
  Wheel, against a median of about 0.21 at bosses LH plays; shop25).

**3. Amber Acorn is a board-power problem, not mainly a play problem.** Acorn is lost 88-91% of the time (R27 39 of 43;
shop25 91 of 103). Hands of the same type in the same game score, against that game's Ante 8 Small and Big hands:

| Ante 8 Boss | Same-type total ratio (R27 / shop25) | Same-type mult ratio | Same-type chips ratio | High Card share of boss hands (R27) |
|---|---|---|---|---|
| Amber Acorn | 0.47 / 0.42 | 0.59 / 0.51 | 0.83 / 0.93 | 0.42 (72/171) |
| Crimson Heart | 0.56 / 0.59 | 0.66 / 0.82 | 0.98 / 0.94 | 0.31 (46/147) |
| Verdant Leaf | 0.94 / 0.94 | 1.00 / 1.00 | 0.94 / 0.93 | 0.24 (44/181) |
| Cerulean Bell | 1.05 / 1.02 | 1.05 / 1.00 | 1.01 / 1.00 | 0.33 (37/113) |
| Violet Vessel | 1.00 / 1.03 | 1.00 / 1.00 | 1.00 / 1.00 | 0.28 (38/136) |

- Under Acorn a hand of the same type loses about half its mult. That fits the shuffle: xMult no longer after +Mult,
  and copy jokers pointing at random neighbours. A hand player cannot undo it, because the order is hidden and joker
  moves are masked in the blind.
- LH could only improve the hand-type mix: High Card falls from 42% toward about 24-33%. My heuristic for "LH plays the
  Acorn fight" is Acorn beaten about 9% to 12-15%, about +1.5-3 wins per 1,800 games. Too small for a round of its own.
- Heart (LH plays, one joker disabled per hand) is lost 71-86%. Vessel (6x target) is lost 94-96%. Leaf and Bell, at the
  same 2x target, are beaten 60-74%. The Ante 8 boards clear a 2x target by about 1.0-1.3x (median chips over target:
  Leaf 0.94-1.05, Bell 1.28). Acorn, Heart and Vessel need boards two to three times stronger.
- The joker count fell during 8 of 43 Acorn fights (R27). Deal 966075 copy 2 went from five jokers to one. This is
  inferred from `n_jokers_entry` and `n_jokers_end`: `events.csv` holds no in-blind actions, and one listed loss is Gros
  Michel, which can destroy itself. It matches the mid-blind selling noted for ft01_s2 in the lab notebook. No joker was
  lost in 111 Verdant Leaf fights, so Leaf was never disabled, but Leaf's same-type hands keep 94% of their value. A Leaf
  sale is not a promising lever.

**4. Bosses are fixed by the deal.** No deal showed two different bosses at Ante 6, 7 or 8 across copies and arms (0
conflicts over 114 and 186 multi-game deals at Ante 8, 248 and 415 at Ante 7, 452 and 860 at Ante 6). It is measured
here. That it holds in general is inferred from code facts Q3 (`select.rs` draws bosses from the deal's `boss` stream)
and from no LH arm buying vouchers; I did not read `select.rs` myself. It allows a design that screens deals by their
bosses before playing them.

**5. Ceiling.** Only 198 of 1,800 Round 27 games reached the Ante 8 Boss (11%). Perfect play there would cap these agents
near 11%, and the bosses that kill most of them need much stronger boards (point 3). Every scripted lever I can find
now moves the win rate by tenths of a point. **The 50% bar needs the learning lane**: shop26 Stage C next, then training
with the scripted stack on, so the policy's own shop and economy adapt to it. That lane should keep moving in its own
thread. Round 28 should be cheap, should not take the long training windows, and should fix something every later
evaluation inherits.

## (1) Recommendation: Round 28 = LH at the face-down-card bosses ("LHF"), against LH2RR78AOa4

**Change.** LH v2 stops stepping aside under gate F at the Antes 4-7 boss blinds (The Wheel, The House, The Mark, The
Fish). It plays from an honest view:
- face-down hand cards are unknown;
- in its lookahead their identities, like the draws, are sampled from the unseen pool;
- it never reads a face-down card's identity or the draw-pile order;
- its seeding stays LH v2's (a fixed per-game constant and k).

The unseen pool is the owned playing cards minus the face-up hand cards and minus this round's discard area, read from
the live state with no per-card memory. It is the shop09 gate contract with one addition, which the plan must argue
(below).

Everything else is the reference LH2RR78AOa4: RR78, AO v1, LH from Ante 4, the three fixed shop13c finals +ov2,
greedy. Arm name for the plan: **LHF2RR78AOa4**.

**Hypothesis.** With LH playing the F boss blinds, the fixed agents lose fewer Antes 4-7 boss fights, so more games
reach Antes 7-8, where wins happen. The mechanism, from point 2: LH cut the loss share at the bosses it plays by about
6 points at Antes 5-7 and 2 at Ante 4, and at F bosses it plays nothing. Even with face-down cards it should recover a
good part of that, most of all at The Wheel and The Mark.

**How it moves the win rate (heuristic).** Assume LH recovers 3-6 points at Antes 5-7 and 2-4 at Ante 4. At Round 27's
F counts (305 / 279 / 169 / 42 fights at Antes 4 / 5 / 6 / 7 per 1,800 games) that is about 21-41 boss fights saved per
1,800 games. At about +3 to +5 later blinds per saved game, the forecast is **+0.035 to +0.11 blinds** and about +1.5
to +4 wins per 1,800 (+0.1 to +0.2 points). The 3-6 points sit below LH v1's leaky 8-point upper bound. That is the
same order as RR78 (+0.049), and in line with LH's earlier coverage gains (Ante 4 extension +0.16; LH itself +0.38). It
is the largest scripted lever in **blinds** that I can see in the records.

In wins, B1 at exit 23 may be about as large (+3-6 per 1,800, below). I still put LHF first, for three reasons:
- B1's conversion rate rests on 17 games.
- B1 cannot use a deal screen, so it needs every deal played, and thousands of deals to resolve +0.2 points.
- LHF raises how many games reach Antes 7-8, and every late lever (RR78, B1, any Ante 8 rule) acts only on those games.
  It also fixes a gap in the reference player that every later evaluation and teacher inherits.

**Primary.** P = LHF arm minus reference, blinds beaten, deal-paired mean of the three copies, 95%, fresh deals,
zero-filled. The verdict order follows Round 27: strict HURTS, then HELPS with an exposure floor. Exposure is games with
at least one LH decision under gate F; the plan sets the floor from Stage A. Wins are a declared descriptive secondary.
Other descriptive secondaries:
- loss share at F bosses by ante and by boss;
- the High Card share at F bosses;
- LH step-asides that remain, by reason;
- the Obelisk line (standing rule).

**Design.**
1. **Deal screen.** Bosses are fixed by the deal (point 4), so list each fresh deal's Antes 4-7 bosses without playing.
   Use an engine call if one exists; otherwise read them from the control games. About half of all deals have at least
   one F boss at Antes 4-7 (estimate: four F bosses among about 23 regular bosses, no repeats in a run). Deals without
   one have difference exactly 0 by construction.
2. **Control:** LH2RR78AOa4 on the screened deals. **Treatment:** the (copy, deal) pairs whose control reached an F boss
   blind at Ante 4 or later. The divergence cut is the first LH decision under gate F, and the zero fill, skip-check
   sample and prefix gates are Round 27's.
3. **Stage A (spent deals, descriptive, sizing and stop):** replay the F fights of the recorded LH2RR78AOa4 world
   (966000-966599), or of the shop25 LH2RRAOa4 games (964000-965249) as a proxy. **Stop-rule measure:** both arms
   start a game's first F fight from the same state, so that fight's outcome is an exact pair. The paired change in its
   loss share (with its interval) is the cleanest test that LHF works, without the noise of the continuations. Also
   report the sd of deal differences in blinds. Stop if the first-F-fight loss share does not fall by a stated margin,
   or if the sized N is above a stated budget.
4. **Stage B (fresh deals):** N from Stage A. **Power, stated plainly:** I assume an sd of deal-mean differences of
   about 0.8-1.1, from shop20's +0.160 ± 0.077 at 800 deals with 88% of games changed. Divergence at Antes 4-7 makes the
   continuations differ a lot, so this sd is large. At 80% power, 1,300-2,500 deals resolve only about +0.05 to +0.085
   blinds (2.8 sd / √N). The forecast's low end (+0.035) would need about 4,100-7,800 deals, which is not affordable.
   So the budget is set to read +0.05 or more. If Stage A implies less, the stop rule ends the round.

**Cost.**
- Build: LH's gate-F mode (honest pool, sampling unknown hand cards, combos that include face-down cards), the identity
  block, the deal screen, and reuse of Round 27's sparse lists, checker pattern and zero fill. About 1-2 days with the
  minimum tests.
- Games, at Round 27's Mac rate (2,425 games in 8 h 10 min at W=12) and about 3x the worker-seconds on Linux at W=8:
  - Stage A: about 700-1,000 replays. About 2.5-3.5 h on the Mac or 8-11 h on Linux.
  - Stage B with the screen: about 2,000-3,800 control games plus about 1,700-3,200 treatment games. About 12-23 h on
    the Mac or 37-70 h on Linux.

  That is about shop25's size.

**Main risks.**
- **Honesty contract.** shop09 chose stateless gates over per-card memory and blanked the deck tallies under F
  (`shop09_plan.md` section 10, decision 1). LHF needs the unseen pool's composition. Reading it as owned cards minus
  face-up hand minus this round's discard area is stateless. But it uses the deck list, which obs v2 withholds under
  gate F. The plan must show that a player can see this in the real game (the deck view), or pick a weaker pool, and
  the council must accept it explicitly.
- **Small effect, large N.** The forecast is a heuristic. Part of the F gap may be the bosses (point 2's no-LH rows put
  that part at 7-10 points). Stage A's stop rule caps the spend.
- **Face-down plays.** At The House the first hand is entirely face down. LH must play or discard cards it cannot see.
  Its candidate generator probably does not cover that today: inferred from `player_view_v2` raising on a face-down
  hand card; I did not read `structural_combos_v2`. The plan defines it, or excludes The
  House and says so.
- **Machines.** Round 28 should not take Linux if shop26 Stage C1 needs it for training. The Mac runs under the power
  rule.

**Optional riders (each is the plan council's call).**
- **Acorn (gate J):** LH plays the Acorn fight from the joker set seen face up before the flip, with the order sampled.
  Worth about +1.5-3 wins per 1,800 (point 3). It needs its own honesty contract (a one-time joker snapshot). Include
  it only if that contract is accepted alongside F's. Then report it as its own stratum: Acorn deals are known from the
  screen, and its divergence is inside blind 24 only.
- **B1 at exit 23** (a $0 floor and no $25 reserve at the last shop before the Ante 8 Boss) as a second, separately
  pre-registered contrast on the same control games. It diverges only at exit 23, so its blind difference equals its
  win difference. It needs every deal played, so it conflicts with the screen. Take it only if the plan plays all deals.

**What the facts and plan stage must settle.**
1. The deal screen: an engine call for each deal's Antes 4-8 bosses, checked against every recorded boss fight in both
   blocks. If there is none, play all deals, as Round 27 did.
2. The honest pool for F, and what LH does with face-down cards in candidate plays and discards (House, Fish).
3. Stage A's population and stop rules, and the exposure definition.
4. A fresh deal block. 966600-967999 and 968060-969999 are unseen by convention (Round 27 plan section 9); check them
   against the campaign log.
5. The machine split with shop26 Stage C, and the power rule.

## (2) Alternatives rejected

- **LH plays the Acorn fight (my first draft).** The joker shuffle costs about half of each hand's mult, and LH cannot
  undo it (point 3). Expected gain is about +1.5-3 wins per 1,800 games. Kept as an optional rider only.
- **B1, a $0 floor at the last shop before the Ante 8 Boss, or rerolls below the interest cap late.**
  - At exit 23 the Round 27 arm had 198 firings per 1,800 games: 113 stopped at the floor and 73 at `cash_joker`, with a
    median of $39.
  - 6 swaps came from 163 rerolls, about 3.7% per look. A $0 floor adds about 2-4 looks per floor-stopped firing, so
    about 8-12 more swaps per 1,800 games.
  - Late swaps did convert well in Round 27: the 18 swaps at exits 22-23 fell in 17 games that include 9 of the 17
    gained wins (Opus result note). At roughly 0.3-0.5 wins per extra swap, B1 is worth about +3-6 wins per 1,800
    (+0.15-0.3 points) and almost nothing in blinds.
  - It is cheap per treated game, but it needs every deal played to find the games that reach exit 23. Proving +0.2
    points takes thousands of deals.
  - The `cash_joker` stop must stay, because spending lowers Bull's and Bootstraps' score in the fight that follows.
  - Below the interest cap at Antes 6-7 needs the saved-shop replay first (entry 64).
  - Kept as a rider on shared controls, or as a later round.
- **A boss-aware score check at the Ante 8 shops.**
  - The Ante 8 bosses that kill most games need two to three times the board. A one-joker trade scored against Heart,
    Acorn or Vessel cannot supply that, and a one-hand score cannot see Acorn or Heart (code facts Q3).
  - Precedents: shop22 RB stopped for exposure (24 of 450 games), and Round 24 found 6.3% of fights with a material
    improvement. There are only two or three Ante 8 shops at about 4% hits per look.
- **Verdant Leaf joker sale.** Leaf's same-type hands keep 94% of their value, Leaf is already beaten 60-66%, and a sale
  removes a joker. The sign is unknown and the headroom small.
- **Learning in Round 28 (RR or RR78 as a teacher).**
  - A teacher that copies a test-time rule can at most reproduce that rule's gain while the rule stays on.
  - Three-copy teacher rounds have not resolved effects of this size: shop12 +0.097 ± 0.310, shop18 +0.064 ± 0.135, and
    shop19 needs about 15 copies per arm for +0.15 blinds.
  - The learning lane's next step is shop26 Stage C. It has an owner-approved plan and a passed gate, and needs its own
    plan step and thread, in parallel with Round 28, not instead of it.
  - Training the policy with LH, R and RR78 on is the more promising long-run move, but LH makes training games about
    100 s each. Size it after shop26 Stage C.
- **More shop-rule tuning** (reroll cap, threshold, two trades per exit, Antes 1-3). Diminishing returns: RR78's +0.049
  blinds was the smallest shop-rule gain so far, and the hit rate per look falls with the ante (about 10% at Ante 4, 4%
  at Ante 6, 3.7% at exit 23).

## Reproduce (no games; stdlib Python, nice 19, one core)

1. **LH share and F loss shares.** In each cell's `blinds.csv(.gz)`, take boss rows (`slot == Boss`) and group
   `blind_key` into F (`bl_wheel`, `bl_house`, `bl_mark`, `bl_fish`), hard (`bl_wall`, `bl_needle`, `bl_water`) and
   other. Count `outcome != beaten`. For LH share, count `lh_decisions.csv` rows with that boss `blind_key`, divided by
   `hands_played + discards_used` from the blind rows. Cells: `data/shop17_confirm910000` (AO, LH2AO),
   `data/shop19_aov970000` (AO), `data/shop20_lh4_951000` (LH2AO, LH2AOa4), `data/shop25_rr_964000` (LH2RRAOa4),
   `data/round27_rr78_966000` (LH2RR78AOa4). For the LH v1 anchor: `data/jackdaw_0.2.3/shop_baseline/shop04c_s{1,2,3}+ownshopG0`
   (no LH) and `+shopLH` (LH v1), Antes 5-7.
2. **Same-type ratios.** In `hands.csv`, for each game and ante, the median `total`, `mult` and `chips` per
   `hand_type` over the Small and Big blinds. Then the median, over boss hands, of each boss hand's value divided by
   its game's same-type median. The High Card share is over boss hands.
3. **Boss per deal.** Over all cells of a block, the set of `blind_key` per (seed, ante, Boss). No set has more than one
   member.
4. **Acorn sizing (rider).** For each Round 27 deal, take the Acorn fights. Each lost fight flips with p in {0.1, 0.2,
   0.3}; each won fight flips to a loss with 0.03. Draws are independent per copy or shared within a deal. 500 repeats,
   N80 = 7.85 sd² / effect². Result: 465-651 deals at p 0.3, 679-941 at 0.2, and 1,293-1,786 at 0.1.
5. **Exit-23 numbers.** Round 27 treatment `rr_log.csv`, `kind == eval`, the first row per (copy, seed, visit) at
   `blinds_done` 23: `dollars`, `firing_stop`, `firing_rerolls`, `firing_swap_k`.

RECOMMENDATION: Round 28 should let the reference hand player (LH v2) play the face-down-card boss blinds of Antes 4-7 (The Wheel, The House, The Mark, The Fish) from an honest view instead of stepping aside, against LH2RR78AOa4, with mean blinds as the primary on fresh deals screened by their deal-fixed bosses, a spent-deal Stage A that sizes and can stop it, Acorn and B1 only as optional riders, and shop26 Stage C continuing in parallel as the learning lane the 50% bar needs.
