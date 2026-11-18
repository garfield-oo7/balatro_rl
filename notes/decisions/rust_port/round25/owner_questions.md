# Round 25: owner questions, round 1 (asked 19 Nov 2026, about 04:50 SGT)

Facts: `facts/facts.md` (records and Round 24's saved shop states only; no games). Advisor: the built-in advisor tool
(Fable) reviewed the facts; its three blocking fixes are in. Answers are recorded under each question.

## Decision needed
1. **Lever (blocking).** A: score-checked rerolls, rule R that spends the spare money above $25 on rerolls and checks
   every new offer (recommended). B: a stronger hand player. C: score-checked packs or vouchers. D: two moves per exit,
   no rerolls.
2. **Offline pass or games (blocking).** A: games right away, shop21's two stages: a short Stage A on the cheap hand
   player, then Stage B on the reference (recommended). B: first an offline reroll pass on the saved shop states.
3. **Antes (refining).** A: Antes 4-6, as R, so rerolls are the only change (recommended). B: Antes 3-7.
4. **Reroll budget (refining).** A: reroll while $25 plus the next reroll's price stays, at most 5 per exit
   (recommended). B: no cap above the $25 floor. C: a fixed 2 per exit.
5. **Scorer (refining).** A: R's one-hand score check, unchanged (recommended). B: Round 24's clear-rate estimate.
6. **Round 24 storage (blocking for the clean-up only).** A: approve steps 1-2 now (compress, archive on Linux, copy
   1's raw files to the Mac backup); keep both job copies until the Round 25 plan says it needs nothing from them; and
   move the Mac's copy 2-3 originals into the Mac backup instead of deleting them (recommended). B: approve the list as
   written. C: wait.

## Reasons

**Q1. Lever.** The agent dies rich: median $62 left at an Ante 5 loss and $78 at Ante 6. At Antes 5-6 shop exits it
holds $39-57 above the $25 interest cap, enough for about 5 rerolls, and it stops rerolling with that money unspent.
So the economy already funds more options; earning more is not the lever (C's money side is out). Unscored spending
failed every time on these copies (vouchers -0.010, Planets, xMult buys and the owner's habits within noise or
worse), and the agent resells rule buys. The one confirmed shop gain, R (+0.340), checks every trade with a score.
Option A keeps R's check and gives it more to choose from: each reroll shows two new jokers, and per offer a clear-rate
gain of 0.10 or more is not rare on boards that are neither hopeless nor safe (11-22% of offers, rough). B has
confirmed gains behind it (+0.307, +0.160), but the facts show LH already plays about as well as the greedy estimate
on these boards, and 35% of Antes 4-6 losses are boards that almost never clear. D adds a second sale on a full board
from the same two offers; Round 24 found one move rarely helps, so a second from the same pool is weaker than new
offers.

**Q2. Offline pass or games.** An offline reroll pass would cost about 30-280 s per exit and move set on one Linux core
(Mac 2.6-3x faster) and still could not show resales, compounding over later antes, or how the agent reacts. Round 24
showed an offline pass can end in "little to act on" after a day of work. A game test measures blinds beaten
directly. shop21's pattern fits: Stage A on the AO hand player (150 fresh deals x 3 copies x 2 arms, about 30 min on Linux, as shop22) checks that
the rule fires and spends sensibly; Stage B on LH2RAOa4 vs the new arm on fresh deals is the verdict (shop21 took about
7 h on the Mac for 450 deals x 3 copies x 2 arms). The rule's own scorer adds about 0.26 s per firing, small against
about 96 s per LH game.

**Q3. Antes.** Keeping R's Antes 4-6 makes rerolls the single change against the reference, so a result says what
rerolls did. Ante 7 holds 233 losses, mostly near misses (median 0.75 of the target); it is the natural next step if A
helps.

**Q4. Reroll budget.** The $25 floor keeps the full $5 interest. A cap of 5 matches the median the spare buys and
bounds the time per exit. No cap risks spending money that later shops need; the facts show the money climbs
unspent, but a rule that spends it all has not been tried.

**Q5. Scorer.** R's one-hand check costs 0.26 s per firing and is the one confirmed. Round 24's clear-rate estimate
costs about 30 s per exit on Linux, too slow to call after every reroll in a game, and picked only modestly better
trades (6.3% vs 4.4% of resource fights).

**Q6. Round 24 storage** (`notes/decisions/round24/retention.md`). Removal waits for you. Step 3 as written would remove
the Mac's copy 2-3 originals once Linux holds its copies, which leaves those raw files with one copy only (Linux
`archive/round24/`). The recommended variant moves them into the Mac's `~/balatro_backup/from_linux/round24/` instead,
so every raw file keeps two copies. The saved shop states also feed any later offline pass, so the Linux job copy stays
until the Round 25 plan says it needs nothing from it (then about 4 GB is freed on each machine).

## Answers

- 19 Nov about 06:10 SGT, owner: "MacBook will be home till 2 pm, continue work as you are here." Taken as the go-ahead
  on the recommendations for Q1-Q5: **Q1 A** (score-checked rerolls), **Q2 A** (games, two stages), **Q3 A** (Antes 4-6),
  **Q4 A** ($25 plus the next reroll's price stays, at most 5 per exit), **Q5 A** (R's one-hand check). The Mac may run
  jobs until 14:00 SGT 19 Nov without the power check; after that the power rule applies.
- **Q6 (storage): not answered.** Nothing is moved or removed until the owner approves explicitly.
- Same time, owner: new threads for this project launch on Opus 5.5 at high reasoning effort (added to `AGENTS.md`).
- 19 Nov about 06:20 SGT, owner: "Recommended approach for all questions." So **Q1-Q6 all A**. Q6 A: Round 24 storage
  steps 1-2 now (finalize the three replays, move replays, analyses, smoke and logs to Linux `archive/round24/`; copy
  copy 1's replay and analysis to the Mac `~/balatro_backup/from_linux/round24/`, sha256 checked); the Mac's copy 2-3
  originals are moved (not deleted) into that same Mac folder; both job copies stay until the Round 25 plan says it
  needs nothing from them.
