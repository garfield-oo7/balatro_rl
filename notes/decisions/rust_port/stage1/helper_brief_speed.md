# Helper brief: Stage 1 step 8 — speed table of the plain env (measurement, not a gate)

Opus 5.5 helper, jackdaw Rust 0.2.3 port. Worktree `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`.
Write ONLY under `notes/decisions/rust_port/stage1/speed/` (and `~/jru/` on the Mac). No edits to `scripts/` or `tests/`,
no commits, pushes, installs. Linux: one core at a time (`taskset -c 4`, `OMP_NUM_THREADS=1`), check `uptime` and `ps`
first and record them (shop03 and other helpers share this box; note the load in the table). Never game seeds
100000-100299 or 200000-200029 (use 720001+). No sub-agents. Use the `benchmark-checklist` skill's questions on every number
(read `.claude/skills/benchmark-checklist/` if present in the main checkout `~/personal_projects/balatro_rl/.claude/`).
If the harness refuses your report write, put it in your final reply.

## Read

`stage1/plan_draft.md` step 8; plan section 4 speed requirement (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`
grep "speed table"); the project's entry 37 protocol (lab notebook in the main checkout: grep "entry 37" / "speed" in
`~/personal_projects/balatro_rl/notes/` and README "Throughput"); `notes/decisions/linux_dev_box_audit.md`;
`stage1/build/notes_456.md` (sim_smoke two lines).

## Task

Rows, random play over the legal mask, 20,000 steps each, median of 3 repeats, `scripts/machine.py` printed:
1. 42404f6 plain env: the frozen checkout's `make_base_env` + `RunWrapper` (`~/.t3/worktrees/balatro_rl/pre-rust-port`,
   `py-42404f6`).
2. 0.2.3 compat env: this worktree's `make_base_env` + `RunWrapper` (`py-rust023`), same settings (budget, slots).
3. 0.2.3 fast path (upstream defaults) as the reference.
Also the configs the project trains with if the wrapper exposes them (500 vs 640 slots, budget 218 vs 200). Optional
column: the same rows on the Mac (one process). Report steps/s, steps per episode, per-step cost breakdown if cheap
(table build, mask, observation), and what limits each row.

## Output

`speed/report.md` with the table, commands, load at measurement time, and the checklist answers. Final reply: 10 lines.
