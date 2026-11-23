# Round 31 lever: council outcome (23 Nov 2026)

**Lever: LD, the last-hand dig.** When the hand player (LH v2, or LHF's plain path) faces its last hand with a legal
discard left and its own search scores every play at zero, it discards first instead of playing a hand it believes
loses. A facts plan comes next; no game is played before that plan's own council and freeze.

## How it was decided

Council of Sol (gpt-6.2-sol, xhigh, priority) and Opus (claude-opus-5-5, high), three rounds (AGENTS.md "Autonomy"):
- r1 (`round31/lever_brief.md`; `advisor/round31_lever_{sol,opus}_r1.md`): both seats named the same lever with
  different designs (Ante 8 Boss only and a win gate, against every last hand and a blinds measure).
- r2 (`round31/lever_brief_r2.md`; `..._r2.md`): scope agreed (1,245 eligible of 3,000 Round 29 games, all 152 Ante 8
  Boss triggers; both recounted); the go rule still split (Sol 9 net wins, Opus 6 wins for co-primary status only).
- r3 (`round31/lever_brief_r3.md`; `..._r3.md`): **Opus AGREE; Sol DISAGREE** on one blocking point: both score
  previews disable The Hook (`scripts/rust_score.py:561`, `:622`), and in live play The Hook's forced discards can raise
  the score (Blackboard after the last red held card goes, Raised Fist), so the preview does not bound the control's
  real score there. Opus r3 raised the same Hook gap, and money rolls (Bull, Bootstraps, Business Card, Reserved
  Parking, a Lucky card's money), as non-blocking facts checks. The thread checked the preview code: Sol's claim holds.
- After three rounds the seats still split, so **the more conservative option is taken**: the r3 text with Sol's
  replacement for items 1 and 4 (a stricter trigger, which can only make LD act less often), plus Opus r3's checks.

## The text the facts plan builds on

The round 3 brief's items 1-7 (`round31/lever_brief_r3.md`, "The text to freeze a facts plan on"), with these changes:

- **Item 1**, replacing the two sentences that start "On a board where any score-roll stream": *The public-information
  upper bound on the score of the play the control would execute must be below the remaining need. Use the ordinary
  preview only where the facts stage establishes that it bounds the live score. Where The Hook or a score roll
  (`misprint`, `lucky_mult`, `bloodstone`, `space`) can affect scoring, the bound must cover every possible roll or
  forced discard. Exclude the state if the facts stage cannot establish that bound.* (Sol r3.) The same rule covers
  money that a hand can earn and use in the same scoring (Bull, Bootstraps with Business Card, Reserved Parking or a
  Lucky card's money roll) if the engine scores it within the hand (Opus r3).
- **Item 4**, replacing "a trigger on a random-roll board without a computed upper bound": *a trigger without an
  established upper bound below the need for the play the control would execute* (Sol r3).
- **Facts-plan checks (Opus r3 and Sol r3, non-blocking):**
  1. the upper bound is at least the real total on all 334 archived triggers on random-roll boards;
  2. start the pilot only if the timed reprice is about 7 active Mac hours or less (margin under the 8 h cap, since an
     incomplete pilot gives diagnostics only);
  3. a numeric work limit for the dig's search (for example 10 worker-seconds per trigger);
  4. confirm that LHF's plain path means the same as LH by "every option valued 0";
  5. checker cases: a replay with the trigger suppressed equals the control exactly; a first trigger anywhere but the
     control's last decision of that blind stops the pilot;
  6. say which first-trigger fields the archive verifies directly; the instrumented controls carry the action and
     state-hash checks;
  7. every Mac launch runs the `pmset` power check first (AGENTS.md).
- **Expected outcome, said up front (Opus r3):** both seats' central forecast is about 2.6 extra wins in 3,000 (+0.09
  points), below the 9-net-win go gate, so the likely result is "adopt nothing, then the shop-records capture". The
  pilot exists to measure the Ante 8 Boss save rate (1.2% central against Sol r1's 3-8%), which decides it.

## Unchanged constraints

Joker reorder (AO v1) in both arms; AO2 out of the baseline; never a reward term; LD in a new module with the pinned
baseline rule files unchanged; a Round 31 LHF admission; the pilot on spent 980000-980999; any fresh test from 983000
upward inside the released block 983000-985999, reserving only the range used and lifting `ROUND30_RESERVED` for
exactly that range with its own test; the offer log in fresh arms only after an on/off identity check.
