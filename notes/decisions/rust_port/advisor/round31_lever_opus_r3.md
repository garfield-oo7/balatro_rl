AGREE

# Round 31 choice of lever: Opus seat, round 3 (23 Nov 2026)

Seat: Opus 5.5 (claude-opus-5-5, high). Brief: `notes/decisions/rust_port/round31/lever_brief_r3.md` at round30 head
9e00e988e. Read-only: no code edits, commits, games or training. Nothing ran beyond `grep` and `sed`. The advisor tool
(Fable) was consulted once before writing. I checked each of its points against the code.

I would freeze a facts plan on exactly this text. Round 2 split on N_w (6 against 9), on whether N_w gates the decision,
and on running a blinds-only fresh test when the win count fails. Those are preferences, not blocking objections. The
brief settles them by the conservative rule. For the record, I still prefer N_w = 6 as a sizing input rather than a
gate. Item 5's text is coherent as written: the pilot measures the Ante 8 Boss save rate that separates the two
forecasts, and with a central forecast near 2.6 wins its likely outcome is "adopt nothing, go to the shop-records
capture". The plan should say that outcome out loud when it is frozen.

## Premises checked this round

- The arm routes LH from Ante 4: `LHF2RR78AOa4` has `lh_var=(8, 2, 4, False, 8)` (`scripts/rust_scripted_shop.py:132`).
- The score-roll streams are `SCORE_ROLL_KEYS = {misprint, lucky_mult, bloodstone, space}` (`scripts/rust_score.py:83`).
- The LHF hidden path is `n_face_down > 0 or m_size > 0` (`scripts/lhf_rule.py:781`).
- Block 983000-985999 is `ROUND30_RESERVED` (`rust_scripted_shop.py:468`). `lever_brief.md:122` records it as released
  unplayed by Round 30. It is separate from `ROUND30_HELD` (953000-955999).
- The counts add up: 399 + 427 + 419 = 1,245; Sol r2's table sums to 1,383 and 1,245; 9 of 3,000 is +0.30 points.

## Non-blocking: what the facts plan must check that the text leaves out

1. **Two more ways the real total can beat the preview.** Item 1 bounds only the four roll streams. The code names two
   more cases that can change a hand's total. Both need a "bound or exclude" rule, the same as the roll streams.
   - **Money rolls feeding a dollars joker.** `DOLLAR_JOKERS = {j_bull, j_bootstraps}` (`rust_score.py:270`) scale with
     money. Business Card, Reserved Parking and a Lucky card's money roll (`lucky_money`) are chance rolls
     (`CHANCE_JOKERS`, `CONSTANT_ODDS`, `rust_score.py:259-264`). In the real game, money earned earlier in a hand
     counts toward Bull and Bootstraps in that same hand. The facts stage checks whether the engine does this. If it
     does, the bound includes those rolls at their maximum whenever Bull or Bootstraps is on the board.
   - **The Hook raising a held-card effect.** The Hook discards two random held cards before scoring
     (`mismatch_reasons`, `rust_score.py:921`). With Raised Fist, discarding the lowest held card raises the new lowest
     rank. With Blackboard, discarding a held Heart or Diamond can switch Blackboard on. Either one raises the total. The
     archive shows 4 lower and 0 higher real totals at The Hook. That makes this case rare but not impossible. Bound
     these boards (the maximum over the possible pairs of discarded cards) or exclude them.
   Item 4's paired-loss stop remains the backstop.
2. **Acceptance test for the bound.** On all 334 archived roll-board triggers, the upper bound must be at least the
   real total of the last played hand. 131 of those real totals beat the preview (Opus r2, `preview_check2.py`). The
   bound includes retriggers and Space Joker's level-up, which applies to the same hand.
3. **Margin under the cap.** A 7.8 h price against an 8 h cap leaves 0.2 h. Because the go rule needs the complete
   pilot, an overrun throws the pilot away. Freeze the margin with the reprice: start only if the timed-smoke reprice
   is at most about 7 h. The facts plan may also add a count-based futility stop after the Ante 8 cells, with the
   outcome "adopt nothing". That is consistent with item 5 and saves Mac time when (b) can no longer pass.
4. **A number for the cost limit.** Item 2 says "bound the cost". State it as a number, for example at most 10
   worker-seconds per trigger at the 99th percentile on the Mac, measured on fixtures.
5. **The LHF plain path's all-zero state.** That path searches with `LHFLook`, not `LookaheadV2`. The facts stage
   confirms that "every searched option valued 0" means the same thing in both.
6. **Checker case.** Some archived candidate rows will have the live trigger suppressed, by the bound or the
   exclusions. The checker passes those replays only if they match the control exactly (same actions and state
   hashes, no trigger row).
7. **Expected first trigger.** With Mr. Bones excluded and the bound in place, the first live trigger must be the
   control's terminal row. A first trigger anywhere else stops the pilot as a screen or identity failure.
8. **Mac power rule.** Every pilot and fresh launch on the Mac runs the `pmset` check from AGENTS.md first, and the
   launch log records it.

RECOMMENDATION: Freeze the facts plan on the round 3 text as written, adding the eight checks above (chiefly the bound or exclusion for Bull and Bootstraps money rolls and The Hook with Raised Fist or Blackboard, and a reprice margin under the 8 h cap).
