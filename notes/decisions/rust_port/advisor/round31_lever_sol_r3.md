DISAGREE

The Hook can make the control's play clear even when none of the four named score rolls is reachable. Both Rust preview routes disable The Hook. In live play, The Hook discards held cards before scoring. If it removes the last red held card, Blackboard can triple the multiplier. The preview can therefore understate the live score, and the unconditional discard can replace a winning play. [Rust preview](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/scripts/rust_score.py:561), [API preview](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/scripts/rust_score.py:622), [Hook timing](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/scripts/pure_score.py:30), [Blackboard condition](/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/shop07/build/joker_main_table.md:78).

In item 1, replace the two sentences starting “On a board where any score-roll stream” with:

> The public-information upper bound on the score of the play the control would execute must be below the remaining need. Use the ordinary preview only where the facts stage establishes that it bounds the live score. Where The Hook or a score roll (`misprint`, `lucky_mult`, `bloodstone`, `space`) can affect scoring, the bound must cover every possible roll or forced discard. Exclude the state if the facts stage cannot establish that bound.

In item 4, replace “a trigger on a random-roll board without a computed upper bound” with “a trigger without an established upper bound below the need for the play the control would execute”.

For the facts plan, specify which first-trigger fields the archive can verify directly. Use the instrumented controls for the action and state-hash checks.

RECOMMENDATION: Freeze the Round 31 last-hand discard facts plan with the live-score guard above and the merged pilot and fresh-test gates.
