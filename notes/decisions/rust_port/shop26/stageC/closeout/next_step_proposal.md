# shop26 Stage C: next-step proposal for the Round 33 lever council (close-out, 25-26 Nov 2026)

Owner direction (Agam, 25 Nov, log row 03:31:23Z): keep shop26 Stage C and Round 32 separate until the Round 33 lever
council, and give the agentic (learned) shop a better try. This note is Stage C's input to that council. The council
decides; nothing here is launched.

Every number below comes from `c1/c1_result.md`, `c2o/c2o_result.md` (both Sol AGREE) or
`closeout/failure_facts.txt` (descriptive, post hoc, sha256 in the log row of 15:34:36Z 25 Nov).

## What Stage C leaves

- **O (AO1 inside training): UNRESOLVED.** B_O -0.030 blinds, 95% CI [-0.181, +0.122], p 0.69, 15 against 15 copies.
  C1's +0.434 (three copies, deal-only interval) did not repeat. C1 found no buying change for O.
- **OT (O plus the copier teacher): buying changed, the teacher did not take.** OT bought more Blueprints and entered
  more blinds with a live Blueprint than P in all three lineages. The (took) line failed in all three.
- **Sizing.** The realised copy sd is 0.201 blinds, so 15 against 15 copies detects about 0.21 blinds at 80% power. A
  three-copy readout cannot carry a blinds claim (C1's +0.434 is the example).

## Why the teacher did not take (diagnosis order of prereg 5.1 step 4: implementation, then agreement)

1. **Implementation.** Evidence that the pipeline teaches the labelled rows: greedy agreement on the fitting labels
   rose from about 0 at update 1 to 0.42-0.51 on Blueprint rows at update 195 in every lineage; the probe's
   saved-state check rebuilt every used label's observation, mask and action table (ok in all lineages); the loader
   refused on any count or hash mismatch and did not refuse. Not checked: a label-by-label replay of the fitting bank
   against the game's action identities. The implementation is not ruled out, only not implicated.
2. **Agreement on its own fitting labels at switch-off (update 195).** Blueprint 0.51 / 0.42 / 0.51; the sale step
   0.36 / 0.27 / 0.45; the buy step 0.78 / 0.82 / 0.73; cross-entropy still falling (-0.10 to -0.13 over the last 20
   steps). The teacher made one 256-row step per PPO update, 195 steps in all.
3. **On held-out probe states at update 195**, the two factors of the (took) line: median P(sale) 0.045 / 0.025 /
   0.166 and P(buy | after the sale) 0.35 / 0.58 / 0.54. A direct Blueprint buy on a free slot was already likely
   (0.33 / 0.68 / 0.60). The sale step is the weak factor.
4. **After the teacher switched off**, PPO trained 196 more updates and the sale step fell to 0.003 / 0.0006 / 0.004.

Reading (inference, not a tested cause): the teacher under-fit the two-step sale-then-buy in 195 single steps, and
what it taught did not survive PPO once the teacher stopped. "Too few teacher steps" and "switched off too early" are
hypotheses for a design, not findings.

## How the learned shop fails (C2-O, 60,000 games, the agent's own shop and hand play with AO1)

- **Losses concentrate at the Ante 4-6 Bosses**: Ante 5 Boss 21% of games (P and O), Ante 6 Boss 16-17%, Ante 4 Boss
  11%. The losing blind reaches a median of 75-78% of its target at Antes 1-7 and 59% at Ante 8.
- **Money sits unspent.** Median cash entering a shop: Ante 4 $53-55, Ante 5 $76-78, Ante 6 $97-100, Ante 8
  $153-155. Interest is capped at $5 a round from $25 on (White Stake, no money voucher); 87-88% of games reach that
  cap at least once. Visits that entered with $50 or more and bought nothing (no joker, planet or pack) are 35-38% of
  all Ante 4 visits, 53-55% at Ante 5 and 74-75% at Ante 8. The agent bought no voucher in the 60,000 games.
- **The board is usually full**: 77% (P) and 75% (O) of games end holding 5 jokers. Joker sales per visit fall from
  0.33-0.34 at Ante 4 to 0.11-0.12 at Ante 8, joker buys from 0.38-0.39 to 0.14-0.15.
- **Copiers stay rare**: of about 1,600 first Blueprint offers per arm, the agent bought 32 (P) and 43 (O); about 76%
  were left at the shop exit and 21-22% rerolled away. Counting buys and pack picks, the agent acquires Brainstorm
  about 14-15 times as often as Blueprint.

The scripted shop rules R and RR, which trade a joker or reroll only when a whole-board score check says the board
gets clearly stronger, added +0.340 (shop21) and +0.366 (shop25) blinds per game to the fixed shop13c copies at test
time. They act exactly where this learned shop is idle: rich late shops on a full board.

## Candidates, ranked

1. **Recommended: teach the learned shop to spend, from the score-checked trade rules.**
   - Hypothesis: the learned shop leaves late money idle and rarely upgrades a full board. A teacher that shows rule
     R/RR's decisions at the agent's own shop states, and stays on long enough to fit and to survive PPO, raises the
     learned agent's blinds with no scripted shop at test time.
   - Mechanism lines first: held-out agreement on each step of a trade (sale, buy, reroll) separately; the share of rich
     Ante 4-8 visits with no purchase; spending per visit. Then blinds with copies as the unit (15 against 15, about
     0.21 detectable; more copies if the forecast gain is smaller).
   - Carry OT's lessons into the design: fit to a held-out agreement bar instead of a fixed 195 steps, keep a teacher
     term on (or anneal it) instead of switching off at +500k, and probe each decision step on its own.
   - Never a reward term. Round 32's shop-records facts pass reads the same late shops under the scripted baseline;
     the council should read both before choosing.
2. **Not recommended as a blinds lever: a repaired copier teacher (OT v2).** Even fully learned, the copier stratum is
   small: Stage B's scripted buy-and-keep added +0.049 blinds per game over all games (entry 65), far below what 15
   against 15 copies can detect. Worth it only as a cheap test of teacher design (agreement and probe lines), if the
   council wants that before candidate 1.
3. **Drop: AO1 inside training (O) as its own lever.** UNRESOLVED with an interval reaching -0.18; C1 showed no buying
   change. AO1 is also not a baseline candidate until its own test passes (prereg 10).
4. **Training exposure** (Blueprint buys 1.3-1.6 per 100k steps) matters only if candidate 2 is chosen.

## Limits

- The failure facts are descriptive and read on deals the verdict already used. They choose a lever; they do not
  measure one.
- The AO1C copies play with their own shop and hand play, so about 14.6 blinds is not comparable to the LHF2RR78AOa4
  baseline (scripted lookahead hand play and RR78).
- The R and RR gains are test-time numbers for the fixed shop13c copies, with LH hand play; they bound what a scripted
  shop added there, not what a taught network will learn.
