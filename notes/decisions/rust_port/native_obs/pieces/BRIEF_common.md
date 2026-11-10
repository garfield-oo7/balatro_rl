# Common brief for the parallel pieces B, C, D, E, O (binding)

You build one piece of the native observation for a Balatro RL project: our own Rust crate `native/` (crate
`balatro_native`) reproduces, **bit for bit**, what the Python wrappers compute per step for the run07 and run10
training envs. Never approximate and never patch around a difference: if something cannot be reproduced, stop and
report it with evidence (record, field, both values, the Python line that produces it).

## Read first
- `AGENTS.md` (project), `notes/decisions/rust_port/native_obs/plan.md` (section 10 overrides earlier sections),
  `facts.md`, `pieces/A.md` (the frozen interfaces: section 2; build and test recipe: section 4).
- The spec of the Python you port: `notes/decisions/rust_port/native_obs/scratch/wrappers.md` (your sections are named
  in your piece brief) and the Python source itself in `scripts/` (the source is the authority, the note a guide).
- jackdaw's Rust source (read only): `native/third_party/jackdaw` after `native/fetch_jackdaw.sh`, or
  `~/personal_projects/jackdaw-wt/score-api-023` on Linux (never modify, commit to or switch it).

## Your worktree
Your worktree was created from `main`. First run `git reset --hard rust-native-obs` (that branch is at the commit that
contains piece A; check `git log -1` shows "Merge branch 'worktree-agent-a6af3449b55e4fffc'" or later). Edit **only**
the files your piece owns (listed in your piece brief) plus your test files `native/crates/balatro_native/tests/<piece>_*.rs`,
`tests/test_native_<piece>*.py` and your report `notes/decisions/rust_port/native_obs/pieces/<PIECE>.md`. If you need a
change in a shared file (`types.rs`, `state.rs`, `env.rs`, `engine.rs`, `native.rs`, `py.rs`, `lib.rs`, `fixtures.rs`,
`Cargo.toml`), do not make it: describe the exact change in your report; the coordinator (the thread that started you)
integrates. A small additive helper inside your own files is fine. Commit on your worktree branch only; never push;
never touch `main`.

## Fixtures (the per-step reference)
On the Mac: `~/jru/native_obs/data/fx1/{run07_ckpt,run10_ckpt,run07_rand_chain,run10_rand_chain}.jsonl.gz` (3,688
records: checkpoint-driven run07_s1/run10_s1 and random play; recorded with
`notes/decisions/rust_port/native_obs/build/record_steps.py --fixtures`, read it for the format). Each observation
record has `fx.snap` (post-step game snapshot), `fx.table`, `fx.base_mask`, `fx.forced_card`, `fx.bounds`, `fx.dseed`,
`fx.obs_compat`, `fx.memo`, `fx.np_rng`, `fx.counters`, `fx.state`, the raw float32 observation `raw` per key and
`raw_mask`; `flags` mark rare branches (facedown, det, discard_drawn, subsample, blind). Record t's state is what
the step that produced it left; the state *before* step t is record t-1's. Piece A's `fixtures.rs` reads all of this.
More fixtures (rare branches, sequences) will come from the coordinator; if you need a specific case, say which in
your report.

## Mac (all builds and runs; never on Linux)
- `ssh mac`. Your folder: `~/jru/native_obs/agents/<PIECE>/` (sync your worktree to `.../<PIECE>/wt/` as in A.md section
  4; your own `target/`, `venv/`, `dist/`, `uvcache/` there). Write nowhere else on the Mac (reading
  `~/jru/native_obs/{data,jackdaw-src,wheels,venv,req_nojd.txt}` is fine). Never touch `~/jru/wt`, `wt_A`, `wt_B`,
  `wt_sapi` (read only), `~/jru/venvs`.
- **Every** cargo, maturin, pytest or python run goes through the queue: `~/jru/native_obs/q.sh <PIECE> <cmd...>` (4
  global slots shared by all pieces; run one queued command at a time). `CARGO_TARGET_DIR=~/jru/native_obs/agents/<PIECE>/target`.
- Allocator: the system allocator (default features). Do not enable mimalloc (it crashes a process that also loads
  `jackdaw._core`, pieces/A.md section 6).
- New games, if any: seeds 785001-789999 only; never 100000-100299, 200000-200029, 780001-784999, 790001-799999.

## Rules
- No Fable models or sub-agents. No edits to jackdaw. No upstream change.
- Exact arithmetic as Python: float64 then one rounding to float32 unless the Python accumulates in float32; int/int
  division and `int(float)` through `pyint.rs`; Python's first-maximum and stable-sort tie rules.
- Report in `pieces/<PIECE>.md`: what you built, the Python replaced (file:line), the fixture test and its numbers
  (records compared, differences: 0 or each listed), branches your fixtures did not exercise, requested shared-file
  changes, the tested `.so`/test binary provenance. Commit. Final reply: 200-word summary, branch, commit sha, blocking
  issues.
