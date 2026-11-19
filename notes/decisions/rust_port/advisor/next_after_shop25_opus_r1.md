# Next experiment after shop25: council round 1, Opus seat (Opus 5.5, high)

20 Nov 2026. Read-only design seat. Sources: AGENTS.md, `handoff.md`, entry 64 (`site/lab_notebook.html#shop25-score-checked-rerolls`),
`round25/stageB/readoutB.txt`, README rows shop20-shop25, `notes/design_ideas.md`, `shop26_plan.md`, `shop26/stageB_prereg.md`,
the campaign log. I computed the checks below from `data/shop25_rr_964000/shop_baseline/*/{rr_log,visits}.csv` (zero games,
one core). The built-in advisor (Fable) was consulted twice, before writing and on the draft; its number fixes are taken.

## Checks from the recorded shop25 data

**C1. What "ante" labels.** RR's k = 0 rows sit at `blinds_done` 9-11 for ante 4, 12-14 for ante 5 and 15-17 for ante 6.
An "Ante k shop" is therefore the shop after the Ante k-1 Boss and after the Ante k Small and Big. Antes 7-8 add the six shops
at `blinds_done` 18-23. That set includes the last shop before the Ante 8 Boss, where money has no later use.

**C2. Exposure by ante (LH2RRAOa4 arm, 3 copies, 1,250 deals; `rr_log.csv`).**

| Ante | Firings | R swap at the first look | Rerolls | RR-only swaps (per firing / per reroll) | Floor stop | Money at entry | Agent's joker buys per visit |
|---|---|---|---|---|---|---|---|
| 4 | 10,082 | 5.0% | 11,465 | 1,194 (11.8% / 10.4%) | 65% | $40 | 0.48 |
| 5 | 8,951 | 4.6% | 9,050 | 551 (6.2% / 6.1%) | 70% | $43 | 0.36 |
| 6 | 6,262 | 3.8% | 6,218 | 249 (4.0% / 4.0%) | 71% | $48 | 0.26 |
| 7 | 3,123 visits | not tested | | | | $63 | 0.12 |
| 8 | 1,248 visits | not tested | | | | $93 | 0.10 |

Rerolls per firing (about 1.0-1.1) and the floor-stop share stay flat from Ante 4 to Ante 6. What falls is the hit rate per
look, from 10% to 4% per reroll. At Antes 7-8 more money buys more looks, at a hit rate that may fall further. The two pull in
opposite directions, so I make no directional claim. Ante 7 rerolls will also draw down the $93 at Ante 8, which is a figure
without them. At about 3-5% per look and 1-2 looks per exit, about 5-8% of Ante 7-8 exits might trade. That is roughly 7-9% of
games, or about 80-110 per copy per 1,250 deals. Stage A measures it.

**C3. Win arithmetic (RR arm, losses by ante, 3,750 games).** These are the games that reach each ante: Ante 5 3,066,
Ante 6 2,201, Ante 7 1,148, Ante 8 442, won 118. A cut of 5 points in one ante's loss share, with every later ante unchanged,
adds this many wins:

| Ante of the cut | Ante 5 | Ante 6 | Ante 7 | Ante 8 |
|---|---|---|---|---|
| Extra wins (% of games) | +0.22 | +0.30 | +0.41 | +0.59 |

shop25 cut the Ante 4-6 shares by about 2.7 points each, a descriptive reading. A cut of the same size at Antes 7-8 would add
about +0.5 points of win rate (3.1% to about 3.6%). Measured as a cut in loss share, a cut at Ante 8 is worth 2.7 times as many
wins as the same cut at Ante 5, and a cut at Ante 7 1.4 times as many as at Ante 6.

## (1) Recommendation: Round 27 = RR78, RR's scope extended to Antes 7-8, against LH2RRAOa4

**Rule.** RR78 is RR (shop25, frozen) with `ANTES = (4, 5, 6, 7, 8)`. R's score check, the 5-reroll cap, the max($25, interest
cap) floor, the Bull and Bootstraps stop, the key classes and one trade per exit stay unchanged. The arm is LH2RR78AOa4, with
its own rule identity (`ANTES` is part of the identity body, `replacement_rule.py:185`). The control is LH2RRAOa4, which keeps
4-6. The change is additive: R's and RR's defaults and identities stay byte-identical. shop26's rule K imports
`replacement_rule.py` and is frozen at 97fa9d015, so the build adds the new scope beside the old one and the shop21, shop25 and
shop26 tests stay green. AO is pinned at `joker_order_rule.VERSION = 1` in both arms, whatever shop26 decides about AO2.

**Hypothesis.** On the shop13c finals under LH2RRAOa4, letting R and RR act at the agent's Ante 7-8 shop exits raises mean
blinds beaten. The mechanism: the agent enters those shops with $63-93 and buys 0.10-0.12 jokers per visit. More games reach
Antes 7-8 under RR, but they end there at the control's share (61.5% and 73.3%). In shop25 the gain came through the trades
bought with RR's rerolls: +0.92 blinds in games with an RR-only swap and +0.02 in rerolled games without one (descriptive).

**How it moves the win rate.** This is the most direct scripted lever on wins (C3). It works only on the 31% of games that
reach Ante 7, so the gain in blinds is small: my forecast is +0.03 to +0.10 blinds, a heuristic like earlier forecasts, and
up to about +0.5 points of win rate. Wins are descriptive.

**Measure.** One primary: P = LH2RR78AOa4 - LH2RRAOa4, blinds beaten, the deal-paired mean of the three copies, 95%, on fresh
deals. The verdict order follows shop25: HURTS whatever the exposure; HELPS needs an exposure gate (a minimum of games per copy
with a 7-8 trade, set from Stage A). Declared before data as secondaries, all descriptive: wins; the Ante 7 and Ante 8 loss
shares among games that reach them; trades by ante and by first look against after a reroll; money at Ante 7-8 entry. The
gates are those of shop25: validity, pins, exits, prefix identity up to the first Ante 7 exit, and the loophole review.

**Power, stated plainly.** At N = 1,250 the half-width is about 0.055 x sd of the deal differences. shop25's sd was 1.67, with
39% of games carrying an RR-only swap. With 7-9% of games exposed, the sd may be about 0.5-0.7, so the half-width would be
about 0.03-0.04. The low end of the forecast (+0.03) would then read NO MEASURED READING, while +0.05 or more is within reach.
Stage A's sd sets N.

**Stages.**
- **Stage A (sizing and exposure, descriptive, spent deals).** Run only LH2RR78AOa4, only on the 1,148 (deal, copy) pairs of
  964000-965249 whose recorded LH2RRAOa4 game reached an Ante 7 shop exit. Compare them with shop25's recorded LH2RRAOa4 games,
  so the control costs nothing. The gates are prefix identity up to the first Ante 7 exit, and a random 30-50 pairs rerun in
  both arms to check that the recorded control reproduces. The hypothesis came from these deals, so Stage A can only size
  Stage B and check exposure. It is not evidence. Two stop rules:
  (i) too few 7-8 trades, as in shop22;
  (ii) a sized N above a stated budget (I suggest 2,000 deals). At that size the effect is too small for this lever, and the
  route is the council.
- **Stage B (confirmatory, fresh deals).** N is sized by Stage A, with a rough guess of 1,000-1,250 deals. Candidate block
  966000-967249: in the unseen 965250-969999 range per the handoff, and the planning thread re-checks it against the
  campaign log. The control plays every deal. The treatment needs to run only on (deal, copy) pairs where the control reached an
  Ante 7 exit, because before that exit the two arms are identical by construction. The skipped pairs count as a difference of
  exactly 0, and a random sample of them is run in both arms as a gate. The plan council should approve this efficiency
  explicitly. The fallback is both arms on every deal.
- **Build note.** `rust_shop_panel.py --deal-list` exists, but it is wired to the shop26 Stage B path: it requires `--expect`
  and runs the s26 guards (lines 686-700). Stage A and the skip need a small list option of their own for LH arms, or a
  documented generalisation of that one.

**Cost.** Mac: 91-132 worker-s per LH game (91 from the brief; 96-132 from entry 64's chunk times), 120-150 for games that reach
Ante 7, 12 workers. Linux: about 3.1 times the Mac, 8 workers.
- Stage A: 1,148 long games, 3.2-4.0 h on the Mac (about 15-19 h on Linux).
- Stage B with the skip, N = 1,250: 3,750 control games plus about 1,148 treatment games, 11-15 h on the Mac (about 52-73 h on
  Linux). Without the skip, 7,500 games, 16-23 h on the Mac.
- Build: small. One scope parameter, the new arm, a deal-list option for LH arms, and `shop25_check.py` extended. Records are
  under 0.5 GB.

**Why over the alternatives.** The agent carries $63 into the Ante 7 shops and $93 into the Ante 8 shops and does almost
nothing with it. RR78 reuses a rule that was just shown to help and changes one constant. It acts where a saved game is
closest to a win (C3), and the owner's late-game buys (`design_ideas.md`: sell Ice Cream and Popcorn, take xMult) point the
same way. It is the cheapest test with the most direct path to wins.

**Main risks (for the plan).** (a) Exposure and power may be too low: the hit rate per look falls from Ante 4 to Ante 6 (C2).
Stage A's two stop rules cover this. (b) The Ante 8 Boss is a showdown boss. R's neutral one-hand score cannot see boss rules,
and some showdown bosses may act on the jokers themselves (in the real game, Amber Acorn flips and shuffles them). The planning
thread should list what jackdaw implements. (c) R's $25 reserve and the max($25, cap) floor still hold back money in the last
shop, where money has no later use. That is deliberate (one change at a time); see variant B1.

## (2) Alternatives rejected

- **B1. A lower floor (rerolls below the interest cap at Ante 6, or a $0 floor in the last shop before the Ante 8 Boss).** The
  floor ends 69% of firings, but money below the cap earns interest, and entry 64 says a replay of saved shops should come
  first. Keep it as RR78's named follow-up, or as a variant for the plan council. Do not fold it into the primary.
- **B2. More reroll budget or a lower 15% threshold at Antes 4-6.** This tunes a rule that already helped, and at Ante 6 the
  hit rate per reroll is already down to 4%. Lower value per game and more risk of trades that look good on one hand but lose
  blinds.
- **B3. Two trades per exit, or rule R at Antes 1-3.** At Antes 1-3 the money is $9-27, boards are not full, and these antes
  end only 10% of games. Two trades per exit has no supporting fact yet.
- **B4. A boss-aware or clear-the-target scorer.** shop22 stopped for low exposure (24 of 450). Round 24 found "little to
  act on" (6.3%).
- **B5. The hand player (LH depth or draws).** shop20: 4 against 8 draws +0.067 ± 0.161. The only large reading came from a
  player that peeks at the real draws, which is not a legal player, and each game costs more.
- **B6. Training: a learned shop and economy, distilling R and RR into the policy as a teacher, deck building, packs.** This is
  the path to a win rate the agent earns itself (AGENTS.md: "a steady win rate needs a better learned shop and economy"). It is
  a bigger build, though, and shop26 holds the training lane (Stage C1/C2 on Linux). Queue "RR as a teacher" after shop26's
  Stage C reads out. The owner's deck-building ideas need a scorer that values held-in-hand effects first.

## shop26 and the new baseline

**Note it for Round 27 only. shop26 needs no amendment.** The shop26 Stage B arms are AO26, AO2, KkAO2, KfAO2, KkAO and KfAO,
and "No arm uses LH" (`stageB_prereg.md:200`). None uses R or RR. Stages C1 and C2 evaluate trained copies under the reorder
(plan sections 4 and 6, line 227), not under the reference shop rule. Changing the reference from LH2RAOa4 to LH2RRAOa4
therefore touches nothing shop26 measures. Add one line to the handoff: any later shop26 step (Stage D, or a check of a trained
copy under the reference shop rule) uses LH2RRAOa4. If shop26 adopts AO2 (route O2, plan line 150), Round 27 still pins AO
VERSION 1 in both arms. Folding AO2 into the reference is a later, separate decision. Round 27's edit to
`replacement_rule.py` must stay additive (above), so shop26's frozen rule K is unaffected.

## (3) Blockers

None. Things the launching thread should know:
- **Machines.** shop26 holds Linux (Stage B, then C1 training), so Round 27 runs on the Mac under the power rule: the owner's
  AC window ended 10:00 SGT 20 Nov. Stage B on Linux alone would take two to three days.
- **Deal block.** Confirm 966000-967249 against the campaign log before reserving it.
- **Storage.** shop25's removals await the owner. Round 27 makes its own job copy from the pushed head and needs nothing from
  shop25's job copies. Stage A reads the recorded controls in `data/shop25_rr_964000/`, which is in git.
- **Headline, not a blocker.** `data/jackdaw_0.2.3/eval_summary.csv` has 300-seed panel rows for LH2AO but none for LH2AOa4,
  LH2RAOa4 or LH2RRAOa4. A LH2RRAOa4 panel row (900 games, about 2-3 h on the Mac) would put the headline panel win rate on
  the current reference. It is optional and can run alongside Stage A.

RECOMMENDATION: Round 27 = RR78 (shop25's RR with its scope extended to Antes 7-8, everything else frozen, added beside R and RR without changing them) against LH2RRAOa4: Stage A sizing on the 1,148 spent shop25 games that reached Ante 7 (stop on low exposure or a sized N above 2,000), then a fresh-deal Stage B (about 1,000-1,250 deals, mostly on the Mac) with mean blinds as the one primary and wins as a declared secondary.
