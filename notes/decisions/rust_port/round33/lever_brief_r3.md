# Round 33 choice-of-lever council: brief round 3 (last round, both seats)

Written 26 Nov 2026 by the Round 33 thread. Same constraints and limits as round 1 (`round33/lever_brief.md`). Round 2
brief: `round33/lever_brief_r2.md`. This is the last round: if a seat still blocks, the more conservative text fixed
in round 2 is taken (now: T1 + T4 alone, Step 1 with no training committed; routing and the lever go to a new council
on Step 1's numbers).

Round 2 notes (read both): `notes/decisions/rust_port/advisor/round33_lever_sol_r2.md` (DISAGREE; ORDER teacher
first), `notes/decisions/rust_port/advisor/round33_lever_opus_r2.md` (DISAGREE; ORDER teacher first).

## Where the seats now agree

- Teacher first; **RRL is a facts step only in Round 33** (Opus withdrew the pilot: at its central +0.10 it needs
  about 65 copies per arm, about 42 Mac hours, over the cap; a pilot with a zero cutoff passes half the time at zero).
- Neither training route's central forecast is detectable within 30 active Mac hours (teacher +0.087 needs about 111-117
  copies per arm, 54-57 h, Sol; RRL +0.10 about 42 h, Opus). So Round 33 is a facts step with gates that can reopen
  the sizing.
- S3 and S4 accepted by both. Every training route needs its own pre-registration.

## What the coordinator checked

- shop25 Stage A (`rust_port/round25/stageA/readoutA.txt`): RRAO minus RAO +0.591 (CI +0.339 to +0.843), per copy
  +0.440 / +0.720 / +0.613. Confirmed (Opus's argument that rerolls carry value the current-shelf teacher never teaches).
- `RAO = dict(..., ao=True, rao=True)` exists (`scripts/rust_scripted_shop.py:113`); combining `rao` with
  `ao_antes=ANTES_AO1, s26c="rec"` is untested (both seats say so).
- Sol's native point: Stage C's scripted step accepts only `SwapJokersLeft` (`2c897faea:native/.../native.rs:190-233`).
  Relevant to RRL only; RRL builds nothing in Round 33.

## The synthesis to vote on (T1-T4)

**T1. Step 1 (no training; spent 939000-939999; the 15 Stage C P copies; one route build; three runs).**
- **(a) Shadow run** (Sol's text, round 2 S1): AO1C replay that never acts, matched to the C2-O record; R's
  current-shelf check at every Antes 4-8 exit before AO1; sale checked in the pre-sale policy mask and the buy in the
  post-sale mask on an isolated copy; first legal R pair per copy-deal on qualifying Ante 4-6 exits for the gate
  (Antes 7-8 descriptive); first fully scored negative exit per game kept. Allocation: slot-1 copy per lineage, 300
  hash-ordered deals each (200 fit + 100 probe). Cap 0.5 active Mac h, 0.5 GB.
- **(b1) RAO1C, the gating acting arm** (Opus's text, round 2 S1): AO1C plus `rao=True` (R alone, current shelf, Antes
  4-6, before AO1), all 15 copies x 1,000 deals. Identity: a game with no R trade equals its C2-O record throughout
  (timing fields dropped). Cross-check against (a) on the three slot-1 copies: first trade per copy-deal matches (a)'s
  first pass at Antes 4-6; any remainder explained before either run is read. Cap 2.5 active Mac h. Never cut.
- **(b2) RR78AO1C, facts only** (Opus's text): AO1C plus `rr78=True` (Antes 4-8), 15 copies x 939000-939499; prefix
  identity to C2-O up to RR78's first action; readouts as Opus lists (act rate, trades and rerolls, the difference
  against AO1C and against RAO1C, k=0 Ante 7-8 trades, undo rate, floor-stop share, RR seconds per game). Cap 1.5
  active Mac h; the first thing cut if the caps bind. Gates nothing.
- Wording (Sol): the acting differences are "the total effect of adding R (or RR78) to these fixed AO1C copies on
  these spent deals", not a ceiling on what a taught network would reach.
- Identity on/off on a few games per lineage on the run host before (a) and (b); stable host id pinned. A failed
  identity or cap leaves the affected readout unresolved. Total about 3.6-3.8 active Mac h, about 4.5 GB before
  `finalize_panel.py`; reprice from the identity batch.

**T2. Routing, written now. The teacher stops if any one holds** (the union of both seats' gates):
1. (a) gives fewer than 180 of 900 positive copy-deals, or any lineage has under 30 fit or 15 probe positives, or under
   15 fully scored negative probe exits (Sol).
2. (a) gives fewer than **264 of 900** confirmed positive copy-deals (Sol's affordability gate at the 30-hour cap).
   Missing scores that could change a stop make it unresolved, which stops.
3. The pooled (b1) effect, RAO1C minus AO1C over the 15 copies on 939000-939999 with equal lineage weights, has a
   **point estimate below +0.24 blinds** (Opus), reported with its copy-level SE.
4. Later, after a teacher spike prices its lanes, the size-specific gate (Opus's grid: b1 below mde(n)/0.5 at the n the
   cap allows), with the copy sd taken as the larger of Step 1's measured P spread and 0.228 (Sol's P-only, 1,000-deal
   value).

If the teacher survives 1-3, its mechanism screen (Sol round 1 "What comes after" 1) goes to its own pre-registration
and plan council; nothing trains in Round 33's Step 1. If it stops, Round 33 closes with Step 1's facts and the next
lever goes to a new council, which starts from (b2) and RRL's facts. RRL may be reopened only with a forecast that rests
on a measurement and reaches about +0.17 blinds (Opus). Whether RR's reroll decision can be labelled without hindsight
(Opus: it is computed from the current state) is for that later council.

**T3. S3 as both accepted it**: central forecasts are below detection within 30 active Mac hours for both routes;
Round 33 is a facts step; gates 2-3 are what can reopen the sizing.

**T4. S4 as both accepted it** (corrections 1-3; the pre-registration rechecks the deal ledger).

## What each seat writes

T1-T4: accept, or the minimal replacement text for an item you block, with the reason. Note anything in the other seat's
round 2 note you checked and found wrong. Keep it short: this round is a vote, not a new design.

Output, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/advisor/round33_lever_sol_r3.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/advisor/round33_lever_opus_r3.md`

End with exactly one line `VERDICT: AGREE` (T1-T4 as written, or with only non-blocking notes) or `VERDICT: DISAGREE`
(with replacement text).
