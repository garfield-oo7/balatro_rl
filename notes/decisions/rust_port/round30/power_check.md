# Round 30 power check at the F4 value (before the DC Stage A plan)

Written 23 Nov 2026 by the Round 30 continuation thread (handoff next step 2). Planning input for the Stage A plan
council, not a result. Script `power_check.py` (sha256 prefix 08f43bf15f79a0c9), output `power_check.out`
(974d10a4e97e31c9). Run from the repo root: `python3 notes/decisions/rust_port/round30/power_check.py`.

## Question

The frozen default (facts_plan.md section 4 rule 2) stops DC if the measured spread and timing cannot give 80% power,
at the smaller of +0.5 points and the F4 gate value (+0.396), within 16 active Mac hours of fresh play. Before
drafting, does that look reachable, and does the candidate block hold enough deals?

## Method

- World: the 3,000 Round 29 LHF-world games on 980000-980999 (`f4_games.tsv`), 386 deals with a Director's Cut offer.
  Only offered deals can differ (a deal without an offer never triggers DC), so the test is sized in offered deals.
- The primary is the deal-paired win difference, the mean of the three copy differences per deal. Its spread per
  offered deal is simulated under three assumptions about which games change:
  - **L, only rerolls change.** Each of the 51 reroll games redraws its win at the mean win rate of the other four
    final bosses (independent of its baseline outcome). Every other game is identical.
  - **M, buyers diverge like Round 29's diverged games.** As L, plus each of the 482 non-reroll buyers flips its win
    outcome, in a random direction, at Round 29's observed rate: 15 flips in 1,282 played LHF pairs (1.17%).
  - **H, buyers fully independent.** As L, plus each non-reroll buyer redraws its win independently at the
    non-reroll buyers' win rate (5.19%), a flip rate of about 9.8%. An upper bound: Round 29's diverged games flipped
    at about one eighth of that.
- Effect sizes in points of win rate over all deals, converted to per offered deal with the candidate block's share
  (1,220 / 3,000 = 0.407). n = ((1.960 + 0.842) x sd / effect)^2, two-sided 5%.
- Cost: per offered deal, the control's 3 games plus the treatment on purchase-qualified games only (533 / 386 = 1.38;
  the treatment equals the control up to the first purchase), 4.38 games. Mac throughput 300 games per hour (Round 29
  Stage B: 4,282 games in about 14 h of play at 12 workers). Screen-negative identity samples add a few percent.

## Result

| Effect (points) | Scenario | sd per offered deal | Offered deals | Games | Mac hours | Fits 1,220 offered deals |
|---|---|---|---|---|---|---|
| +0.396 (F4, gross) | L | 0.081 | 540 | 2,368 | 7.9 | yes |
| +0.396 | M | 0.091 | 685 | 3,001 | 10.0 | yes |
| +0.396 | H | 0.154 | 1,969 | 8,624 | 28.7 | no |
| +0.30 | L | 0.081 | 942 | 4,125 | 13.8 | yes |
| +0.30 | M | 0.091 | 1,194 | 5,229 | 17.4 | yes, barely |
| +0.30 | H | 0.154 | 3,430 | 15,027 | 50.1 | no |
| +0.20 | L | 0.081 | 2,119 | 9,282 | 30.9 | no |

## What it means

1. **At the default's own target (+0.396) the test fits** both ceilings in the two realistic scenarios: about 540-685
   offered deals and 8-10 Mac hours, inside 16 hours and the block's 1,220 offered deals. The handoff's rough figures
   (sd 0.09 to 0.13, 660 to 1,400 offered deals) bracketed this; the 0.13 case does not fit the block at any hours.
2. **The default is optimistic.** +0.396 is a gross ceiling: it ignores the $10 purchase's cost to the 482 buyers that
   never reroll. If the net effect is +0.3, the test needs 940-1,190 offered deals and 14-17 Mac hours: at the edge
   of both ceilings. At a net +0.2 it fits neither.
3. **Stage A measures the real spread.** The scenario that matters (how far a $10 purchase moves a game) is unknown
   until DC plays. The Stage A plan should state, before Stage A runs, what happens when its measured spread and cost
   project beyond 16 hours or beyond 1,220 offered deals: the options are a second checked block, a stratified design,
   or the mechanism readout (Ante 8 Boss win rate by arm on listed-boss deals) as the stated fallback.
4. Stage A itself should measure the purchase cost directly: blinds before the Ante 8 Boss and cash at the Ante 8
   Boss entry in buyer games, by arm.
