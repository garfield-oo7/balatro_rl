# Helper brief: Stage 2 steps 11-13: T for the hand-feature stacks, C in play on 300 games, speed table

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl).
- **Worktree:** `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`, HEAD
  b601b88.
- **What you may add:**
  - new tests `tests/test_rs_t2_*.py` and `tests/test_rs_c2_*.py`;
  - run scripts, notes and small outputs under `notes/decisions/rust_port/stage2/build/` (subfolders `t11/`, `c12/`,
    `speed13/`);
  - large data under `/tmp/jru/stage2_1113/` with a `manifest.tsv`.
- **What you must not touch:**
  - every existing file under `scripts/`, `tests/` or `tests/parity/`. Another helper is finishing step 9-10 follow-ups
    in `tests/parity/convert.py`, `tests/test_rs_obs_compat.py` and `tests/test_rs_harness.py`;
  - the main checkout `~/personal_projects/balatro_rl`, apart from read-only loading of the two checkpoints below.
- **Not allowed:** commits, pushes, installs, training, sub-agents, `data/` writes.
- **Cores:** at most 1 Linux core (`taskset -c 5`, `OMP_NUM_THREADS=1`). The Mac (`ssh mac`; see
  `notes/decisions/rust_port/mac_setup.md`, `stage2/build/mac_batch.sh`) may run up to 6 processes for the C games and
  its speed rows. Record the commit the Mac ran.
- **Seeds:** never game seeds 100000-100299 or 200000-200029. Your block is 760001-769999:
  - T: 760001-760030;
  - C: 761001-761300;
  - speed resets: 762001 upward, never a forbidden seed.
- If the harness refuses a write, put the text in your final reply.

Environments:
- Rust side: `~/.cache/jdvenvs/py-rust023`.
- 42404f6 reference: the frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port` with `~/.cache/jdvenvs/py-42404f6`.

## Read first

- `notes/decisions/rust_port/stage2.md`: decisions 1-13, binding. Decision 4 is the C policy; decision 1 (Q1) is open
  with the owner, so use `COMPARED_FIELDS` as it stands.
- `stage2/plan_draft.md` steps 11, 12 and 13.
- `stage2/build/notes_678.md`, `notes_54.md` and `notes_9_10.md`: the modules, the candidate classes and their
  classifiers.
- `stage1.md` and `stage1/build/notes_7.md`: how Stage 1's T worked (fixed action tapes, the strict replay, the
  allowlist, matched_diff, the first-divergence rule).
- `stage1/speed/report.md`: the speed protocol and its harness.
- Plan section 5, T and C (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:385-419`).

## Build

1. **Step 11, T for the four hand-feature stacks** (legacy scored menu; legacy features; honest menu, run07's env;
   discard menu, run10's env with 640 actions).
   - Record fixed action tapes on 42404f6 on 30 seeds (760001-760030).
   - Replay each tape on both engines and compare `hand_summary` and every menu key per step, up to the first
     divergence, the way Stage 1 did.
   - Classify each divergence with the Stage 1 allowlist and the Stage 2 candidate classes. The deck order is checked
     at every step.
   - Report steps compared, events and classes, and unexplained (must be 0).
2. **Step 12, C in play on 300 games per env** (761001-761300), with the score check on.
   - **Envs:** legacy hand features; scored menu; honest menu (run07); discard menu (run10, 640 actions).
   - **Driver (B), for all four:** the `test_score_check` policy, which takes the menu argmax half the time and
     otherwise plays at random.
   - **Driver (D), for honest and discard:** a checkpoint. Use `~/personal_projects/balatro_rl/runs/run07_s1/final.zip`
     for honest and `runs/run10_s1/final.zip` for discard; load them read-only and copy them to /tmp first.
     Prediction only, not training.
   - **Acceptance:**
     - `score/mismatch_unexplained = 0` (the_hook and hidden count as explained, per the existing classes);
     - 0 dead ends, 0 refusals, 0 `not_ported`.
   - **Also report:** the Ante and blind reached, and which candidate rule-fix classes appeared in play (G26, G23,
     G27, G40 skip with Orbital Tag, dna, red seal/Mime, ox_matador, crimson), with counts.
   - Linux reruns 30 games per env and compares them byte for byte with the Mac.
3. **Step 13, the speed table (not a gate).**
   - Use Stage 1's protocol: random play, one process, 20,000 steps, median of 3 interleaved, `machine.py` printed,
     load recorded.
   - Rows, on 42404f6 and on 0.2.3, on both machines: run07 env (honest menu, 500 / 218), run10 env (discard menu,
     640 / 218), legacy scored menu.
   - Add the per-decision cost of `score_bounds` and `compute_discard_menu`.
   - The harness labels the engine from package metadata and keeps resets off the forbidden seeds.
   - Follow the project's `benchmark-checklist` skill (`.claude/skills/benchmark-checklist/`).

Keep 42404f6 behaviour one to one. Report any mismatch you cannot explain; do not patch over it.

## Output

`stage2/build/notes_11_13.md`, with:
- a table per step;
- the commands;
- the checklist answers for the speed table;
- open issues.

Final reply: a 10-line summary.
