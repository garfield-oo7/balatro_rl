# shop26 Stage C: next-step proposal for the Round 33 lever council (close-out, 25-26 Nov 2026)

Owner direction (Agam, 25 Nov, log row 03:31:23Z): keep shop26 Stage C and Round 32 separate until the Round 33 lever
council, and give the agentic (learned) shop a better try. This note is Stage C's input to that council. The council
decides; nothing here is launched.

Sources: `c1/c1_result.md`, `c2o/c2o_result.md` (both Sol AGREE), `closeout/failure_facts.txt` (descriptive, post hoc,
revised after the Sol trail review `advisor/shop26_stageC_closeout_trail_sol.md`), lab-notebook entries 61 (shop21,
rule R), 64 (shop25, rule RR) and 65 (shop26 Stage B, `shop26/stageB/records/`).

## What Stage C leaves

- **O (AO1 inside training): UNRESOLVED.** B_O -0.030 blinds, 95% CI [-0.181, +0.122], p 0.69, 15 against 15 copies.
  C1's +0.434 (three lineage pairs, deal-only interval) did not repeat. C1 found no buying change for O.
- **OT (O plus the copier teacher): buying changed, the teacher did not take.** OT bought more Blueprints and entered
  more blinds with a live Blueprint than P in all three lineages. The (took) line failed in all three.
- **Sizing.** The realised copy sd is 0.201 blinds, so 15 against 15 copies detects about 0.21 blinds at 80% power. A
  three-copy readout cannot carry a blinds claim (C1's +0.434 is the example).

## What the OT teacher measurements show (diagnosis order of prereg 5.1 step 4: implementation, then agreement)

1. **Implementation.** Greedy agreement on the fitting labels rose from about 0 at update 1 to 0.42-0.51 on Blueprint
   rows at update 195 in every lineage, so the teacher step moved the network toward its labels. The probe's
   saved-state check rebuilt every **probe** label's observation, mask and action table (ok in all lineages), and the
   bank loader's count and hash checks passed. Not checked: a label-by-label replay of the **fitting** bank. The
   implementation is not implicated by these checks; it is not verified end to end.
2. **Agreement on its own fitting labels at update 195** (after the teacher step; sale and buy rows pool Blueprint and
   Brainstorm): Blueprint rows 0.51 / 0.42 / 0.51; sale rows 0.36 / 0.27 / 0.45; buy rows 0.78 / 0.82 / 0.73. The
   logged cross-entropy (on each step's sampled batch, before the step) was 0.10-0.13 lower at update 195 than at
   update 175. The teacher made one 256-row step per PPO update, 195 steps in all.
3. **On held-out probe states at update 195**, the two factors of the (took) line: median P(K's sale) 0.045 / 0.025 /
   0.166 and P(Blueprint buy | after the sale) 0.35 / 0.58 / 0.54. A direct Blueprint buy on a free slot had median
   probability 0.33 / 0.68 / 0.60. K's exact sale is the weakest factor. A low probability for K's exact sale can
   coexist with a different workable sale; the probe does not measure that.
4. **After the switch-off**, over 196 more PPO updates, the probe probabilities fell: P(K's sale) 0.003 / 0.0006 /
   0.004 at the final checkpoint.

Hypotheses (not findings, not tested): the teacher under-fit the two-step sale-then-buy in 195 single steps; what it
taught did not persist once the teacher stopped. The data do not isolate the switch-off as the cause of the fall.

## How the learned shop behaves (C2-O, 60,000 games, the agent's own shop and hand play with AO1; P and O alike)

- **Losses concentrate at the Ante 4-6 Bosses**: Ante 5 Boss 21% of games, Ante 6 Boss 16-17%, Ante 4 Boss 11%. The
  losing blind reaches a median of 75-78% of its target at Antes 1-7 and 59% at Ante 8.
- **Cash accumulates.** Median cash entering a shop (P / O): Ante 4 $53 / $55, Ante 5 $76 / $78, Ante 6 $97 / $100,
  Ante 8 $153 / $155. Base interest is at most $5 a round, reached at $25; the largest one-round interest was exactly
  $5 in 87-88% of games and above $5 in 109 (P) and 112 (O) games. Visits that entered with $50 or more and bought no
  joker or planet and opened no pack are 35-38% of all Ante 4 visits, 53-55% at Ante 5 and 74-75% at Ante 8 (shop
  Tarot buys, not in that count, are about 0.01 per visit). No RedeemVoucher action in the 60,000 games, though the action is not masked out for the network (Round 30's plan used its index in the live mask, `round30_plan.md:88`; shop19 tracked the model's own redemptions, `rust_scripted_shop.py:2188`).
- **The board is usually full**: 77% (P) and 75% (O) of games end holding 5 jokers. Joker sales per visit fall from
  0.33-0.34 at Ante 4 to 0.11-0.12 at Ante 8, joker buys from 0.38-0.39 to 0.14-0.15.
- **Copiers stay rare**: of about 1,600 first eligible Blueprint offers per copy-deal and arm, the agent bought 32 (P)
  and 43 (O); about 76% were left at the shop exit and 21-22% rerolled away. Counting buys and pack picks, the agent
  acquires Brainstorm about 14-15 times as often as Blueprint.

These are descriptions. Idle cash is not shown to cost blinds: a visit with no good offer should buy nothing.

## Candidates, ranked

1. **Recommended: teach the learned shop score-checked upgrades, from rules R and RR.**
   - Rules R (one joker trade) and RR (rerolls, then R's score check) trade only when a whole-board score check says
     the board gets clearly stronger. At test time, on the fixed shop13c copies with scripted lookahead hand play,
     they added +0.340 (R over LH2AOa4, shop21) and +0.366 (RR over R, shop25) blinds per game, acting in Antes 4-6.
   - Hypothesis: at the learned agent's own (AO1C) shop exits in Antes 4-6, R or RR would often find a passing trade or
     reroll where the agent made none, and a teacher that shows those decisions, fitted to a held-out agreement bar and
     kept on long enough to persist under PPO, raises the learned agent's blinds with no scripted shop at test time.
   - First, a cheap same-state check (no training): replay R/RR's score check on a sample of recorded AO1C shop exits
     and count passing trades or rerolls the agent did not take. If they are rare, this lever has little room and the
     council should look elsewhere. Spending is a descriptive readout, not the mechanism; the mechanism is
     score-checked upgrades.
   - If it goes ahead: mechanism lines first (held-out agreement on each step of a trade, measured separately, and
     whether the agent finds a passing upgrade even when it differs from the teacher's exact action), then blinds
     with copies as the unit (15 against 15 detects about 0.21; more copies for a smaller forecast).
   - Never a reward term. Round 32's shop-records facts pass reads late shops under the scripted baseline; the council
     reads both before choosing.
2. **Not recommended as a blinds lever: a repaired copier teacher (OT v2).** Exposure is low: copier-buying games are a
   few percent of all games, and Stage B's scripted buy-and-keep moved all 15,000 scanned games by +0.049 blinds per
   game (forced purchase plus a sale bar, under AO2, on fixed copies). That is not a ceiling for a trained policy,
   which can change which shops it reaches and how it plays, but it suggests a gain far below what 15 against 15
   copies can detect. Worth it only as a cheap test of teacher design (agreement and probe lines) before candidate 1,
   if the council wants that.
3. **Drop: AO1 inside training (O) as its own lever.** UNRESOLVED with an interval reaching -0.18; C1 showed no buying
   change. AO1 is also not a baseline candidate until its own test passes (prereg 10).
4. **Training exposure** (Blueprint buys 1.3-1.6 per 100k steps) matters only if candidate 2 is chosen.

## Limits

- The failure facts are descriptive and read on deals the verdict already used. They help choose a lever; they do
  not measure one. They cover shop behaviour and outcomes; there is no entropy or critic diagnosis here.
- The AO1C copies play with their own shop and hand play, so about 14.6 blinds is not comparable to the LHF2RR78AOa4
  baseline (scripted lookahead hand play and RR78).
- The R and RR gains are incremental test-time comparisons against different controls, with LH hand play, in Antes
  4-6. They do not bound what a taught network will learn.
