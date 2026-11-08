# Helper brief: Stage 2 build, step 3: `rust_score.Board`, the RNG modes, `score_guard`

You are an Opus 5.5 helper building Stage 2 of the jackdaw Rust 0.2.3 port (balatro_rl).
- **Worktree:** `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`.
- **What you may edit or add:**
  - a new file `scripts/rust_score.py`;
  - new tests `tests/test_rs_score_board.py` (plus a `tests/test_rs_score_*.py` if needed);
  - notes under `notes/decisions/rust_port/stage2/build/`.
- **What you must not touch:** every existing file, and `tests/parity/`, which another helper is building at the same
  time. Until the final converter lands, use the pinned Stage 0 prototype `notes/decisions/rust_port/stage0/convert.py`
  (import it, never edit it), the way `tests/test_rs_support.py` does.
- **Not allowed:** commits, pushes, installs, sub-agents.
- **Cores:** at most 1 core (`taskset -c 5`, `OMP_NUM_THREADS=1`).
- **Seeds:** never game seeds 100000-100299 or 200000-200029. Your block is 754001-754999.
- If the harness refuses a write, put the text in your final reply.

Environments:
- Rust side: `~/.cache/jdvenvs/py-rust023`.
- 42404f6 reference: the frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port` with `~/.cache/jdvenvs/py-42404f6`.
- Upstream: read-only, `git -C ~/personal_projects/jackdaw-balatro show v0.2.3:<path>`.

## Read first

- `notes/decisions/rust_port/stage2.md`: decisions, binding.
- `stage2/plan_draft.md` step 3 and recommendation R1.
- `stage2/facts.md`: sections 3 and 7, the public names to keep.
- Plan section 3, Board edits and the RNG contract (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:170-206`).
- The Stage 0 prototypes `stage0/board.py` and the (ii) NOPEEK work, with their reports.
- `scripts/pure_score.py`: the 42404f6 behaviour to reproduce, namely `set_rng_mode`, `rng_mode`, `_nopeek_seeds`,
  `score_guard`, `set_guard`, `guard_enabled` and their consumption points.

## Build (test-first; write each test and see it fail before the code)

`scripts/rust_score.py` holds `Board` (a snapshot edit plus `Game.from_dict`, or `replace_state` within a phase) and
copy or independent mode:
- `set_rng_mode` / `rng_mode`;
- the process-wide NOPEEK counter at Python's consumption points;
- `set_guard` / `guard_enabled` / `score_guard`, implemented by `Game.state_hash()` before and after the call.

Keep `pure_score`'s public names, so Stage 3 changes imports, not call sites. Leave `Scorer` and `bounds` out: they
are step 4, which waits on an owner question. Leave `BoardSequence` out too (Stage 3).

Tests (plan_draft step 3):
- **Copy mode:** the predicted Misprint total equals the actual one on 20 seeds.
- **Independent mode:**
  - `rng = {seed: NOPEEK<n>, hashed_seed, streams: {}}` with `run.seed` set;
  - the provenance test: mutate every live stream and see no change, plus a control that fails;
  - at most 5 of 20 Misprint matches.
- **Counter:** the NOPEEK sequence is equal call for call against 42404f6 in a `nopeek_check`-style run on 10 seeds.
  The 42404f6 side runs in `py-42404f6` from the frozen checkout; write its script under `stage2/build/`.
- **Guard:** the guard holds on the live game, and a planted write fails it.

## Output

`stage2/build/notes_3.md` covering:
- the files and functions built;
- each test: its name, what it checks, pass or fail;
- the commands and counts;
- open issues.

Final reply: a 10-line summary.
