# Helper brief: Stage 0 (x) round 2 — BoardSequence full-deck readers, changed tallies, destruction, Cloud 9 (prototype)

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Write ONLY under `notes/decisions/rust_port/stage0/x/`
(new files; you may extend `seq_py.py`, `seq_rs.py`, `rust_board_sequence.py`, `run_batch.sh` — keep the round-1 results
reproducible, i.e. the 11 existing boards must still give the round-1 numbers). Read-only elsewhere; no commits, pushes,
installs. One process at a time, at most 1 core (`taskset -c 5`, `OMP_NUM_THREADS=1`). Never use game seeds 100000-100299
or 200000-200029 (walk seeds 700101-700143 only). Do not start sub-agents. If the harness refuses to write your report,
put its full text in your final reply.

## Why

Council round 1 (Sol, `notes/decisions/advisor/rust_port/stage0_sol.md`, objection 1, BLOCKING): the frozen plan's Stage 0
row (iv) (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:157`) requires the frozen-context tally routes per
full-deck reader (Blue, Steel, Stone, Erosion, Driver's License, any other reader the audit found) **and combined on one
board**, on every sampled-hand caller **including `BoardSequence`**. Round 1's (x) (`x/report.md`, `x/seq_py.py:58-72`)
has none of these readers; its Limits list untested changed tallies (Vampire, Midas Mask, rank change), Cloud 9 with a
shattered 9 on the final play, and **no route** for destruction by a joker (`rust_board_sequence.py:190` asserts a missing
card is Glass).

## Read first

`x/report.md` and its code; `stage0.md` sections "(iv) deck_value", "One open class: frozen counts"; `deckvalue/report.md`
(the enhanced-pad and joker-parameter routes; float caveat); `iii/` (pad route); plan section 3 `BoardSequence` contract;
Python `~/.t3/worktrees/balatro_rl/pre-rust-port/scripts/pure_score.py:270-307` (`BoardSequence`), `scripted_shop.py`
`_sequences`/`play`; Rust tallies `git -C ~/personal_projects/jackdaw-balatro show v0.2.3:crates/jackdaw-core/src/cards.rs`
(253-332).

## Task

1. **Readers on BoardSequence.** Add boards holding each of Blue Joker, Steel Joker, Stone Joker, Erosion, Driver's License
   alone, plus one combined board (all five, or as many as slots allow, plus a scaling joker), on seeds from 700103-700107,
   with pools carrying enough Steel/Stone/enhanced cards for each reader to fire, and Erosion with cards destroyed. Run
   through the full sequence (several hands and round ends, N = 16) and compare as round 1 does: winners, totals,
   mutations, RNG, payouts, dollars, means.
2. **Changed tallies during a sequence.** Find the real 42404f6 handlers that change a card's enhancement or rank during a
   sequence play (Vampire removes enhancements; Midas Mask makes face cards Gold; anything else the code shows — check
   whether Strength or any joker changes rank in play; if nothing does, say so with the source line). Build boards that
   combine them with the readers (e.g. Vampire + Steel Joker; Midas Mask + Driver's License), so the frozen count and the
   carried cards differ. Show the plain route's result and the route that makes it exact (pads, joker-parameter, or other),
   or show that no exact route exists.
3. **Destruction by a joker or effect other than Glass** in a sequence: find which 42404f6 code paths can destroy a carried
   pool card during `BoardSequence` play/round end (e.g. a joker that destroys cards, Glass already covered) and give the
   route (undo-list entry) with a fixture, or show none exists in the frozen code (cite lines).
4. **Cloud 9 with a shattered 9 on the final play**: build it; compare the payout; demonstrate the proposed route (the
   shatter-proof board for the final play, or other).
5. Negative controls: for each new route, a switched-off variant that fails.

Every case ends either **exact by a stated route** (with counts) or **no exact route** with a minimal reproducer, count
and the 42404f6 vs Rust lines — that becomes an owner question; do not argue rarity.

## Output

`x/report_r2.md`: commands, boards, per case: compared / equal, the route, controls, what is exact and what is not.
Short plain sentences; label it a prototype. Final reply: a 10-line summary.
