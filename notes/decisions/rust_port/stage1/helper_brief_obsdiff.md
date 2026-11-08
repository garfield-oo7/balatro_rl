# Helper brief: Stage 1 Q2 — base observation field diff, 42404f6 vs 0.2.3 (measurement)

Opus 5.5 helper, jackdaw Rust 0.2.3 port. Worktree `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Write
ONLY under `notes/decisions/rust_port/stage1/obsdiff/`. Read-only elsewhere; no commits, pushes, installs; one process, 1
core (`taskset -c 5`, `OMP_NUM_THREADS=1`); never game seeds 100000-100299 or 200000-200029. No sub-agents. If the harness
refuses your report write, put it in your final reply.

## Question

Stage 1 decision 2 (`notes/decisions/rust_port/stage1.md`): how many fields of the **base observation** (what the
project's env returns before `hand_features` and the other Stage 2 additions: every key of the observation dict
42404f6's gymnasium wrapper + the frozen checkout's `make_base_env` produce, element by element) differ between 42404f6
and 0.2.3 on the same state? Read plan section 4 (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:338-383`) and
plan:327-336 (compatibility encoder), `stage1/facts.md` (F10: `observation.rs:675` `blind_on_deck` timing), and the
Stage 0 (vi) prototype (`stage0/vi/compat_env.py`, `export_py.py`, `compare_rs.py`) which already builds both envs on
transferred states.

## Task

1. On the (vi) transferred states (regenerate the cases with `stage0/vi/export_py.py` into your folder, or reuse
   `/tmp/jru/` dumps if present; the 43 walk tapes are in `stage0/walks/tapes/`), produce the 42404f6 observation and the
   0.2.3 observation (through the (vi) prototype `CompatGymEnv` on `Game.from_dict(conv(S))`) and diff every key and
   element. Also on 5 short native lockstep runs (same seed, same action indices) for the first 40 steps.
2. Table: key, shape on each engine, states where it differs, example, cause (with Rust `observation.rs` and 42404f6
   lines), class: (a) converter timing class already known (Stage 0 classes D, C, H, L...), (b) encoding difference
   the compatibility encoder must rebuild, (c) rule fix, (d) unknown.
3. Recommendation for decision 2: (A) Stage 1 builds the base-key compatibility encoder and gates it in T, if the
   differing fields are few and local; (B) move it to Stage 2 with `hand_features`, with this measurement in the report.

## Output

`obsdiff/report.md` (commands, the table, counts, recommendation). Prototype label. Final reply: a 10-line summary.
