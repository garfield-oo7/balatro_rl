# Stage 3 independent review — GPT-6.1-Sol

Reviewed head `3aa509b`, 10 November 2026. Read-only review except this file; diagnostics pinned to cores 3,4 with OMP_NUM_THREADS=1. No installs, commits, panel/pilot games or data/ writes.

**The recorded A comparisons pass with the named controls, but Stage 3 should not clear with the known SeenJokers port defect below. Admit all four candidates, with the narrow scopes stated here.** A9/A10 permit game-level divergence; they do not authorize an adapter to invent a different retained joker value. Deferred readouts/T/pruning are accepted as A9 scope cuts, not silently treated as completed.

## Admissions

Sources below are the local Lua 1.0.1o `card.lua`, upstream `git show v0.2.3:crates/jackdaw-core/src/...`, and 42404f6 Python sources/frozen project code.

- **G21: ADMIT — Seeing Double reads Smeared.** Lua `card.lua:3840-3872` calls `is_suit` without flush mode; `4064-4088` includes Smeared. Rust `joker/batch_b.rs:252-282` does the same. Python `engine/jokers.py:1156-1183` omits the smeared argument accepted by `card.py:515-563`. Reproducer: C3_inject/794201 step 57 and run07_s1_C/790523 step 51. `test_rs_shop_valuation.py:369` requires exactly 24 differing samples, exact recovery on both boards with `best_g21_off`, and equality without Smeared. I reran it: **1 passed, 15.26s**. The control neutralizes only Seeing Double on combos where Python's suit predicate fails; it does not remove Smeared's other effects.
- **G17: ADMIT — Satellite counts distinct used Planets.** Lua `card.lua:1667-1673`; Rust `round.rs:374-383`. Python `engine/jokers.py:2376-2382` reads `planet_types_used`, with no writer in the package. `satellite_moon` fixture plus E2 recorded samples reproduce it. `rust_score.py:1296-1299` sets Satellite's payout extra to zero only on control boards; `_apply:1482-1492` restores it for carry. Narrow payout class, not permission to disregard other money differences.
- **G22: ADMIT — 8 Ball tests room before rolling.** Lua `card.lua:3106-3126`; Rust `joker/batch_c.rs:178-200`; Python `engine/jokers.py:2098-2112` rolls without that test. `eight_ball_full` reproduces the stream difference; `eight_ball_free` supplies the no-difference case. The sequence control (`rust_score.py:1338-1339`) supplies room so the old roll occurs. Appropriate for these hypothetical sequences, which discard newly created consumables and compare Python-drawn streams and subsequent decisions; it is not a general admission for arbitrary consumable creation/payout differences.
- **G23 end-of-round: ADMIT — Gros Michel/Cavendish use normal/odds.** Lua `card.lua:3019-3020`; Rust `joker/batch_a.rs:58-75`, `joker/api.rs:145-147`. Important correction to the shorthand explanation: Python's joker handlers *do* read normal (`jokers.py:2231,2255`); **`engine/game.py:1983-1994` constructs the round-end GameSnapshot without probabilities_normal**, defaulting to 1. I verified normal=2 and roll=.2 leaves Gros Michel alive through that Python caller, whereas Lua's threshold is 2/6. The `cavendish_extinct` fixture raises normal and exercises the discrepancy; D2 also reaches it. `rust_score.py:1300-1305` multiplies only extinction odds by normal on the control board, then restores carried extras. This exactly cancels the missing multiplier for the positive odds in scope; it does not turn Oops off globally.

Fixture/control implementation: `tests/test_rs_board_sequence.py:155-215,280-307`; mismatch counts and full fixture runs are in notes_4567 sections 2–3. These classes are source-bounded and require complete sample equality after the edits, not merely a matching final action.

## Gate evidence and code risks

The builder-A summary records 556 tests plus 7 converter checks passing. The coordinator dict summary initially has 577 passed **and one failure**, not an all-green run: its environment-dependent drift check passes separately in `dict_rerun_drift.log`. API summary has 566 initial passes and two short-node failures; the complete lookahead file rerun after 2bd4fba has 8 passes (568 distinct tests recovered). I inspected the harnesses and logs; I did not rerun the full Mac suite.

No additional unexplained mismatch was found in the recorded comparisons. `dollar_buffer` is the pre-named total-only class: source-money suppression is per combo, while the sequence's real step and earned dollars remain compared. It must not excuse arbitrary dollars/RNG/state mismatches. G182 remains Stage 1's admission: `_g182_route` replays the actual pull, checks Rust's pick before substituting the Python-order pick, and removes only tracked G35 reveals. The C2/790603 node control supports the reported native divergence; A9 permits its later game consequences.

The 2bd4fba route switch is sound: `DecisionLive.node` marks exactly the short-node dict edit; `_NodeLive.game` retains `dict_only`; `_init_api` rejects it before cloning. Ordinary nodes retain the API route and independent RNG retains the dict route. The full API lookahead rerun covers the regression. BoardSequence's shallow checkpoint is defensible: pool/diagnostics/G35 are copied and other carried objects are replaced from fresh engine snapshots; round-end RNG edits affect that new snapshot. I found no additional carry/undo defect in this inspection.

Two open limits are acceptable for this stage:

- **Arm B pack_picks:** weaker coverage, explicitly excluded by `test_rs_shop_decisions.py:155-158`, but regenerated complete-row comparisons cover five games. I inspected their oracle rows: 20 shop visits, including one actual pick at 790554 visit 1; this is not an entirely zero-pick check. Do not describe it as per-decision pack parity.
- **Stone re-centring:** `rust_deck_value.py:217` changes only board-deck centers; `_best:245-251` uses preview_play only. There is no scoring-board round end to read the changed nines through Cloud 9. The separate Tarot scratch step does not use this re-centred board. Acceptable with that boundary maintained.

A8's remaining dict/clone patterns have explicit capability reasons in notes_4567 section 7 and notes_89 section 7. They are not an additional Stage 3 objection; approved additive native work can replace them later.

## Required correction

The leave rule correctly clears added_to_deck, but cannot preserve mutations made during the same engine step that removes the joker. The Ramen limit is therefore a demonstrated port error, not just missing coverage. Repair retained state on removal and add one focused parity regression; do not classify it as a Lua/Rust rule fix.

Verdict: OBJECT

1. **Blocking — `scripts/rust_shop_state.py:377-380` (also `_left:350-357`).** A seen Ramen at x_mult=1.025, extra=.01, discarded against three cards, is removed with Python's live object at **1.005**, but the port retains **1.025**. Reproduced on official py-rust023: Game.new(seed='794901'), SelectBlind(), debug_add('j_ramen'), snapshot-edit its x_mult to 1.025, reload; offer it to SeenJokers, refresh_held, step Discard((0,1,2)), refresh_held again. Joker is absent and seen.get(sid).ability['x_mult'] remains 1.025. Independently executing 42404f6's discard handler three times gives 1.015, 1.005, then removal at 1.005 (`engine/jokers.py:2577-2583`; Lua card.lua:2757-2787 agrees). `_left` only clears added_to_deck. The retained value feeds later Buffoon estimates (`scripts/rust_scripted_shop.py:741`), so this can change per-candidate valuations/decisions. A checkpoint hand player paired with shop C can discard; the greedy-only observation does not exclude the case. Preserve the final pre-removal mutations and demonstrate parity, or obtain an explicit scope waiver; the current one-to-one/Q1 rule does not admit this difference.
