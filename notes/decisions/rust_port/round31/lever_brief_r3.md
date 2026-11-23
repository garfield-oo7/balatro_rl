# Round 31 choice-of-lever council: round 3 brief (both seats; the last round)

Written 23 Nov 2026 by the Round 30 close-out thread. Read `round31/lever_brief.md`, `lever_brief_r2.md` and all four
notes `advisor/round31_lever_{sol,opus}_r{1,2}.md`. Repository root `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes`.

**This is round 3 of 3.** AGENTS.md "Autonomy": if the seats still disagree after this round, the thread takes the
more conservative option and logs why. The text below already takes the more conservative position wherever round 2
split (item 5 and item 6 follow Sol; item 3's cap follows neither exactly, see the note there). AGREE means you would
freeze a facts plan on exactly this text. DISAGREE only for an objection you consider blocking, with the exact
replacement; a preference is not blocking.

## Agreed in round 2 (both seats recomputed)

Exposure on spent 980000-980999 (LHF2RR78AOa4 world, matches all 3,000 committed pairs): 1,383 terminal last-hand
all-zero plays; **1,245** outside the LHF hidden path (`n_face_down > 0` or `m_size > 0`), on 729 deals, 399 / 427 /
419 by copy; all **152** Ante 8 Boss triggers remain. The "no loss" argument holds only conditionally: identical
prefix up to the first divergence, and a control that really loses there. Score-roll jokers (Misprint, Bloodstone,
Space Joker, Lucky cards) break the preview's certainty on about 27% of trigger boards. Both forecasts agree on the
central case: about 2.6 extra wins in 3,000 (+0.09 points), 1.8 of them at the Ante 8 Boss (a 1.2% save rate there);
Sol r1's +0.15 to +0.40 needs 3-8% there.

## The text to freeze a facts plan on

1. **Lever LD (Opus r2 item 1 text, with Sol r2's routing).** At every last-hand decision that LH v2 or LHF's plain
   path already routes (from Ante 4, the arm's own start), the rule acts in a trigger state: `hands_left == 1`; a legal
   discard under the actual mask and Bell's forced card; every searched option valued 0; and the best play below the
   remaining need. On a board where any score-roll stream (`misprint`, `lucky_mult`, `bloodstone`, `space`) is
   reachable, "below the need" uses the play's highest possible total; if the facts stage cannot compute that bound,
   such boards are excluded. Mr. Bones boards, the LHF hidden path and step-aside states (gates F and J, suppressed
   scores) are excluded. The Ante 8 Boss triggers are a separate readout. AO v1, LHF, RR78 and the three shop13c
   weights stay.
2. **The action (Sol r2 item 2, which Opus r2 also accepts as the card choice).** In a trigger state LD always takes
   one legal discard and never plays. It ranks a fixed, bounded set of mask-legal discard candidates by the mean capped
   score-to-need ratio of the best play after drawing replacements, from a fixed sample of draws from the public
   remaining pool; ties go to fewer cards discarded, then stable public slot order. Then normal LH runs again, and LD
   re-evaluates only if the new decision qualifies. Fixed work limits by sample count (never seconds); private,
   deterministic preview streams of its own; tests that the unseen pile order and the live RNG leave the choice
   unchanged and that the search leaves the live state and generators unchanged. Stop before the pilot if the facts
   stage cannot bound the cost or establish legality and public-only inputs.
3. **One spent-deal pilot on 980000-980999, capped at 8 active Mac hours** (Sol r2's 6 h cannot hold Opus r2's
   7.8 h price; 8 h covers it, and a stop rule covers the rest). The replay list comes from all archived pre-action
   candidate rows in the three-copy baseline, including rows from blinds the control cleared, as a superset where the
   archive lacks a live field (Sol r2). The checker compares each replay's first trigger row with the archive (Opus
   r2). Instrumented control reruns check action and state-hash identity on a fixed sample of trigger and non-trigger
   games; unplayed pairs count as zero only after showing that the screen cannot miss a first divergence. Cells play
   in Opus r2's order (win-after-clear rate: Ante 8 Boss, Ante 8 Big, Ante 8 Small, Ante 7 Boss, Ante 7 Big, ...). The
   pilot is repriced after a timed smoke; if the reprice exceeds 8 h, the pilot stops before starting. **An incomplete
   pilot supplies diagnostics only, and the go rule needs the complete pilot.** Readouts: saves, blinds and wins gained
   by cell and copy with distinct deals, paired losses, discards taken, failures, truncations, seconds per game and per
   trigger.
4. **Stop (validity) on any:** a paired loss in blinds or wins; an identity failure; an information leak; unresolved
   legality or timing; a first-trigger row that differs from the archived control row; a trigger on a random-roll
   board without a computed upper bound; two runs of the same LD replay (10 games) that differ. Log any control clear
   after a candidate trigger.
5. **Go to a fresh test (Sol r2, the more conservative): both** (a) a blinds result that supports an affordable fresh
   test at 80% planned power within 16 active Mac hours, charging all fresh controls, screened LD replays, skip checks,
   the offer log and overhead, with sensitivity to fewer saves, deal clustering and slower replay frozen in the facts
   plan; **and** (b) at least **9 net wins** in the 3,000 pilot games (+0.30 points), in at least 2 copies with no
   copy negative. If (a) passes and (b) fails, **adopt nothing**; the next facts pass is the shop-records capture.
   Reason (Sol r2): Round 29 gained +0.153 blinds per game and +1 net win in 3,000; a blinds-only confirmation of a
   gain this small does not move the project's goal. Both seats' central forecast (about 2.6 wins) makes a stop after
   the pilot the likely outcome; the pilot exists to measure the Ante 8 Boss save rate that separates the forecasts.
6. **Fresh test (if it runs):** primary the deal-paired blinds difference (copies averaged per deal), promotion on a
   positive lower 95% bound with every gate passed; paired wins a declared secondary, always with its interval and the
   gains and losses by deal and copy. Deals from 983000 upward inside the released block 983000-985999, reserving only
   the range used at the freeze; the `ROUND30_RESERVED` guard is lifted for exactly that range in the Round 31 build
   with its own test. A Round 31 LHF admission. LD in a new module; the pinned baseline rule files unchanged.
7. **Offer log:** on in both fresh arms only after an on/off spent-deal check shows identical actions, state hashes and
   outcomes; its cost counts in item 5(a). If identity fails, or LD stops at the pilot, offers are collected in a
   separate facts pass (which is also item 5's fallback).

## Your answer

Output, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round31_lever_sol_r3.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round31_lever_opus_r3.md`

First line exactly `AGREE` or `DISAGREE`. If DISAGREE, list only blocking objections with exact replacement text. Then
anything the facts plan must check that this text leaves out (non-blocking). Keep it short. Limits unchanged
(read-only; no commits, games or training; at most 2 cores; scratch under `/tmp/round31_lever_<seat>/`). End with one
line starting `RECOMMENDATION:`.
