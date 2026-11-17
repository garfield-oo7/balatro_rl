# Helper brief: Stage 1 (env layer) facts and build plan draft

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade` (branch `jackdaw-rust-upgrade`). Write ONLY under
`notes/decisions/rust_port/stage1/`. Read-only elsewhere; no commits, pushes, installs; at most 1 core for any small
diagnostic (`taskset -c 5`); never game seeds 100000-100299 or 200000-200029. Do not start sub-agents. If the harness
refuses to write your files, put their full text in your final reply.

## Context

Stage 0 passed (`notes/decisions/rust_port/stage0.md`, header and "Stage 2/3 obligations" list, owner decisions 1-4).
Stage 1 is row 1 of the frozen plan's stage table (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:158`): the env
layer — `balatro_wrappers.py`, `evaluate.py`, `sim_smoke.py`: the adapter, `CompatGymEnv`, per-step state cache,
`_MASK_TABLE`, `game_state().won`, versioned run paths, with the tests that row lists. Owner rules: one-to-one port (only
named rule fixes and Aura's choosable target may differ; compatibility edits (a)-(e) keep 42404f6's tables); council of two
reviewers passes each stage. `.balatro/` stays at 42404f6 until Stage 6; Rust work runs in `~/.cache/jdvenvs/py-rust023`.
The 42404f6 reference is the frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port` with `~/.cache/jdvenvs/py-42404f6`.

## Read

Plan sections 1 (scope, compatibility measures), 2 (stage 1 row and the council process), 4 (env layer and action
table), 5 (parity contract: A, T, C definitions), 8 (install, provenance, versioned artefacts), 9 (Aura), 10 (risks); the
council history only where a section references it. The Stage 0 prototype `notes/decisions/rust_port/stage0/vi/compat_env.py`
and `vi/report.md` (what is already proven and what Stage 1 must add). Current project code in this worktree:
`scripts/balatro_wrappers.py`, `scripts/evaluate.py`, `scripts/sim_smoke.py` and whatever they import, the test suite
under `tests/` that covers them. Upstream 0.2.3 env: `git -C ~/personal_projects/jackdaw-balatro show
v0.2.3:<path>` (gymnasium wrapper, DirectAdapter, env crate).

## Write

1. `stage1/facts.md`: what Stage 1 must deliver, with evidence (file:line): every test the plan row names, mapped to the
   code it touches; where the 42404f6 API is used in those three scripts (every call into jackdaw, with the Rust 0.2.3
   equivalent or "missing"); how the code should select the engine (the plan's rule, e.g. a backend switch or versioned
   module) and where versioned run paths live; the Stage 0 obligations that land in Stage 1 (round-eval edit (e) with
   table-equality test; Sixth Sense debuffed-six lockstep fixture; Aura tests; Stage 1 coverage gaps from (vi): Spectral
   packs, targeted cards in Buffoon/Celestial packs, Ante 8, Negative at full slots, stickers); speed-table requirements.
2. `stage1/plan_draft.md`: an ordered build plan (modules, tests first, test data generation from non-panel walks,
   which batches can run on the MacBook via `ssh mac`), each step with its acceptance check, and open questions you could
   not settle from the documents (mark each: for the council, or for the owner).

Final reply: a 10-line summary.
