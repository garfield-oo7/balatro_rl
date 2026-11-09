# Helper brief: Stage 2, add `saved` (Mr. Bones) to the compared `ScoreResult` fields

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl).
- **Worktree:** `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`, HEAD
  9adebc0.
- **What you may edit:** `scripts/rust_score.py`, and the existing step 4 tests `tests/test_rs_score_parity.py`,
  `test_rs_score_support.py`, `test_rs_score_compat.py` and `test_rs_score_bounds.py`, only where `saved` /
  `NOT_PRODUCED` is concerned.
- **What you may add:**
  - `tests/test_rs_score_saved.py`;
  - a 42404f6-side fixture script and notes under `notes/decisions/rust_port/stage2/build/`.
- **What you must not touch:** anything else. In particular, another helper is running steps 11-13 and writes only
  under `stage2/build/{t11,c12,speed13}/` and `tests/test_rs_t2_*`/`test_rs_c2_*`; leave those alone.
- **Not allowed:** commits, pushes, installs, sub-agents.
- **Cores:** at most 1 core (`taskset -c 6`, `OMP_NUM_THREADS=1`).
- **Seeds:** never game seeds 100000-100299 or 200000-200029. Your block is 770001-770999.
- If the harness refuses a write, put the text in your final reply.

## The decision (owner, 9 Nov; `notes/decisions/rust_port/stage2.md` decision 1)

Compare `saved` too. `COMPARED_FIELDS` gains `saved`, and only `breakdown` remains in `NOT_PRODUCED`.

42404f6 computes `saved` inside `score_hand`:
- `py:engine/scoring.py:1000-1020`, and `:575-591` for a debuffed hand;
- the conditions: this is the last hand (`hands_left == 0`), the cumulative round chips with this hand are still below
  the blind, and the first non-debuffed joker answering the game-over context with `saved` is Mr. Bones;
- Mr. Bones answers `saved` when the cumulative ratio is at least 0.25, and removes itself (`py:engine/jokers.py:2591-2604`;
  Lua `card.lua:3047-3048`).

Rust has no `saved` field. Derive it from the stepped clone (`rust_score.py`'s full / stepped path): Mr. Bones removed
and the run not over. `stage2/build/notes_54.md` open issue 1 suggests this.

Check that the stepped clone keeps the real round chips when the play does **not** clear the blind. The current code sets
round chips to -1e300 only for plays that clear. Also check the debuffed-hand path.

On the bounds boards, the ratio uses each board's own total, so the low and high results may differ. Reproduce
42404f6's low and high `saved` exactly.

## Tests (test-first)

Fixtures on 42404f6 and transferred to Rust, comparing `saved` and every other `COMPARED_FIELDS` entry:
1. the last hand, the ratio at least 0.25: saved;
2. the last hand, the ratio below 0.25: not saved;
3. the ratio just at 0.25;
4. not the last hand: not saved;
5. a debuffed hand on the last hand, by a boss such as The Psychic or The Eye, both above and below 0.25;
6. Mr. Bones debuffed: not saved;
7. a play that clears the blind: not saved;
8. low versus high bounds straddling 0.25, for example Misprint or a Lucky card;
9. the existing `e54_mr_bones_last_hand` case.

Then rerun the step 4 parity sweep on the 2.1 and 2.3 data with `saved` included, and report its count of saved/not
saved combos. Finally, rerun the full strict suite
(`JRU_P1_STRICT=1 tests/test_rs_*.py tests/test_fast_enumeration.py`).

## Output

`stage2/build/notes_saved.md`, with:
- what changed;
- each test and its result;
- the parity counts;
- the suite result.

Final reply: a 10-line summary.
