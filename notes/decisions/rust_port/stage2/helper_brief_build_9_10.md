# Helper brief: Stage 2 build, steps 9-10: rule-fix admission evidence; Stage 1 table gate on the final converter

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl).
- **Worktree:** `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`, HEAD
  6f5877b.
- **What you may edit:** the Stage 1 tests that use the pinned prototype converter (`tests/test_rs_support.py`,
  `test_rs_tables.py`, `test_rs_sixth_sense.py`, `test_rs_p1_replay.py`, `test_rs_g12_obs.py`), only to re-point them to
  `tests/parity/convert.py`, dropping the test-local B/C normalisation.
- **What you may add:**
  - new reproducer tests `tests/test_rs_rulefix_*.py`;
  - 42404f6-side fixture scripts and notes under `notes/decisions/rust_port/stage2/build/`.
- **What you must not touch:** every `scripts/` file. Another helper is porting `hand_features.py`, `honest_view.py` and
  `discard_menu.py` at the same time.
- **Not allowed:** commits, pushes, installs, sub-agents.
- **Cores:** at most 1 Linux core (`taskset -c 6`, `OMP_NUM_THREADS=1`). The Mac is available for the step 10 full case
  comparison (`ssh mac`, up to 6 processes; `mac_setup.md`, `stage2/build/mac_batch.sh`).
- **Seeds:** never game seeds 100000-100299 or 200000-200029. Your new block is 759001-759999.
- If the harness refuses a write, put the text in your final reply.

## Read first

- `notes/decisions/rust_port/stage2.md`.
- `stage2/plan_draft.md` steps 9 and 10, and R5.
- `stage2/build/notes_54.md`: the candidate table and the classifier in `tests/test_rs_score_support.py`.
- `stage2/build/notes_12.md`, finding 1 (G26, mapping E).
- `stage0.md`: the rule-fix table format; the G12 and G40 evidence obligations.
- `stage1.md`: the results and the counts to reproduce.
- `stage1/classify/report.md`: how earlier rule fixes were written up.

Sources:
- Lua 1.0.1o: `/tmp/balatro_src_1.0.1o/`. It is in tmpfs: if it has gone, use
  `~/.local/share/Steam/steamapps/compatdata/2379780/pfx/drive_c/users/steamuser/AppData/Roaming/Balatro/Mods/lovely/game-dump/`
  and say so.
- Upstream gaps list: `git -C ~/personal_projects/jackdaw-balatro show 11580aa:docs/parity/gaps.md`.

## Build

1. **Step 9.** For each candidate, write an admission row with:
   - the Rust line, the 42404f6 line and the Lua 1.0.1o line, plus the upstream gap id if listed;
   - a transferred-state reproducer test: the same converted state on both engines, the difference shown, and
     42404f6's value reproduced on Rust with the effect switched off;
   - what it changes in live play.

   The candidates:
   - **G26**, bare editions from Wheel of Fortune, Aura and Ectoplasm (Hex too if reachable). Cover the score bonus and
     the repricing.
   - **`crimson_stencil`**: Stencil and Swashbuckler count debuffed jokers. Use a real Crimson Heart state with an
     engine-chosen debuffed joker.
   - **`dna_held_copy`**.
   - **`red_seal_held`**, plus a **Mime** fixture for the sibling case.
   - **`ox_matador`**, plus a Bull / Bootstraps under The Ox reproducer.
   - **G12 and G40**: complete their evidence rows (`stage0.md` obligations), or state that they stay unadmitted.

   Any case where the source lines do not support "Rust follows Lua" is reported as an owner question; do not admit it.
2. **Step 10.**
   - Re-point the Stage 1 tests to the final converter.
   - Acceptance, the same counts as Stage 1:
     - 12,067 states and 48,268 builds, with 0 other differences;
     - round eval 2,056 / 2,056;
     - `consumable_target_info` 10,335 / 10,335;
     - strict P1 / deep / tapes3 replay unchanged (events, `in_stretch_new` 21 / 22 / 21);
     - the full suite green with 0 skips.
   - Any count that moves is explained per class, or reported.

## Output

`stage2/build/notes_9_10.md`, with:
- the admission table, ready for `stage2.md`;
- the reproducer tests with pass or fail;
- the step 10 counts against Stage 1's;
- the commands;
- open issues.

Final reply: a 10-line summary.
