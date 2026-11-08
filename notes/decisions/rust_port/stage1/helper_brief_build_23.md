# Helper brief: Stage 1 build, steps 2-3 (+ decision 2 encoder): CompatGymEnv, RunWrapper on the cache, base-obs compat

You are an Opus 5.5 helper building Stage 1 of the jackdaw Rust 0.2.3 port (balatro_rl). Worktree
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`. You may edit
`scripts/balatro_wrappers.py` (and add `scripts/compat_env.py` / `scripts/obs_compat.py` if you split modules),
`scripts/evaluate.py` and `scripts/sim_smoke.py` only if a step needs it, add tests under `tests/` (new files named
`test_rs_*.py`; leave every existing test file unchanged), and write notes under `notes/decisions/rust_port/stage1/build/`.
Nothing else. No commits (the coordinator commits), pushes or installs. At most 1 core (`taskset -c 6`,
`OMP_NUM_THREADS=1`). Never game seeds 100000-100299 or 200000-200029; tests use 710001 upwards (Stage 0 walk seeds
700101-700143 for transferred-state fixtures). No sub-agents. If the harness refuses a write, put the text in your final
reply.

Rust side: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest` (pytest, torch, sb3-contrib installed). 42404f6 reference:
frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port` with `~/.cache/jdvenvs/py-42404f6`. Upstream source read-only:
`git -C ~/personal_projects/jackdaw-balatro show v0.2.3:<path>`.

## Read first

`notes/decisions/rust_port/stage1.md` (decisions 1-7, binding), `stage1/plan_draft.md` steps 2 and 3, `stage1/facts.md`,
`stage1/obsdiff/report.md` (the base-observation timing columns to rebuild), plan sections 1 and 4
(`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:94-141, 338-383`), the Stage 0 prototype `stage0/vi/compat_env.py`
and `vi/report.md`, `stage0.md` (compat edits (a)-(e), obligations).

## Build (test-first; each test written and seen failing before the code)

1. **Step 2:** promote the prototype into the project: `CompatGymEnv` with edits (a)-(e), the copied helpers, a `step`
   override surfacing `info["not_ported"]`, the stashed last `GameActionMask` for `forced_card`, `set_action_space`
   rebinding `_MASK_TABLE` (and back), `set_combo_budget` / `install_full_card_table` patching only the copy. Tests: the
   plan draft's T1-T8 on the Stage 0 (vi) cases (regenerate with `stage0/vi/export_py.py` into `/tmp/jru/stage1_build/`;
   keep generation scripts under `tests/fixtures/` or the build notes folder), M4, C1, T9, the seams. Step 1's larger data
   set (being generated on the Mac into `/tmp/jru/stage1_testdata/`) is added later; design the tests to take a case file.
2. **Step 3:** `StateCache` and `RunWrapper` reading only the cache; `raw_state` removed (decision 3); `game_state()` for
   won/done; one `Game.hand` read per step at most; the test-only helper that installs a converted `Game` (decision 7).
   Port the six env-layer tests to `tests/test_rs_*.py` with seeds moved to 710001+ (M1-M3, M5, R1-R7, K1-K2, dead-end
   record). The Ante 8 win/loss fixtures: build them with the Stage 0 converter (`stage0/convert.py`, pinned; decision 4).
3. **Decision 2 encoder:** a base-observation compatibility layer that rebuilds the `global` timing columns
   (`obsdiff/report.md` table and the not-reached columns) from a per-episode last-round record + the D and A rules.
   Tests: the obsdiff lockstep (adapt `stage1/obsdiff/lock_py.py` / `lock_rs.py`) shows 0 differing columns; the 2,251
   transferred states stay equal.

Keep the 42404f6 behaviour one-to-one; any mismatch you cannot explain is reported, not patched over.

## Output

`stage1/build/notes_23.md`: what you built (files, functions), tests (name, what it checks, pass/fail), commands, the
counts, open issues. Final reply: a 10-line summary.
