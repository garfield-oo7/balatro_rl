# Helper brief: Stage 2 build, steps 6-8: legacy pass, honest pass, discard menu on Rust, each with its A gate

You are an Opus 5.5 helper building Stage 2 of the jackdaw Rust 0.2.3 port (balatro_rl).
- **Worktree:** `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`, HEAD
  6f5877b.
- **What you may edit:**
  - `scripts/hand_features.py`, `scripts/honest_view.py` and `scripts/discard_menu.py`, ported in place to run on
    Rust 0.2.3. The 42404f6 versions stay as the record in the frozen checkout
    `~/.t3/worktrees/balatro_rl/pre-rust-port`.
  - `scripts/rust_score.py`, `rust_view.py`, `hand_combos.py` and `rust_rng.py`, only where a step needs it.
  - `scripts/discard_fixture.py`, which reads the memo.
- **What you may add:**
  - new tests `tests/test_rs_feat_*.py`, `tests/test_rs_honest_*.py`, `tests/test_rs_discard_*.py`, and ported versions
    of `test_hand_features`, `test_scored_menu`, `test_pure_score` (guard, lockstep, score check, Observatory),
    `test_honest_view` and `test_run10_recipe`'s menu part as `tests/test_rs_*.py`;
  - export scripts and notes under `notes/decisions/rust_port/stage2/build/`.
- **What you must not touch:**
  - `scripts/pure_score.py` and `scripts/baselines.py` (Stage 3);
  - every existing test file (another helper is re-pointing the Stage 1 tests; never edit those files);
  - `tests/parity/`, except to import it.
- **Not allowed:** commits, pushes, installs, sub-agents.
- **Cores:** at most 1 Linux core (`taskset -c 5`, `OMP_NUM_THREADS=1`). The Mac is for big exports (`ssh mac`, up to 6
  processes; `notes/decisions/rust_port/mac_setup.md`, `stage2/build/mac_batch.sh`).
- **Seeds:** never game seeds 100000-100299 or 200000-200029. Your new block is 757001-758999. Ported tests take their
  seeds from it. The 2.1, 2.2 and 2.3 data are your main inputs.
- If the harness refuses a write, put the text in your final reply.

## Read first

- `notes/decisions/rust_port/stage2.md`: decisions, binding.
- `stage2/plan_draft.md` steps 6, 7 and 8, and R1-R3.
- `stage2/facts.md`: sections 2-7.
- `stage2/build/notes_12.md`: the data and the records.
- `stage2/build/notes_54.md`: the modules, the `COMPARED_FIELDS` constant, the candidate classes, and the deferred
  discard-menu NOPEEK arms.
- `stage1.md`: the `StateCache` rule of at most one `Game.hand` read per step, and the `raw_state` removal.
- Plan section 3, frozen context per caller (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:226-251`), and the
  compatibility encoder (:327-337).

## Build (test-first)

1. **Step 6, the legacy pass.**
   - `HandSummaryWrapper` on `StateCache` (no `raw_state`): `score_structural`, `compute_features`, `compute_menu`.
   - The A gate on the 2.1 legacy records: `need`, the combos, per-combo `(total, hand_type)` plus `COMPARED_FIELDS`,
     `hand_summary` (46) and `menu`, all bit-equal. Plus `mismatch_reasons` and the score-check counts.
2. **Step 7, the honest pass.**
   - `score_bounds`, the honest features and menus, the face-down board, and `hide_in_base_obs` as the identity
     (decision 2), switching to the scatter if any face-down state differs.
   - The A gate on all six honest keys and the per-combo low and high fields.
   - A `global`/`hand_card` difference may come from `obs_compat`. Classify it under plan:327-337.
3. **Step 8, the discard menu.**
   - `compute_discard_menu` reads the memo (it reproduces the stale value; decision record "Finding").
   - The A gate on the 2.2 records and the 2.3 discard fixtures: `_state_seed`, the draws, the drawn cards, `best_low`
     with the per-combo low totals, `menu_discard` and `menu_discard_ratio`, all bit-equal.
   - The ported `test_run10_recipe` menu part.
   - The discard-menu NOPEEK arms rerun call for call against 42404f6.

Classify every difference with the existing candidate classes: `dna_held_copy`, `red_seal_held`, `ox_matador`,
`crimson_stencil`, `dollar_buffer`, and G26 via mapping E. Report anything else as unexplained; never patch over it.

## Output

`stage2/build/notes_678.md` covering:
- the files and functions built;
- each test: its name, what it checks, pass or fail;
- the A tables per key with counts;
- the commands;
- open issues.

Final reply: a 10-line summary.
