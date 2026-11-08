# Helper brief: Stage 1 build, steps 4-6: Aura execution, evaluate.py / sim_smoke.py / run_dir, Sixth Sense fixture

Opus 5.5 helper building Stage 1 of the jackdaw Rust 0.2.3 port. Worktree
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. You may edit `scripts/compat_env.py`,
`scripts/balatro_wrappers.py`, `scripts/evaluate.py`, `scripts/sim_smoke.py`, `scripts/train_ppo_baseline.py` (only the
run-path line, for `run_dir`), add tests `tests/test_rs_*.py` (do not change existing tests), and write notes under
`notes/decisions/rust_port/stage1/build/`. No commits, pushes, installs. At most 1 core (`taskset -c 5`,
`OMP_NUM_THREADS=1`). Never game seeds 100000-100299 or 200000-200029 (tests use 710001+). Another helper investigates P1
divergences in `stage1/classify/` read-only; do not touch it. No sub-agents. If the harness refuses a write, put the text in
your final reply.

## Read

`stage1.md` (decisions 1-7), `stage1/plan_draft.md` steps 4, 5, 6, `stage1/build/notes_23.md` (what exists; keep its 59
tests green), `stage1/facts.md`, plan sections 4 and 9 (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:338-383,
457-465`), `stage0.md` (Sixth Sense rule-fix rows; obligations), the step-1 fixtures in `stage1/testdata/out/` and data in
`/tmp/jru/stage1_testdata/`.

## Build (test-first)

- **Step 4 Aura (A1-A4):** each expanded entry executes on Rust (held; in an Arcana pack; in a Spectral pack); the target
  gains an edition and nothing else in hand changes; the edition follows vanilla's Aura rule (cite Lua and upstream
  `action.rs:310-313`, `consumables.rs:241-249`); all-editioned hand: no entry; editioned first card: no entry for index 0;
  capacity under each budget and slot count; the table side of the `shop_view` row test (row count, positions against
  `N_ROWS` = 32; content at Stage 3).
- **Step 5:** `evaluate.py` on the new `make_base_env`; a test runs `run_panel` with the random policy on 5 seeds from
  710001 on both engines (42404f6 via the frozen checkout in `py-42404f6`) and compares per-seed blinds, ante, win,
  length, dead ends; `sim_smoke.py` two labelled lines (compat env, Rust fast path); `run_dir(name)` ->
  `runs/jackdaw_0.2.3/<name>/`, refusing to overwrite, used by `train_ppo_baseline.py`; a version-label helper that does
  not call `reevaluate.jackdaw_commit()` (it raises on the wheel).
- **Step 6:** the Sixth Sense debuffed-six fixture (`stage1/testdata/out/`) played on both engines: Rust destroys the six
  and creates a Spectral, 42404f6 does neither, the score is equal; write-up with Rust `scoring.rs:586-602`, Lua 1.0.1o
  `card.lua:2604`, 42404f6 `engine/scoring.py:932`, the reproducer, as a rule-fix candidate.

## Output

`stage1/build/notes_456.md` (files, tests and results, commands, open issues). Final reply: a 10-line summary.
