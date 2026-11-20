# Next experiment after Round 27: design council round 2, Opus seat (Opus 5.5, high)

21 Nov 2026. Read-only design seat, round 2 of at most 3. I read both round-1 notes
(`next_after_round27_opus_r1.md` and `next_after_round27_sol_r1.md`), `scripts/replacement_rule.py` (RR and R), and
the recorded Round 27 games in `data/round27_rr78_966000/`. All numbers below are my own checks of recorded games with
stdlib Python at nice 19 on one core. I played no games. I consulted the built-in advisor (Fable) twice. Before
writing, it agreed with the choice and asked for the affordable-looks check (6), the fresh-stage cost (7), the
Mac-hours scaling and the $39 / $27 reconciliation; check 5 is my own. On the draft, it corrected two numbers and
three wordings, all applied.

## Checks of the Sol seat's claims

Population: the treatment world `LH2RR78AOa4` on deals 966000-966599, three copies. A firing is the last `kind == eval`
row per (copy, seed, visit) in `rr_log.csv` at `blinds_done == 23`, the last shop before the Ante 8 Boss. Wins come
from `runs.csv` and boss outcomes from `blinds.csv.gz` (Ante 8, slot Boss).

| Sol claim | My check | Verdict |
|---|---|---|
| R has a trade reserve separate from RR's reroll floor | `Config.reserve = 25` (`replacement_rule.py:94`), applied as `a >= reserve` in the pass test (`:539`, `:1026`) and as ineligibility reason `reserve` (`:384`). RR's floor is `max(floor_min 25, interest_cap)` (`:1315`, `rr_floor`). | Confirmed. A $0 reroll floor alone would still block trades below $25 of cash after the trade. |
| 198 final-shop firings, 113 stopped on the floor (40 / 28 / 45 by copy) | 60 / 52 / 86 firings; floor 40 / 28 / 45; the rest `cash_joker` 73, swap 6, cap5 3, outcome 3 | Confirmed |
| 113 floor-stop games cover 81 deals; median last-eval cash $27-28 | 81 deals; median $27 | Confirmed |
| 39 of 113 last evals excluded at least one trade on the reserve | 39 with `inel_reserve > 0` | Confirmed |
| 85 lost, 28 won; 85 losses = 4.7-point gross ceiling | 85 / 28; 85 / 1,800 = 4.72 points | Confirmed |
| Median loss ended at 40% of the chip target; 30 reach half; 10 reach three quarters | 0.398; 30; 10 | Confirmed |
| RR78 +0.049 [+0.026, +0.073]; 51 to 66 wins in 1,800 | README in `data/round27_rr78_966000/`; wins 51 control, 66 treatment | Confirmed |
| Heart, Acorn and Vessel cleared in 11 of 114 RR78 encounters | 11 of 114 (control 8 of 100) | Confirmed |
| 5-12 Mac hours for 600-1,250 fresh deals | Scaled from Round 27's wall time (2,425 games in 8 h 10 min, about 297 games per hour), about 1,950-4,000 games is 6.5-13.5 h | Slightly low, same order |

**$39 against $27.** My round-1 note gave a median of $39 at exit 23; Sol gives $27-28. They are different rows and
populations, not an error: mine was the first eval row of all 198 firings, Sol's the last eval row of the 113 floor
stops. The floor stops start their firing at a median of $35 (quartiles $32-38) and end it at $27.

## What my own further checks add

5. **The rescuable pool is small.** The 85 floor-stop losses by boss:

   | Ante 8 Boss | Floor-stop games | Lost | Median chips / target of the losses | Losses at 75% or more |
   |---|---|---|---|---|
   | Amber Acorn | 19 | 19 | 0.18 | 0 |
   | Crimson Heart | 24 | 24 | 0.45 | 0 |
   | Violet Vessel | 24 | 23 | 0.34 | 1 |
   | Verdant Leaf | 33 | 16 | 0.67 | 7 |
   | Cerulean Bell | 13 | 3 | 0.79 | 2 |

   66 of the 85 losses are Acorn, Heart or Vessel, which need boards two to three times stronger (round-1 note, point
   3), and only one of those got within 75% of the target. A single joker trade will rarely rescue them. The realistic
   pool is the 19 Leaf and Bell losses, 9 of them near misses: about 0.5 to 1.1 points of the 1,800 games.
6. **Looks and buys draw on the same money.** 93 of the 113 floor stops had already rerolled once or twice (45 once,
   48 twice, 1 three times). With a $0
   floor and the cap of five per exit, the last-eval cash buys 3.1 more looks on average (1: 2, 2: 6, 3: 88, 4: 17
   firings; an upper estimate, see Reproduce), at Ante 8 prices of $5-11, and spending it all on looks leaves a median
   of $3. So a trade needs cash that
   looks would otherwise use. Effective extra looks with a purchase still affordable are about 1-2, not 3. That
   corrects my round-1 "8-12 more swaps per 1,800" (which assumed 2-4 looks) to about 4-8 at 3.7% per look, plus
   whatever the 39 reserve-blocked current offers yield. The 3.7% was measured with the $25 reserve on; the rate at $0
   is unknown and the pilot measures it. A late swap gained a win in 16 of 104 swap games at Antes 7-8 in Round 27 (`round27_result_opus_r1.md` finding 7), and 9
   of 17 games at exits 22-23. Forecast: **about +1 to +5 wins per 1,800 games (+0.06 to +0.28 points)**, capped by the
   pool in check 5.
7. **Sol's +0.5-point planning target does not fit that pool.** +0.5 points is 9 net wins per 1,800 games, so B1
   would have to rescue nearly every near miss. At a realistic +0.15 points and 0.25% paired discordance, the formula
   Sol uses (N80 = 7.85 sd² / effect², sd² = discordance / 3 for independent copies) gives about 2,900 deals, about
   8,700 control games, about 30 Mac hours. At +0.25 points and 0.4% discordance, about 1,700 deals and 17 Mac hours.
   The fresh stage is therefore conditional on the pilot, not assumed.

## Choice: B1, pilot-gated, for Round 28; LHF next

In wins, the two forecasts overlap: LHF +1.5 to +4 per 1,800 (my round-1 heuristic), B1 +1 to +5 (check 6). LHF is
larger in blinds and lifts every later late-game lever, and I still think it is the bigger structural fix. What decides
Round 28 is **the cost of finding out**, not the size of the lever:

- **B1's go/no-go is cheap and nearly exact.** Replaying the 113 recorded floor-stop forks on spent deals gives an
  exact pair per fork: same state, same boss, one firing changed, and its blind difference equals its win difference.
  That costs a few Linux hours and no Mac time, and it does not compete with shop26 Stage C for the long windows.
- **LHF's go/no-go sits behind a 1-2 day build and an honesty contract nobody has accepted.** Three premises in my
  round-1 note are still unread: what `structural_combos_v2` does with face-down cards (The House's first hand is all
  face down), the boss stream in `select.rs`, and whether the remaining-deck list under gate F is something a player
  can see in the real game. Any of them can change LHF's design or rule it out.
- **Build cost.** B1 is a scoped RRConfig change plus a reserve override at one trigger, inside code that has passed
  two rounds of checks. LHF is a new mode in the hand player.
- **Risk of a wrong result.** B1 diverges only inside the last shop and uses only shop information the player sees.
  Its downside is small but two-sided: cash has no later use once the last shop is left and the `cash_joker` stop
  protects Bull and Bootstraps, but a reroll changes the shop and draw randomness and Flash Card (in Round 27,
  rerolls without a swap gained 1 win and lost 2 in 312 games). The net-flip rule counts both directions. Its main risk is an unmeasurable fresh result, which the pilot gate handles.
- **Shared controls.** Both experiments use `LH2RR78AOa4` on fresh deals as the control. If B1 goes to fresh games,
  pin the control identity so LHF can reuse those control games in Round 29 instead of replaying them.

I would accept Round 28 ending at the pilot with no fresh games: a cheap, exact closure of a lever is worth having,
and it frees the Mac for LHF.

## Terms for the plan stage (not objections to the choice)

1. **Freeze the pilot's stop rule as a number before it runs:** net exact-pair win flips on the 113 spent forks
   (gains minus losses, three copies), together with the executed-trade count per copy. Proposal for the plan council:
   stop if net flips are below 3 (about +0.17 points at that block's exposure), or if the fresh N implied by the
   pilot's discordance exceeds the agreed Mac budget.
2. **Plan for the effect the pool supports**, about +0.15 to +0.25 points, not +0.5; size the fresh stage from the
   pilot's measured discordance.
3. **Proposal: if the pilot stops, Round 29 is LHF without a new design council.** Its facts work (the three unread premises
   above, plus a deal screen by boss) can run read-only in parallel with the B1 pilot.
4. Keep Sol's guards as written: the five-reroll cap per exit, one trade, the `cash_joker` stop, the same score check,
   and no use of future offers or hidden draws.

## Open objections

None to the choice. Terms 1-3 are for the plan stage to settle and freeze. My agreement on B1 does not depend on the
Sol seat accepting them, including the Round 29 proposal.

## Reproduce (no games; stdlib Python, nice 19, one core)

- Checks of Sol's claims and check 5: the firing definition above; for floor stops, `dollars`, `inel_reserve`,
  `firing_rerolls` of the last eval row; `won` from `runs.csv`; `chips / target` and `blind_key` from the Ante 8 Boss
  row of `blinds.csv.gz`.
- Check 6: per floor-stop firing, the next reroll price is the last logged reroll `price` at that firing plus 1, or
  $5 when the firing had no reroll (an assumption for those 19 firings; the log has 81 rerolls at $6 against 64 at $5,
  so some firings start above $5 and 3.1 looks is an upper estimate). Add looks while total rerolls stay at most five
  and cash covers the price.
- Check 7: N80 = 7.85 x (discordance / 3) / effect²; Mac hours from 297 games per hour.

RECOMMENDATION: B1 at the last shop before the Ante 8 Boss — Round 28 should give RR78 a $0 reroll floor and $0 trade reserve only where it stops on the floor at the last shop before the Ante 8 Boss, gated by an exact-pair replay of the 113 spent floor-stop forks with a frozen net-flip stop rule, with LHF (the hand player at the face-down-card bosses) as the proposed Round 29.
