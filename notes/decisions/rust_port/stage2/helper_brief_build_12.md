# Helper brief: Stage 2 build, steps 1-2: converter, tape-aware exporter, Stage 2 test data

You are an Opus 5.5 helper building Stage 2 of the jackdaw Rust 0.2.3 port (balatro_rl).
- **Worktree:** `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`.
- **What you may edit or add:**
  - new files under `tests/parity/` (the converter and exporter, per decision 7/Q5: not named `test_*.py`, run with
    `py-42404f6`);
  - new Rust-side tests `tests/test_rs_convert*.py`;
  - generation scripts and notes under `notes/decisions/rust_port/stage2/build/`.
- **What you must not touch:** every existing file. In particular `scripts/rust_score.py`, which another helper is
  building at the same time.
- **Not allowed:** commits (the coordinator commits), pushes, installs, sub-agents.
- **Cores:** Linux, at most 1 core (`taskset -c 6`, `OMP_NUM_THREADS=1`). The MacBook may run up to 8 processes for the
  step 2 exports (`ssh mac`; see `notes/decisions/rust_port/mac_setup.md`; rsync the worktree's `scripts/` and `tests/`
  to `~/jru/port/` and record the commit).
- **Seeds:** never game seeds 100000-100299 or 200000-200029. Stage 2's block is 751001 upward; this brief assigns
  751001-753999. Stage 0/1 tapes may be reused as inputs.
- If the harness refuses a write, put the text in your final reply.

Environments:
- Rust side: `~/.cache/jdvenvs/py-rust023`.
- 42404f6 reference: the frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port` with `~/.cache/jdvenvs/py-42404f6`.
  Never edit it.
- Upstream: read-only, `git -C ~/personal_projects/jackdaw-balatro show v0.2.3:<path>`.

## Read first

- `notes/decisions/rust_port/stage2.md`: decisions 1-7, binding.
- `stage2/plan_draft.md` steps 1 and 2.
- `stage2/facts.md`: sections 4, 5, 7 and 8.
- `notes/decisions/rust_port/stage0/convert.py` (pinned prototype, sha256 9674e4de6e6c36e4…; do not edit it, copy it)
  and `stage0/field_audit.md` ("mappings to add").
- `stage1/classify/report.md`: classes B and C, G42 `shop_free`.
- `tests/test_rs_g12_obs.py`: the test-local B/C normalisation your converter must make unnecessary.
- `tests/test_rs_support.py`: `install_game`, `matched_diff`.
- Plan section 5, A and B (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:385-419`).

## Build (test-first; write each test and see it fail before the code)

1. **Step 1, the converter and the tape-aware exporter.**
   - Promote the converter with every field-audit mapping (B, Z, D, T, A, C, H, L, I, U, R, P, K, M, F, `sort_id` by
     rank, `float(chips)`).
   - Build an exporter that walks a 42404f6 env, keeps the run history (for A, M and F), and writes per-step records.
     Each record holds:
     - the converted snapshot;
     - the action table;
     - the per-episode `discards_left` memo, reproducing 42404f6's top-level value (absent before the first play,
       otherwise as of the last play);
     - `last_score_result.total`.
   - Tests (plan_draft step 1):
     - round-trip `from_dict(convert(gs)).to_dict() == convert(gs)`, and `state_hash` stable across a no-op edit;
     - the field audit as a test: an unlisted key fails;
     - one test per mapping class against Rust's native state where the class showed, each with a control that fails
       without the mapping;
     - `shop_free` from tape memory;
     - the history negative control;
     - Part B: 20 independently built matched boards, field by field.
   - G12-obs must pass with the final converter and no test-local normalisation. Write that as a new test; do not edit
     the old one (the coordinator re-points the Stage 1 tests in step 10).
2. **Step 2, the Stage 2 test data on the 42404f6 side.**
   - 2.1 Golden walks:
     - a copy of the frozen `golden_walk` / `collect_obs` / `collect_honest_obs` loop with the seed offset as a
       parameter: 120 seeds from 751001, prefix `GOLD`, `default_rng(2026)`, 200 steps, the frozen `inject`;
     - run once with the legacy wrapper and once with the honest wrapper, plus the 4 SWAP face-down states on 751201-751204;
     - put the textual diff against the frozen functions in your notes: it must differ only in the seed offset;
     - export every Python answer listed in `facts.md` section 5;
     - check the minimums: at least 800 scored states, at least 50 with differing bounds, at least 4 with `menu_hidden`.
   - 2.2 Discard-menu walks:
     - `make_env(discard_menu=True, actions=640)` and with the 500 table;
     - the fixture's random part from seed 11 upward, plus 751301-751330;
     - per state: keep-sets, discard slots, `_state_seed`, every `rng.choice` draw, `best_low` per drawn hand, every
       combo's low total, and the memo.
   - 2.3 Hand-built fixtures: the `plan_draft.md` 2.3 list. This includes the Crimson Heart state with an
     engine-chosen debuffed joker (Stencil x2 and Swashbuckler), reached by injecting the boss at blind select and
     stepping `SelectBlind`.
   - Acceptance:
     - every record loads on Rust;
     - the seed check passes (the record seed and every snapshot's `rng.seed` and `run.seed`, with a negative control);
     - the converter no-drift check passes;
     - Linux re-exports 5 seeds of 2.1 and compares them byte for byte with the Mac.
   - Large data goes to `/tmp/jru/stage2_testdata/` with a `manifest.tsv` (file, seeds, count, sha256).

Keep 42404f6 behaviour one to one. Report any mismatch you cannot explain; do not patch over it.

## Output

`stage2/build/notes_12.md` covering:
- the files and functions built;
- each test: its name, what it checks, pass or fail;
- the commands;
- the counts;
- open issues.

Final reply: a 10-line summary.
