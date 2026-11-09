# Council review, Stage 2 round 2: scoring stack of the jackdaw Rust port (balatro_rl)

You are one of two independent reviewers. The other is a different model, working in parallel on the same brief.
- Stage 2 passes only when both reviewers say AGREE with no open objection.
- Every objection cites file:line, an output file, or a command you ran.
- This is round 2 of at most 3. Anything still disputed after round 3 goes to the owner.

The round-1 brief still holds for context, files and limits: `notes/decisions/advisor/rust_port/stage2_brief_r1.md`.
Read it first. The reviewed commit and the clean gate run are named in your task prompt.

## Round-1 findings and what was done

The full record is in `notes/decisions/rust_port/stage2.md`, under "Council round 1 (9 Nov) and the changes made" and
the "Round-1 follow-up" paragraph after it. The round-1 reviews are `stage2_sol.md` and `stage2_opus.md` in this folder.

**Sol, OBJECT, blocking 1: saved Acrobat/Dusk refused under `full=True`.**
- **Fix** (`stage2/build/notes_saved.md`, "Follow-up 1 (council r1)"; `scripts/rust_score.py` `Scorer._play`):
  - On a saved play, the effect fields come from a clone of the same last hand with round chips at -1e300. That clone
    must score exactly as the plain play and end at `game_over`, otherwise `BoundsRouteError` is raised.
  - `saved` and the saver come from the plain play.
- **Caveat:** at game over, Rust's round-end joker loop still runs. Popcorn's mult and Turtle Bean's hand size shrink
  on that clone. No compared field reads them, and queued effects (self-destructions, Blue seal Planets) do not run.
- **Tests:** `tests/test_rs_score_saved.py`.
  - Acrobat (sv11), Dusk, and Dusk with Glass: every one of the 11 fields bit-equal, with `saved` True.
  - 13 new fixtures (770023-770035).
  - The expected-exception test is replaced by a parity test.
- **Not exercised:** Sixth Sense's destruction on a saved play. The fixture never fires it on either engine.

**Sol, OBJECT, blocking 2: transferred observations replaced by a column exclusion.**
- **Fix** (`stage2/build/notes_9_10.md`, "Follow-up 3 (council r1)"):
  - `ObsCompat.installed(record)` seeds the last-round record and the post-round flag by the layer's own rules
    (including D and A).
  - The record comes from the source 42404f6 state's fields (`tests/parity/exporter.py` `obs_record`). No observation
    column is copied.
  - `install_game(..., record=)` passes it through.
- **Results:**
  - `test_rs_obs_compat`: 2,251 / 2,251 equal on every key.
  - Honest A gate `global`: 2,151 / 2,151.
  - The `obs_compat_installed` class is removed, in `tests/test_rs_feat_support.py` and in `test_rs_honest_facedown.py`
    (163 fixtures, every key).
  - The native lockstep is unchanged: 1,054 steps with 0 differing, and 463 differ with the layer off.
- **Mutation controls:** a corrupted record field, a corrupted rebuilt column, or a missing record each fails the gate.

**Opus, AGREE WITH CHANGES.**
- **C1, done:** `tests/conftest.py`. With `JRU_GATE=1`, a skipped `test_rs_*` or `test_fast_enumeration` test is a
  failure. A probe control fails with the switch on and skips with it off. The round-2 gate run uses it.
- **C2, done:** the face-down coverage statement in `stage2.md` is restated: 4 injected SWAP states, 0 natural, and the
  natural evidence is named.
- **C3, done:**
  - Decision 9 now cites `card.lua:4209-4224`, where the pool is built.
  - `tests/test_rs_convert.py` `tdiff` is now `matched_diff(..., skip=False)`, one comparison function. It gives equal
    paths on 3,811 pairs.
- **R1, done:** the dead skip and `paired` branches in `test_rs_obs_compat.py` are deleted.
- **R3, done:** `test_mapping_paths_pinned_to_convert_py`. It found one drift, in `PATHS["F"]`, which is fixed.
- **R5, done:** `test_feature_cost_is_small` uses CPU time with a 50 ms sanity bound.
- **R2:** sent to the score-with-edits thread (branch `jackdaw-score-api`): speed on checkpoint-driven trajectories,
  and the Stage 7 cost on the owner page, before the owner's retrain decision.
- **R4:** a Stage 3 note.

**New since round 1: rule-fix candidate G36** (`stage2.md`, "Round-1 follow-up"; `notes_saved.md` Follow-up 1).
- **The rule:** an empty hand and deck end the round. Lua `game.lua:3056-3058, 3063-3064`; upstream
  `11580aa:docs/parity/gaps.md:56`.
- **What differs:** Rust saves with Mr. Bones and ends the round. 42404f6 says not saved and soft-locks in hand play
  (`game.py:784-797`).
- **Evidence:** fixtures 770036-770037, pinned by `test_empty_hand_and_deck_rule_fix_candidate`.

**Owner decisions since round 1:** none affecting Stage 2. The owner authorised the score-with-edits work as a separate
thread; it is folded in after this gate.

## Questions

1. **Your round-1 objections.** For each, is it resolved by the fix above? Check the code and run the tests you need.
   - Sol: blocking 1 and blocking 2.
   - Opus: C1-C3 and R1, R3, R5.
2. **Gate.** Does Stage 2 now meet its row (plan:159), with nothing weaker than the row asks?
3. **G36.** Admit it with the other ten, hold it, or send it to the owner?
4. **New problems.** Did the fixes introduce any? The fix diff is in your task prompt. Look especially at:
   - the -1e300 game-over clone, and whether it can differ from 42404f6's `score_hand` effects in any reachable case;
   - `obs_record`, and whether it can encode a value 42404f6's observation did not derive from state.
5. **Verdict:** AGREE, AGREE WITH CHANGES (give the exact changes), or OBJECT (blocking). Keep blocking items apart from
   refinements.

Write your review to `notes/decisions/advisor/rust_port/stage2_<sol|opus>_r2.md`. If the write is refused, put the full
text in your final reply.
