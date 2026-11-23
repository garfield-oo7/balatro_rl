DISAGREE

# Round 31 choice of lever: Opus seat, round 2 (23 Nov 2026)

Seat: Opus 5.5 (claude-opus-5-5, high). Brief: `notes/decisions/rust_port/round31/lever_brief_r2.md` at round30 head
5feeefb7b. Read-only. I made no code edits, commits, games or training runs. Diagnostics ran as one standard-library
Python process at `nice -n 10`, over the Round 29 Stage B archive (the same LHF world as round 1, rebuilt by
`/tmp/round31_lever_opus/load.py`, which asserts all 3,000 outcomes against `data/round29_lhf_980000/pairs.csv`). New
scripts for this round: `recon_r2.py`, `digbench.py`, `randex.py`, `randex2.py`, `preview_check.py`,
`preview_check2.py` and `poisson.py`, all in `/tmp/round31_lever_opus/`.
**(script)** marks a number recomputed this round.

The disagreement is narrow. I accept the lever, the scope and the shape of the plan. I disagree on four points:
1. **"No loss" is not true as written.** A joker that rolls the hand's total (Misprint, Bloodstone, Space Joker) sits
   on 27% of trigger boards. On those boards the preview does not prove that the baseline's play loses. Item 1 needs a
   bound or an exclusion.
2. **Item 2 leaves the action open.** It should fix one action now. Gating the discard on "independent samples
   support it" only gives up saves: at a true trigger, the play is a sure loss.
3. **Item 3's cap does not cover its own scope.** It needs a play order.
4. **Item 5 needs a stated N_w and one answer for the (a)-pass, (b)-fail route.**

Paste-ready replacements follow. Items 4 and 7 add only short clauses.

## The monotone ("no loss") argument

**The argument.** Take a trigger state: one hand left, a legal discard, every searched option valued 0, and the best
play scoring below the remaining need. If scoring is deterministic, the baseline's play loses the blind and ends the
game. Mr. Bones is the only joker in these runs that survives a lost blind. So the treatment can differ from the
baseline only in games the baseline is about to lose. Blinds beaten can then only stay equal or rise, and wins can only
rise. This needs three things.

**1. Deterministic replay up to the trigger.** This holds in the code. LH v2 seeds its sampled draws with
`np.random.default_rng([LH_SEED, k])` and its score previews with an independent NOPEEK seed span,
`seed_base(LH_SEED, k)`. `k` counts the game's LH calls (`scripts/lookahead_hand_rule.py:380-395`). The LHF plain path
runs inside the same `rng_context("independent", seed_base(LH_SEED, k))` (`scripts/lhf_rule.py:809-810`), seeds its
draws with `[LH_SEED, k]`, and uses `honest_best_play` and the same tie to play (`lhf_rule.py:689-717`). Its search
class is `LHFLook`, not `LookaheadV2`; the facts stage confirms that its all-zero state means the same thing. The LHF
hidden path (taken when `n_face_down > 0` or `m_size > 0`, `lhf_rule.py:781`) uses its own seed stream. No wall
clock enters a choice. A new rule that runs only after LH's own search has returned all zeros changes nothing before
the trigger. Two conditions apply:
- the dig's own samples use a separate seed stream;
- its work cap is a count of samples or nodes, never seconds. A seconds cap would not break the prefix, but it would
  make the treatment game impossible to reproduce.

**2. The same state at the trigger.** This holds if the treatment logs its first trigger row (step, k, need,
best_score, hands_left, discards_left, seeds) and the checker compares that row with the archived control row. That
makes the identity check part of every pilot replay, not a separate rerun.

**3. The baseline's play really loses.** This fails on random-roll boards. Previews run in the "independent" RNG mode:
every preview board draws its rolls from a fresh RNG built from a NOPEEK seed, not from the live game
(`scripts/rust_score.py:139-163`). The streams that change a hand's total are `misprint`, `lucky_mult`, `bloodstone`
and `space` (`SCORE_ROLL_KEYS`, `rust_score.py:83`). On such a board, a preview below the need is one sampled roll, not
a bound. The real roll can clear, and the treatment would then have discarded a winning play. The archive confirms it.
I compared each trigger row's `best_score` with the real total of the blind's last played hand **(preview_check2.py)**:

| Plain-path triggers | Real total equal to preview | Real higher | Real lower | Real total ≥ need |
|---|---:|---:|---:|---:|
| No roll joker on the board (911) | 907 | **0** | 4 (all at The Hook) | 0 |
| Roll joker on the board (334) | 45 | **131** | 158 | 0 |

On boards with no roll joker the preview never understated the real total. The 4 lower totals are all at The Hook,
which discards held cards when a hand is played, and a lower real total only makes the loss surer. On roll boards the
real total was higher than the preview in 131 of 334 triggers. None reached the need, but nothing in the code prevents
it. Board counts **(randex2.py)**:

| Item | Count |
|---|---:|
| Ante 5+ blind entry boards with Misprint, Bloodstone or Space Joker | 4,352 of 16,375 (26.6%) |
| Triggers on such a board | 379 of 1,383 (27%; 24 of the 152 at the Ante 8 Boss) |
| Of those, on the LHF hidden path (excluded anyway) | 45 |
| Random-roll triggers that LD would otherwise keep | 334 of the 1,245 plain-path triggers |
| Of the 340 roll triggers with no face-down card, best play at 0.8 of the need or more / 0.6 or more | 4 / 32 |

The trigger share matches the base rate, so the count is not an artifact of the match. Lucky cards are not logged at
the trigger (`entry_board` holds jokers only), so the board count misses them. A played Lucky card would show as a
higher real total on a no-roll board, and there were none of those in 911. In the archive none of the roll triggers
cleared
(0 of 1,383 non-Bones triggers cleared, round 1). With most best plays far below the need, a top Misprint roll (+23
Mult) rarely closes the gap. So the risk is small, but it is not zero. The fix is cheap. On a random-roll board, the
trigger requires the play's **highest possible total**, with every reachable roll at its maximum, to fall short of the
need. `rust_score.py:374-462` already lists the roll streams a play can reach and bounds the Lucky roll count. If the
facts stage cannot build that bound, exclude random-roll boards. That costs 334 of 1,245 triggers.

**Both dig designs.** The argument holds for both, because both act only at the trigger. Whatever happens after the
trigger, the baseline game is already over. Joker side effects of discarding (Green Joker, Ramen, Burnt Joker, Trading
Card, Castle, Hit the Road, Faceless, Mail-in Rebate) change only the treatment's later game. Sol's support gate does not
change the sign. It only lowers exposure, because where it declines to discard, the rule plays exactly as the baseline
does.

**Scope wording.** The arm routes LH only from Ante 4: `LHF2RR78AOa4` has `lh_var=(8, 2, 4, False, 8)`
(`scripts/rust_scripted_shop.py:132`). The earliest trigger is at Ante 4 **(preview_check.py)**. Full split of the 1,383:
Ante 4 Big 7, Ante 4 Boss 48, Ante 5 Small 4, Ante 5 Big 19, Ante 5 Boss 232, Ante 6 Small 2, Ante 6 Big 108, Ante 6
Boss 395, Ante 7 Small 8, Ante 7 Big 150, Ante 7 Boss 241, Ante 8 Small 1, Ante 8 Big 16, Ante 8 Boss 152. The brief's
parenthetical (395, 150, 241, 152, other 105) sums to 1,043; it leaves out Ante 5 Boss 232 and Ante 6 Big 108. "Every blind's last hand" must mean "every last-hand decision the LH and LHF routing
already takes". A version that also routes earlier antes changes the prefix and voids the argument.

## Synthesis items

### Item 1: reject; replacement

> **Lever LD.** At every last-hand decision that LH v2 or LHF's plain path already routes (the arm's own start ante), the rule
> acts in a trigger state: `hands_left == 1`; a legal discard (under the actual mask and Bell's forced card); every
> searched option valued 0; and the best play below the remaining need. On a board where any score-roll stream
> (`misprint`, `lucky_mult`, `bloodstone`, `space`) is reachable, "below the need" uses the play's highest possible
> total. If the facts stage cannot compute that bound, such boards are excluded. Mr. Bones boards, the LHF hidden path
> (`n_face_down > 0` or `m_size > 0`, `lhf_rule.py:781`) and step-aside states (gates F and J, suppressed scores) are
> excluded. The pilot reports the Ante 8 Boss triggers separately. Exposure on 980000-980999 is 1,245 plain-path
> triggers, 334 of them on random-roll boards (`preview_check2.py`).

### Item 2: reject; replacement

> **The dig's action, fixed now.** In a trigger state, LD always takes a legal discard and never plays. The play there
> is a sure loss, so any legal discard is at least as good, and no support check gates the choice. Which discard:
> candidates are LH v2's keep sets (`keep_sets_v2`). They are ranked by a bounded continuation over the public view
> only (`player_view_v2`: the scrubbed, sorted remaining pile, never the true draw order). The continuation samples
> draws on its own seed stream, disjoint from LH's `[LH_SEED, k]` and NOPEEK spans. It then digs to the end of the
> remaining discards with a fixed greedy keep rule and scores whether the best play reaches the need. It uses a fixed
> sample count and a fixed node cap, both counts and never seconds. Ties break by the mean of min(1, best play / need),
> then by fewer cards discarded. If every candidate scores 0, the rule discards the cards outside LH's best play. At
> the next decision LH runs as usual, and LD applies again if the state is again a trigger. Facts check, on fixtures:
> - the action is legal under the mask and the forced card;
> - reordering the true unseen pile leaves the action unchanged;
> - the 99th-percentile cost per trigger is at most 10 worker-seconds on the Mac.
>
> If any check fails and cannot be fixed, stop. The continuation's sampled clear chance is logged at each trigger and
> compared with the realised clears as a readout. It never gates the action.

Why not "Sol's or Opus's, whichever the facts show": the two designs differ only in how a discard is ranked and in the
support gate. The ranking above is Sol's bounded continuation. The support gate gives up saves and adds no safety. So
nothing is left for the facts stage to choose between, only checks to pass.

### Item 3: reject; replacement

> **One spent-deal pilot** on 980000-980999, capped at **6 active Mac hours**, in this order:
> 1. Identity: 30 instrumented control reruns spread across cells, and 60 hash-chosen non-trigger games played in the
>    LD arm. About 0.3 h.
> 2. LD replays of trigger games by cell, in order of the share of games that win after clearing that blind: Ante 8
>    Boss (152), Ante 8 Big, Ante 8 Small, Ante 7 Boss, Ante 7 Big, Ante 7 Small, Ante 6 Boss, then the remaining cells
>    by the same share, hash order within a cell.
>
> Each replay logs its first trigger row, and the checker compares it with the archive. The pilot stops at the cap
> between games. Readouts: saves, blinds gained and wins gained by cell and by copy, with distinct deals; paired
> losses; discards actually taken; failures and truncations; seconds per game and per trigger. Cells the cap cuts are
> listed as not run. They count 0 toward the win and blinds projections, so those are floors.

Why the order: round 1 priced all trigger replays at about 5.6 h (1,383 games at 123.4 s each, W = 12, f 1.42). Without
the hidden-path triggers it is 1,245 games, about 5.0 h. That price leaves out the dig's own cost, saved games that
play on, and the identity games. With Sol's allowance of up to +60 s per replay, the full set prices at about 7.5 h, and
about 7.8 h with the identity games. So 6 h may not cover every cell. The order puts the cells with the most wins per
save first (win after a clear: Ante 8 Boss 1.0, Ante 8 Big 0.308, Ante 8 Small 0.278, Ante 7 Boss 0.274, Ante 7 Big
0.149, Ante 7 Small 0.111, Ante 6 Boss 0.107; `recon_r2.py`). A cut then removes the least decision-relevant games. If the Mac is unavailable, the same order runs on
Linux, at about three times the wall time.

### Item 4: accept, with additions

Accept, and add to the stop list:
- a first-trigger row in an LD replay that differs from the archived control row;
- a trigger on a random-roll board without a computed upper bound;
- a pair of LD replays of the same game, run twice (10 games), that differ.

Any paired loss stays a stop, with no "noise" exception. With the item 1 exclusions in place, a loss is a defect.

### Item 5: reject; replacement

> **Go to a fresh test** if the pilot shows:
> - (a) at least 10 saved trigger blinds, and a pooled blinds gain whose fresh test at 80% power fits in 16 active Mac
>   hours, using the pilot's observed deal-level spread and measured cost;
> - every validity gate passed.
>
> **N_w = 6** gained wins in the pilot's games, on at least 5 distinct deals and in at least 2 copies (+0.20 points).
> Losses are a gate failure, so net equals gained. N_w sets the fresh test's primary (item 6). It does not gate going.
> If (a) passes and the pilot has fewer than N_w wins, run a **blinds-only fresh test**, with wins a declared
> secondary reported with an interval. This choice does not change if the offer log fails its identity check. Only the
> block size changes: with the log, the block is sized up to the 16 h cap so that the control arm doubles as the shop
> capture; without it, the block is the blinds-powered N, and the capture runs as a separate pass on spent deals on
> Linux. If (a) fails, adopt nothing and write the pilot up as facts.

Why 6 and not 9. N_w should measure size, not just sign. Under a verified no-loss rule, any gained win already proves
the sign, so "the interval excludes 0" is nearly automatic and makes a poor threshold. Six wins of 3,000 is +0.20
points. That is the effect size where a block within the cap can read wins usefully. Six also separates the two
forecasts (Poisson tails, `poisson.py`):

| Forecast (wins per 3,000, broader scope) | P(≥ 4) | P(≥ 6) | P(≥ 9) |
|---|---:|---:|---:|
| Opus: 2.7 | 0.29 | 0.06 | 0.002 |
| Sol's low end with my other-cell wins: 5.5 | 0.80 | 0.47 | 0.11 |
| Sol's midpoint: 9.3 | 0.98 | 0.90 | 0.58 |

These tails are optimistic, because saves cluster by deal: the 152 Ante 8 Boss triggers sit on 107 distinct deals
(`randex2.py`). Hence the distinct-deal floor. Sol's 9 was sized with Round 29's deal-level SD of 0.041, which includes
two-way win swaps. With no losses, the win SD comes from the gain count alone, so a smaller count is readable.

Why a blinds-only test rather than nothing when (b) fails:
- With the exclusions, LD's sign is certain, and it becomes part of the baseline that every later round inherits.
  Adopting nothing leaves a known losing tie in the baseline.
- The fresh control arm costs about 10 h at 1,000 deals, and it is needed anyway as the shop-offer record that Round
  32's levers depend on. LD's own marginal cost is the treatment half, about 5-8 h.
- No other lever is ready for the Mac until the shop capture exists.

### Item 6: reject in part; replacement

> **Fresh primary:** the deal-paired blinds difference (the mean of the three copies per deal, then the mean and a 95%
> interval across deals), with the no-loss gate. The win difference is a **co-primary only if the pilot met N_w**.
> Otherwise it is a declared secondary. Either way it is reported with its interval, its gained deals and an exact
> count interval. Adoption rests on the blinds reading (HELPS when the interval's lower end is above 0 and every gate
> passes). A co-primary win reading carries its own label. N is the larger of the blinds-powered and, if co-primary,
> wins-powered sizes, capped at 16 active Mac hours. Deals: the first N of **983000-985999**, starting at 983000. Its
> Track D rescan and its voucher and boss lists are on file (`round30/facts/block_rescan_freeze.md`), and it does not
> overlap Stage C's blocks. Only the used range is reserved at the freeze. The Round 31 build lifts the
> `ROUND30_RESERVED` / `ROUND30_HELD` guard for that range only, with its own test. A Round 31 LHF admission route. A
> new module (for example `scripts/ld_rule.py`) subclasses the LH v2 and LHF hands. `lhf_rule.py` and
> `lookahead_hand_rule.py` are not edited, so the baseline arm keeps its pinned `module_sha256` and `config_v2`.

What I changed: I named the block and tied the co-primary choice to N_w. The rest is the synthesis text.

### Item 7: accept

Accept as a rider, not a separate facts pass. The identity check runs in the facts stage on about 30 spent deals, on
the Mac and on Linux, with the log on and off. It must show identical games and identical seed use: the log must read
only the snapshot the step already took (`shop_offers`, `rust_scripted_shop.py:1462-1471`, `:1786`). The facts stage
also prices the log's rows and storage per 3,000 games. If the check fails, the log is off in both arms, and the
capture runs as alternative 2 on spent deals on Linux.

## Recomputation: my win forecast against Sol's

The two forecasts differ almost entirely in **one number: the save rate at the Ante 8 Boss**. Recomputed with my round-1
cell rates **(recon_r2.py)**:

| | Opus r1 | Sol r1 |
|---|---|---|
| Ante 8 Boss save rate | **1.2%** (implied: 1.8 saves of 152, from per-cell rates) | **3% to 8%**, uniform over all 152 |
| Ante 8 Boss wins per 3,000 | 1.8 | 4.6 to 12.2 |
| Wins from other cells | 0.96 (0.86 plain, 0.10 face-down, which LD excludes) | not counted (Ante 8 Boss scope) |
| Total, win points | 2.7 wins, +0.09 | +0.15 to +0.41 |

**Why my Ante 8 Boss rate is lower.** I split the 152 triggers by reach: the remaining need against the best single
hand the same game scored in this blind or the two before it. The split **(recon_r2.py)**:

| Discards left | Need ≤ best recent hand | Need ≤ 1.5 x | Further |
|---|---:|---:|---:|
| 1-2 | 7 | 8 | 6 |
| 3 or more | 7 | 18 | **106** |

I gave the "further" cell 0.3%. 112 of the 152 triggers (74%) sit there, and 55 of the 152 are Violet Vessel. My other
cells run from 1.5% to 8%. Sol's low end, 3% of 152, means about 4.6 saves. It is reached only if:
- the dig saves about 11% of the 40 nearer triggers and none of the far ones; or
- it saves about 4% of the far ones, even with none of the nearer ones.

Sol's 8% (12.2 saves) needs about 20% of the 40 nearer triggers plus 4% of the 112 far ones. Under the broader LD scope, my other-cell wins (about 0.96, or 0.86
without face-down) add to either forecast. That gives 2.7 wins (mine) against about 5.5 to 13.1 (Sol's Ante 8 Boss
rates plus my other cells): **+0.09 against +0.18 to +0.44 points**. The broader scope adds about +0.03 points to
either seat's view and does not settle the gap.

**The archive cannot settle it.** No record shows a discard from an all-zero last-hand state, because the tie always
went to play. The closest rows point both ways:
- **Against Sol's range:** where LH's own estimate was above 0 and at most 0.05, it cleared 0 of 30 blinds (round 1,
  `calib.py`).
- **Not evidence for either:** when LH did discard at the first last-hand decision with its best play below the need,
  it cleared 45% to 72% of blinds in every cell. For example, 40 of 60 with 3 or more discards and the best play under
  0.3 of the need **(digbench.py)**. LH discarded there because its search saw a positive line, so these rows are
  selected by that search. They do not estimate a save rate in all-zero states.

My 1.2% fits the thin calibration row better. Sol's range is a sensitivity "if it works", and Sol says so. The pilot
measures this rate directly, at its first and cheapest step (the 152 Ante 8 Boss replays come first in item 3). N_w = 6
is set where the two forecasts part.

RECOMMENDATION: Adopt the synthesis with items 1, 2, 3, 5 and 6 replaced as above (LD at every routed last-hand decision with an upper-bound trigger on random-roll boards, one fixed always-discard action ranked by Sol's bounded continuation, a 6 h pilot played Ante 8 Boss first, N_w = 6 setting the fresh primary but not gating it, and a blinds-only fresh test on 983000-985999 if the pilot's blinds gate passes and its wins fall short), and items 4 and 7 accepted with the added identity and offer-log checks.
