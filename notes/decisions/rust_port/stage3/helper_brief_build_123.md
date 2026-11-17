# Helper brief: Stage 3 build, steps 1-3 (snapshot adapter and helpers, test data, `_passives`)

You are an Opus 5.5 builder on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`.

## Read first
- `notes/decisions/rust_port/stage3.md`: decisions 1-9 are binding. In particular, decision 3 makes the `_seen` refresh
  test a required step-1 acceptance check, and decision 9 sets the seed sub-blocks.
- `notes/decisions/rust_port/stage3/plan_draft.md`: ground rules, step 1, step 2 and step 3 are your task.
  `stage3/facts.md` is the evidence behind it.
- Stage 2's modules you build on: `scripts/rust_score.py`, `scripts/rust_view.py`, `scripts/state_cache` (via
  `StateCache`), `tests/parity/exporter.py`, `tests/parity/convert.py`, `tests/conftest.py`. Read
  `notes/decisions/rust_port/stage2.md` for what they guarantee.

## Do, in this order
1. **Step 2 data, minus 2.2 (the lookahead nodes come later).** Write the regeneration scripts in
   `notes/decisions/rust_port/stage3/regen/` and run the batches on the MacBook (`ssh mac`; notes in
   `notes/decisions/rust_port/mac_setup.md`; worktree mirror `~/jru/wt`; at most 4 processes). Output goes to
   `~/jru/tmpdata/stage3_*`, which is `/tmp/jru/stage3_*` on the Mac, and is rsynced back to `/tmp/jru/stage3_*` on Linux.
   Put a manifest (counts, seeds, sha256) in the repo under `stage3/regen/`. Seeds only from the decision 9 sub-blocks.
2. **Step 1.** Tests first: write `tests/test_rs_shop_state.py` with its negative controls, show they fail, then build
   the adapter and helpers.
3. **Step 3.** Tests first: write `tests/test_rs_shop_passives.py`, then build.
4. Write `notes/decisions/rust_port/stage3/build/notes_123.md`. It holds:
   - the commands you ran;
   - the counts against the step-2 targets;
   - each test with its control's failing evidence;
   - every mismatch, with its class (compat measure fixed / admitted rule fix with Rust, 42404f6 and Lua lines and a
     switched-off control / Aura / **unexplained**);
   - open points.
   Never resolve an unexplained mismatch by excluding it: report it.

## Limits
- **Linux:** at most 1 core. Use `taskset -c 4`, `OMP_NUM_THREADS=1`. The box is shared with shop03 and another
  project. Heavy runs go on the Mac.
- **Seeds:** never game seeds 100000-100299 or 200000-200029.
- **Not allowed:** training, panels, `reevaluate.py`, `scripted_shop.py --record`, anything under `data/`, the main
  checkout, the frozen checkout `pre-rust-port` (read and import only), `~/personal_projects/jackdaw-balatro` (read
  only).
- **No commits, no pushes, no sub-agents.** The coordinator commits.
- **Files you may write:** new files under `scripts/`, `tests/test_rs_*.py`, and `notes/decisions/rust_port/stage3/`.
  You may also make small additive changes to `scripts/rust_view.py` and `scripts/rust_score.py`. List those changes
  in your notes; they must keep the Stage 2 gate green.
- **Before you finish:** run the Stage 2 gate on the Mac (`notes/decisions/rust_port/mac_gate.sh 4` after an rsync, as
  in its header). It must give 0 failed, 0 errors and 0 skipped, with your new tests included.

## Final reply
A 10-line summary: what was built, the counts, the test results, any unexplained mismatch, open points.
