# Score API: build report (final, 10 Nov 2026)

Opus 5.5 build thread on `jackdaw-score-api`. Gates 4.1-4.5 pass; the upstream PR is filed (#46); the speed gate
is measured and, under A9, no longer gates training. Open items are at the end.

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
was saved at build time, so the timeline is the only direct record. **Rebuild check (done):** a clean rebuild of
detached v0.2.3 in the same worktree path with the same command (`~/.cache/jdrust/wheel023_local_rebuild/`, wheel
sha256 `e9db710972df0f68df315c22dfa7f3276e4d5267cf06755d3029c0da5e935c33`) has a different wheel hash only because RECORD and the SBOM differ; its engine binary
`jackdaw/_core.abi3.so` is byte-identical to the control's (sha256 `f9e92dbd630560bae9a1e8c0e8c17b22eb375dc4e1f7c26cb88db581b5907c50` in both).

The Linux recordings were stopped and the gates moved to the Mac (owner, evening of 9 Nov: the Linux box was
overloaded). The Linux recordings are not used as evidence; the gate results are in "Gates 4.1 and 4.2 on the Mac".

## CPU use (correction)

From 12:58 to 13:20 SGT this thread ran two recordings in parallel on CPUs 10 and 14, plus short jobs on 11 and 15.
I counted that as "two physical cores", but with Balatro.exe on about 4 cores the box went to load 9-10. From 13:20,
per the coordinator: one process at a time, `taskset -c 5`, `OMP_NUM_THREADS=1`, no builds during a recording; parallel
work only on the Mac.

## Gates 4.1 and 4.2 on the Mac (612cb85, 9 Nov, 18:03-18:26 SGT)

Four oracle recordings (`build/oracle_record.sh`, parts suite, t and c), all four at once on the Mac, one process each,
data from the checksum-verified oracle copy `~/jru/wt_sapi/data/jru`. Folders under `~/jru/wt_sapi/runs/`.

| Recording | Wheel (sha256) | Engine `_core.abi3.so` | Port checkout |
|---|---|---|---|
| reference: `mac_official_612cb85` | official v0.2.3 macOS release wheel `cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1` (venv `py-rust023`; same file as `~/.cache/jdrust/wheel023_mac/`, beside the official manylinux wheel `07d093d1…`) | `a952ccf3ee14f648a7a771e3dba579518224e501ef59b0d91d8b6b00fd35fc56` | 612cb85 |
| control: `mac_ctl_612cb85` | local unpatched v0.2.3 `bb0be6138ffaefaeb7db78bc29a39c2cfe547119392331f63dd07e8a4d1c5471` | `d6d52e250dabe960ce0d58069617eb6ad892eae774b1591bd43d87da6e3c1de2` | 612cb85 |
| 4.1: `mac_patched_head_612cb85` | local patched `3d259c23e2b47e9dd0010699b4dc83e3ea296696d75cbddb90639035f15d4fb0` (`0.2.3+scoreapi.597d581`) | `1daf75106262c651e88d4eacf842d02f86b79778b11e8a4071c24a61e16915c3` | 612cb85 (dict route only) |
| 4.2: `mac_patched_api_90b9564` | same patched wheel | same | 90b9564, `BALATRO_SCORE_ROUTE=auto` |

Linux wheels for the record: control `c883f1ab4aa92c4143aadac3d735cf23d1101c9dcf83a52076cfd118bfc5207b`, patched `134947b8e6d137544bed9765cfd5af3badd652cddce5c70d85e7d14260c34e83` (MANIFEST in
`~/.cache/jdrust/wheel023_scoreapi/`), official manylinux `07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8`.

Comparison with the reference (`build/oracle_compare.py`):

| Part | Control | 4.1 | 4.2 |
|---|---|---|---|
| suite: test results | 439 passed | 437 passed, 2 failed | 449 passed, 2 failed |
| suite: recorded calls (252,799 records) | byte-identical | byte-identical | same content: 219,492 keys, 0 only-in-one, 0 differing (records of the new `tests/test_rs_score_api.py` left out) |
| T: replay of the T tapes (36,252 records) | byte-identical | byte-identical | byte-identical |
| C: 6 configs x 300 games, seeds 761001-761300 (1,131,155 records) | byte-identical | byte-identical | byte-identical |
| T and C outputs (`t11_replay.json`, six `c_*.jsonl.gz`) | identical | identical | identical |

Gates 4.3 and 4.4 run inside the 4.2 suite (`tests/test_rs_score_api.py`, 12 tests, all passed on the Mac at 90b9564):
4.3's negative controls are `test_control_low_board_without_the_bound_differs`, `test_control_hook_left_enabled_drops_totals`,
`test_control_bell_flag_kept_refuses` and `test_control_swap_deck_order_is_the_written_one`; 4.4's equivalence is
`test_setters_equal_replace_state_of_the_edited_snapshot` (each setter against `replace_state` of the edited snapshot on
the 2.1/2.3 states: state hash, highlights, every combo's preview), with `test_api_route_equals_dict_route_on_every_23_fixture`
and `test_api_route_swap_boards_equal_the_dict_route`. Upstream's side of 4.4 is the Rust tests in `debug.rs` and
`tests/test_core_analysis.py`. Gate 4.5 (upstream's own checks) is in "Upstream PR" below.

The 2 failures in 4.1 and 4.2 are the label tests classified before the run (`test_rs_scripts.py`: they expect the
version string `0.2.3` and read `0.2.3+scoreapi.597d581`). The 4.2 suite has 12 more tests, the new API tests, all
passed. Gates 4.1 (the patch changes nothing on the old route) and 4.2 (the API route gives the same answers) pass.

Wall times of the recordings (with the tap writing every call, so not a speed measurement): C's checkpoint-driven
`dm D` took 9:38 on the reference and 2:50 on 4.2, and the whole of T and C 13:55 against 5:02. The speed gate (A5)
is measured separately, without the tap.

## Speed gate A5, main row, Mac (9-10 Nov, 23:40-00:24 SGT)

Checkpoint-driven play (`build/bench_driver.py` via `build/speed_mac.sh`): run07_s1 drives the run07 env, run10_s1 the
run10 env; `MaskablePPO.load(..., device="cpu")`, `predict(deterministic=True)`, torch 1 thread, inference only. Reset
seeds 780001 onwards, 10,000 env steps per row (the last game finished), 3 repeats, the five arms interleaved inside each
repeat, one process at a time. Apple M5 Pro (5 + 10 cores); load average 2.3-3.2 throughout, from the coordinator's two
processes (`build/speed_a5_mac/load.txt`). Rows: `build/speed_a5_mac/speed.jsonl`; seed check clean (80 seeds, control
refused). "With policy" counts env step time plus `predict` time; "env only" counts `env.step` alone.

| Driver | Arm | Steps/s with policy, median (min-max) | Env only | vs 42404f6 | vs arm 1 |
|---|---|---|---|---|---|
| run07_s1 | 42404f6 (Python engine) | 1,272 (1,247-1,280) | 1,660 | 1 | |
| run07_s1 | 1 official 0.2.3 | 351 (349-354) | 376 | 0.28 | 1 |
| run07_s1 | 2 local unpatched | 352 (350-354) | 379 | 0.28 | 1.01 |
| run07_s1 | 3 local patched, old route | 354 (351-354) | 381 | 0.28 | 1.01 |
| run07_s1 | 4 patched, API route | **747** (740-764) | 866 | **0.59** | 2.13 |
| run10_s1 | 42404f6 (Python engine) | 219 (219-220) | 230 | 1 | |
| run10_s1 | 1 official 0.2.3 | 46.9 (46.4-47.0) | 47.4 | 0.21 | 1 |
| run10_s1 | 2 local unpatched | 47.6 (47.1-47.7) | 48.1 | 0.22 | 1.01 |
| run10_s1 | 3 local patched, old route | 47.5 (47.2-47.6) | 48.0 | 0.22 | 1.01 |
| run10_s1 | 4 patched, API route | **297** (293-297) | 317 | **1.35** | 6.33 |

Env step cost per hand-play decision, by board class (first repeat; classes from `Scorer(...).deterministic`):

| Driver | Arm | Deterministic boards: n, mean ms | Random boards: n, mean ms | Other steps, mean ms |
|---|---|---|---|---|
| run07_s1 | 1 | 3,502, 2.42 | 1,017, 7.85 | 1.86 |
| run07_s1 | 4 | 3,502, 1.11 | 1,017, 1.21 | 1.19 |
| run10_s1 | 1 | 3,634, 18.5 | 976, 80.9 | 12.0 |
| run10_s1 | 4 | 3,634, 3.97 | 976, 5.19 | 2.33 |

What it shows:
- **The gate is met on run10 and not on run07.** The API route is 1.35 times 42404f6 on run10 and 0.59 times on run07.
  Decision 14: the gate is a precondition of Stage 7, so retraining does not start on this alone. The plan's estimate
  for run07 was 550-650 steps/s; the measurement is 747.
- Arms 2 and 3 are within 1% of arm 1: neither the local build nor the unused patch changes speed. The PGO of the
  official wheel makes no measurable difference here.
- The API route removes most of the random boards' cost (run07 7.85 to 1.21 ms; run10 80.9 to 5.19 ms).
- Arm 4 still builds 174 (run07) and 210 (run10) scorers on the dict route, the fallbacks of `_init_api`.
- **Trajectories.** All four Rust arms give the same trajectory hash and game count per driver (run07 `38fdb9c0…`, 128
  games; run10 `7f18ffd5…`, 141 games), as plan addendum 1 requires. 42404f6 plays different games (run07 129 games,
  run10 140). `build/traj_split.py` on the first 130 run07 games: 20 split, at a step where an observation key, the
  mask or the score of the same play differs (for example seed 780072 step 57: 2,580 on 42404f6, 3,870 on Rust);
  `build/speed_a5_mac/traj_split_run07.jsonl`. These are engine differences between 42404f6 and Rust 0.2.3 (Stage 1
  classified such splits as named rule fixes, `stage1.md:70-84`); each split here is not yet classified. So the
  42404f6 column times near-identical games, not identical ones.

## Where a step's time goes (A5 step 3, Mac, 10 Nov)

Two measurements of the same checkpoint-driven loop, 5,000 steps per row, reset seeds 780001 onwards:
- **cProfile** (`build/profile_step.py`, `build/profile_a5_mac/*.txt`): every function, but its per-call overhead
  falls on the many small Python calls, so arm 4 on run07 ran at 303 steps/s profiled against 747 measured. Its
  shares are upper bounds.
- **Plain timers** (`build/timer_step.py`, `build/profile_a5_mac/arm*_run*.json`): `perf_counter` around eight
  functions, no profiler. Speed with the timers: 735 and 293 steps/s on arm 4 (747 and 297 in the speed table), so the
  shares below are close to the real ones. Arms 1 and 4 give the same trajectory hash per driver.

Unprofiled share of `env.step` time (rows overlap: a row includes the rows it calls), with calls per step:

| Function | run07 arm 1 | run07 arm 4 | run10 arm 1 | run10 arm 4 |
|---|---|---|---|---|
| env.step + predict, s for 5,000 steps | 13.06 + 0.99 | 5.93 + 0.96 | 102.6 + 1.2 | 16.2 + 1.1 |
| `Game._view` (Rust view to JSON text, `json.loads`, the recursive `_from_json`) | 25% (6.6) | **61%** (8.3) | 4% (33.6) | **64%** (55.4) |
| `Game.deck` (44-odd `CardView`s through `_view`) | 25% (1.0) | **52%** (1.0) | 4% (1.3) | 23% (1.3) |
| `compute_honest_features` (contains the deck read) | 26% | 56% | 3% | 21% |
| `score_bounds` (the run07 what-if boards) | 62% | 19% | 8% | 9% |
| `compute_discard_menu` (run10's draws) | | | 87% | 61% |
| `Scorer.__init__` | 16% (0.45) | 11% (0.45) | 25% (5.55) | 45% (5.55) |
| `Game.to_dict` | 34% (0.98) | 11% (0.15) | 53% (12.0) | 5% (0.18) |
| `Game.replace_state` | 23% (0.54) | 2% (0.02) | 31% (5.6) | 1% (0.03) |

From cProfile: the Rust engine's own `step` is 1% of the time on run07 (0.22 s of 16.7 s) and 4% on run10; policy
`predict` is 0.96-1.2 s per 5,000 steps unprofiled, the same on 42404f6. On 42404f6 the cost is the Python engine's
scoring (`score_hand`, 29 s of 47 s profiled on run10, almost all in the discard menu's draws).

Python to Rust crossings per env step (cProfile call counts of `jackdaw._core.Game` methods; decision 10):

| | Total | Largest |
|---|---|---|
| run07 arm 1 | 19.9 | view 6.6, step 3.5, clone 3.1, env_state 3.0, snapshot 1.0 |
| run07 arm 4 | 20.7 | view 8.3, step 3.5, clone 3.5, env_state 3.0 |
| run10 arm 1 | 122.1 | clone 34.9, view 33.6, step 30.3, snapshot 12.0, replace_state 5.6 |
| run10 arm 4 | 137.4 | view 55.4, clone 41.3, step 29.9, debug_set_hand 5.1 |

The API route has slightly more crossings than the dict route, but each is cheap: the cost is not the number of
crossings but what crosses (a JSON document per view, decoded in Python).

**Reading.** After the API, the time is no longer in scoring or in the engine. It is in reading game state into
Python: `Game._view` serializes an area to JSON in Rust, and the jackdaw wrapper decodes it with `json.loads` and walks
every nested value in Python (`_from_json`, 16.6 million calls in 5,066 run07 steps) before building `CardView`s.
- run07: one read of the draw pile per step, for 19 numbers of the honest summary (`hand_features.deck_features`:
  rank counts, suit counts, pile size; `_rank_suit` reads only each card's rank id and suit), is 52% of the step.
- run10: the discard menu builds 5.55 Scorers per step, each reading the hand, jokers and blind views of a board whose
  jokers and blind equal the live game's (55 views per step).

These map onto the patterns Stage 3 kept (`stage3/build/notes_89.md` section 7, on `jackdaw-rust-upgrade`): the deck
read is the **per-board decode** pattern (whole cards decoded to read two fields; Stage 3's row for `HandState` asks
for `CardView` fields instead of the dict), and the per-draw Scorer is the **one board per what-if, decoded in
Python** pattern that decision 10's batch call replaces.

**Estimate (not a measurement).** Removing the deck read's cost on run07 arm 4 (3.11 of 6.89 s per 5,000 steps,
unprofiled) would leave about 3.8 s, about 1,300 steps/s with the policy, against 42404f6's 1,272. So the run07 gate
probably needs only that one change. Run10 already passes; its batch call would add speed, not meet the gate.

## Upstream PR (10 Nov)

Filed as https://github.com/TylerFlar/jackdaw-balatro/pull/46 (base `dev` at 06b1ada, one squashed commit 7293700
on `garfield-oo7:score-api/dev`). Upstream CI's steps all passed on the Mac before filing: ruff check and format,
`scripts/check_version.py`, cargo fmt, clippy `-D warnings` (with `PYO3_PYTHON` set to the project's 3.13 venv; the first
attempt picked the system Python 3.9 and failed in the PyO3 build script), `cargo xtask codegen --check`, `cargo test
--workspace --exclude jackdaw-py --locked`, `uv run pytest` (2,323 passed, 15 deselected). One GPT-6.1-Sol round (fast
mode): AGREE with three nits, handled as recorded in `review_pr_sol_r1.md`.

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

## Open items (10 Nov)

- **PR #46** is open upstream. Its `debug_set_hand` docstring in `jackdaw/core/game.py` still says the deck length is
  unchanged (Sol nit 1); the owner decides whether this PR may fix that one sentence (decision 16 bars new edits to
  jackdaw's Python package).
- **Label tests.** `tests/test_rs_scripts.py`'s two version-label tests fail under any local wheel labelled
  `0.2.3+scoreapi.*` and pass on the official wheel; at fold-in they pass again once an upstream release ships the API,
  or the coordinator makes the assertion label-tolerant.
- **Fold-in re-gate (A1).** Stage 2b re-gates Stage 2's and Stage 3's recorded A and T outputs on the API route when it
  lands.
- **Speed rows not run** (A9 made speed optional): random play (`bench_speed_sapi.py`), the cost-per-call row
  (`cost_installed.py`), and the Linux column (decision 17: at fold-in).
- **Trajectory splits** between 42404f6 and Rust under a checkpoint driver: not diagnosed here (decision 19); the
  coordinator routes 780004 step 44 into Stage 3 step 10.
- **The native observation** (decision 21) is built in its own thread on `rust-native-obs`; it supersedes the deck
  call (parked on jackdaw branch `score-api/deck-call`, b09b3c9) and the layer 1 Python-only suggestion.
