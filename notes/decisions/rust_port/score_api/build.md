# Score API: build report (in progress, 9 Nov 2026)

Opus 5.5 build thread on `jackdaw-score-api`. This file grows as the gates finish; the final version replaces it.

## Provenance of the control wheel and `py-rust023-local` (owner question, via the coordinator, 13:20 SGT)

`py-rust023-local` is the toolchain control of plan 4.1: an **unpatched** local build of jackdaw v0.2.3, to show that
this box's toolchain builds the same engine as the official (PGO) wheel before the patch is measured.

- Wheel: `~/.cache/jdrust/wheel023_local_control/jackdaw-0.2.3-cp312-abi3-linux_x86_64.whl`,
  sha256 `c883f1ab4aa92c4143aadac3d735cf23d1101c9dcf83a52076cfd118bfc5207b`, written 12:38:19 SGT.
- Built from `~/personal_projects/jackdaw-wt/score-api-023`, `CARGO_BUILD_JOBS=1 taskset -c 7 maturin build --release
  --compatibility linux` (maturin 1.16.0, rustc 1.98.1 from `rust-toolchain.toml`), log `build.log` beside the wheel.
- Venv: `~/.cache/jdvenvs/py-rust023-local`, Python 3.13.16, every package pinned to `py-rust023`'s `uv pip freeze`
  (`diff` empty), jackdaw installed `--no-deps` from that wheel.

Evidence that the tree was clean v0.2.3 when it was built (`git reflog --date=iso`, file times):

| SGT | Event |
|---|---|
| 12:24:53 | worktree `score-api-023` created, branch `score-api/v0.2.3` at `cb8bb1b` (= tag v0.2.3) |
| 12:34 | control build started |
| 12:38:19 | control wheel written |
| 12:44:52 | patch file `scoreapi_draft1.diff` written from the **other** worktree (`score-api-dev`), where all Rust edits were made; applied to `score-api-023` in the same command |
| 12:45:33 | commit `597d581` (the patch) on `score-api/v0.2.3` |
| 12:45:40 | commit `cb107f4` (the version label) |

Until 12:44:52 no file in `score-api-023` was edited: every edit before then was in `score-api-dev`. No `git status`
was saved at build time, so the timeline is the only direct record. **Rebuild check (pending):** a clean rebuild of
detached v0.2.3 in the same worktree path, with the same command, alone on core 5 after the official oracle recording
finishes; its wheel sha256 (or, if the zip's timestamps differ, the sha256 of `jackdaw/_core.abi3.so` inside it) is
compared with the control wheel's.

The first control recording (`runs/oracle_localctl_777bb7a`) is incomplete: the coordinator stopped that chain at
13:20 SGT for CPU load. It is discarded and redone on core 5 after the official recording.

## CPU use (correction)

From 12:58 to 13:20 SGT this thread ran two recordings in parallel on CPUs 10 and 14, plus short jobs on 11 and 15.
I counted that as "two physical cores", but with Balatro.exe on about 4 cores the box went to load 9-10. From 13:20,
per the coordinator: one process at a time, `taskset -c 5`, `OMP_NUM_THREADS=1`, no builds during a recording; parallel
work only on the Mac.

## Later opportunity (not built): Stage 3's lookahead and shop boards

Stage 3 builds on the current `rust_score` route (`stage3.md` decision 2). Its lookahead makes about 3,700 board builds
per decision (`stage3/facts.md` section 8, on `jackdaw-rust-upgrade`), so it is the largest user the API could serve.
Its shop boards go through `Game.from_dict`, outside this API: the scope is Stage 2's menus (owner answer 5), and a
`set_area` or shop-board primitive is a later decision. Nothing here is built for it. When Stage 2b lands it re-gates
Stage 3's recorded A and T outputs on the new route (plan addendum 2).

## Seeds

This thread: game seeds 780001-789999 only. The seed checks (`build/check_seeds_sapi.py` on data files; `check_seed`
in `bench_driver.py`, `bench_speed_sapi.py`, `precheck_layer1.py`) refuse the panel 100000-100299, the pilot
200000-200029 and Stage 3's block 790001-799999. The oracle replays Stage 2's own inputs (C's 761001-761300, the 2.1-2.3
states, the T tapes); those are passed as `--reuse` ranges, never new games.
