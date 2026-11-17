# Helper brief: Stage 1 build, step 7 finish: harness fixes, obs [21] rule, third tape set, T run

Opus 5.5 helper building Stage 1 of the jackdaw Rust 0.2.3 port. Worktree
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. You may edit `scripts/obs_compat.py`,
`scripts/compat_env.py`, `scripts/balatro_wrappers.py`, `tests/test_rs_*.py`, and write under
`notes/decisions/rust_port/stage1/build/` and `stage1/tapes3/`. Do not change other tests or scripts. No commits, pushes,
installs. Linux at most 1 core (`taskset -c 5`, `OMP_NUM_THREADS=1`); Mac up to 8 processes (`ssh mac`, see
`notes/decisions/rust_port/mac_setup.md`; rsync `scripts tests notes/decisions/rust_port` to `~/jru/port/` first). Never game
seeds 100000-100299 or 200000-200029. No sub-agents. If the harness refuses a write, put the text in your final reply.

## Read

`stage1/classify/report.md` (binding: classes, the [21] rule, proposed changes 1-7), `stage1.md` decisions, the coordinator
decisions in `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (last rows: G12-obs admitted as the G12 rule part,
observation only, passed through; run the deeper policy variant), `stage1/build/notes_23.md`, `notes_456.md`.

## Task

1. Apply the classify report's proposed changes 1-7 (KNOWN_TIMING extensions and narrowing; `(tape, t) -> class` allowlist
   with `JRU_P1_STRICT=1`; sort_id matching with `pending_deck_bottom`; restart the obs gate at every state that differs
   only in conventions/unread fields; state compared before tables in `replay()`; `obs_compat.py` rebuilds [21] by the
   stated rule and passes [34], [39], [44], [15], [123] through). Test-first where a test is new; keep all 79 tests green.
2. Third tape set: 30 seeds 710061-710090 x 4 configs on 42404f6 (Mac) with the variant policy (never sell jokers;
   discard only when no play scores; never skip blinds; buy the cheapest shop joker with a free slot; else the native_py
   policy). Copy `stage1/classify/tapes_deep_py.py` as the base. Store tapes in `/tmp/jru/stage1_testdata/tapes3/` (both
   machines) with a manifest in `stage1/tapes3/`; 3 seeds regenerated on Linux byte-identical.
3. Run T on all three tape sets (P1, deep, tapes3) through the strict test: every first divergence classified (extend the
   allowlist only with classes from the classify report, or with a new class you document the same way: Rust, 42404f6, Lua
   lines and a transferred-state reproducer); obs gate 0 unexplained differing columns; 0 `not_ported`. Report the depth
   distribution (ante reached, blinds beaten, first divergence step/ante) for tapes3.
4. Any divergence you cannot classify: stop and report it (it would be an owner question).

## Output

`stage1/build/notes_7.md`: changes, tests and results, T tables for the three sets, open issues. Final reply: 10 lines.
