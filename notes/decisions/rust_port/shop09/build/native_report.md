# shop09 obs v2 on the native (training) route: build report

Native worker thread, 13 Nov 2026 (about 12:45-13:35 SGT; the Mac clock is SGT). Edits on Linux at HEAD 647f07c (the build thread committed
bf67905..647f07c while this work ran; none of those commits touched the files below or the spec's semantics: the one
spec change, `public_view.py` V2_SOURCES/digest(), is additive). All builds and tests ran on the Mac in
`~/jru/shop09_work/nat/` (a bundle clone of 647f07c at `wt/`, plus rsync of this working tree; sha256 of every changed
file and of the seven spec files is equal on both machines). Nothing is committed.

## Result

- **H4 (v1 flag-off identity): PASS.** `golden_nat.py` gives byte-identical output on the pre-change module (shop08
  acceptance venv, `_native.abi3.so` a29e497e...) and on the new module at v1: 1,580 records each, sha256
  `5fd80068eb6bcb614ac20c2aa2ce3a9f05b76034d245902fb2327ea8de84d73e` both. Records: model-driven 1,243, random 79,
  unseeded resets 21, vector 201 steps with 68 autoresets, 36 fixture members (20 companion syncs).
- **H1 on native v2: PASS**, all 18 fixtures (pairs bit-identical); red evidence at native v1: 18/18 pairs differ on
  the named keys.
- **H2 route parity: PASS.** Python v2 and native v2 identical (every key, table, mask, `_scored`) on all 36 fixture
  members, and on 8 extra members built here (below); the same at v1 (the control). Piece-level vectors equal on every
  v2 member: per-card `repr(public_key)`, the `state_seed_v2` key string and crc32, the public pool order,
  `structural_combos_v2`, `keep_sets_v2`, `keep_priority`, gates. Natural lockstep games 909800-909811 (6 random-legal,
  6 driven by shop04c_s1 greedy), whole games: 676 steps, every observation equal on every key, info (strict, int vs bool
  kept apart), table, mask, reward, terminated, truncated, state hash, table generator state, memo, score check and
  `_scored`. They reached 165 discard draws, 195 shop or pack observations, 11 gated-boss observations, ante 7. The
  fail-closed raise: both routes raise; the native message is `"FaceDownOutsideGate: "` + the Python message, verbatim.
- **H6 on native: PASS.** The generator after every v2 reset is `default_rng(909309)`'s state: seeded (three deals,
  including panel deal 100000), unseeded (three resets; same state hash as the Python route) and vector autoreset;
  equal to the Python route's. The v1 controls still use the deal seed and the running generator.
- **Propagation: PASS.** `obs_version` reaches the native env through `native_env.NativeEnv` and `make_native_env`,
  through `native_vec_env.NativeVecEnv` (the Rust vector, each `NativeEnvSlot`, `get_attr`) and `make_native_vec_env`,
  and through the trainer's `native_vec_env(args)` and `native_provenance(args)`. An unknown version raises ValueError
  on every constructor.
- **v1 pins with data present: PASS** (`NOBS_REQUIRE=1`, the env block of the shop08 `accept.sh`). No fixture test took
  its skip path (no SKIP line in the cargo output), and each printed its record counts:
  - A-fixture and A-replay: 3,688 records, 0 differences outside the excluded columns.
  - G1-B: 3,688 records, 0 with differences.
  - G1-C: 3,688 records, 0 difference lines.
  - c_injected: 3,995 cases, 0 differences.
  - G1-D: 1,816 records, seed equal 1,816/1,816, arrays bit-equal.
  - memo: 3,688 records, 0 differences.
  - G1-E: 3,688 records, 0 differences.
  - G1-O: 0 differences.
  - G1-S: 2,204 records, 0 differing. This test pins `describe`, the one v1 body edited here (it now delegates).
  - `keep_sets`: 2,000 cases, 0 differences.

## What changed (file:line at the working tree)

Rust, `native/crates/balatro_native/`:
- `src/public.rs` (new, 595 lines): the mirror of `public_view.py`. It holds:
  - the constants `GATED_BOSSES`, `STONE`, `STONE_SUPPRESS`, `TALLY_SUPPRESS`, `S9_SEED = 909309`, `FACE_DOWN_GATE`,
    `OBS_V2_VERSION = 1` (:24-39) and `ObsVersion` (:54);
  - `PublicKey` (:98): the key tuple, Python tuple order, `repr`; bonus = `float(bonus) + float(perma_bonus)` as the
    snapshot round-trips them;
  - `py_float_repr` (:187) and `public_pool`, a stable sort (:239);
  - `state_seed_v2_key` and `state_seed_v2` (:248, :268);
  - the gates `gate_f`, `gate_j`, `check_fail_closed`, `owns_stone` (deck, hand, discard, play), `scores_allowed`,
    `gates` (:285-346);
  - `draws_public` (:372) and `scatter_global` (:438);
  - `scrub_card_rows` (:492), `scatter_base` (:518), `scrub_shop_card` (:529) and `deck_tallies` (:540).
- `src/combos.rs:141-257`: new `structural_combos_v2`, `keep_priority` and `keep_sets_v2` (a Stone flag slice next to
  the `CardKey`s; no Stone's key is read). `CardKey`, `structural_combos` and `discard::keep_sets` are untouched.
- `src/bounds.rs:154-158`: a new `Scorer::hand_stones`. `:348-397`: a new `score_bounds_v2` (a copy of
  `score_bounds` with `structural_combos_v2`).
- `src/honest.rs:202-287`: a new `hand_summary_v2`.
- `src/discard.rs:365-476`: a new `best_low_v2` and a new `compute_discard_menu_v2` (v1's gates in v1's order, the
  public pool, the v2 seed, `keep_sets_v2`).
- `src/shop.rs:713-726`: `describe` now delegates to a new `describe_with(.., public)`, which `describe` calls with
  `false`. `:774-780`: the CARD scrub under `public`. `:809-817`: a new `shop_actions_public`.
- `src/native.rs:39-41`: `EnvConfig.obs_version` (`run07` sets V1, `:56`). `:153-157`: S9 between `base.reset` and
  `enumerate` under V2. `:245-247`: `augment` dispatches to the new `augment_v2` (`:285-336`) under V2. `:348-352`:
  `augment_shop` calls `shop_actions_public` under V2.
- `src/py.rs`:
  - a new exception `FaceDownOutsideGate`, a subclass of `UnsupportedError` (:33-39), raised for an
    `ObsError::Unsupported` whose message starts with the prefix (:47);
  - the kwarg `obs_version="v1"`, last in the constructor (:283-312);
  - the getters `obs_version` and `dseed` (:396-407);
  - the probe `_v2_pieces` (:439-479) and the module constants `OBS_V2_VERSION` and `S9_SEED` (:514-521).
- `src/py_vec.rs`: the kwarg `obs_version="v1"`, last (:85-116), and `obs_version(i)` (:291-296).
- `src/lib.rs:39-40`: `pub mod public`.
- `tests/V2_public.rs` (new): S9 at seeded, unseeded and vector-autoreset resets; natural v2 games run.

Python:
- `scripts/native_env.py`: `NativeEnv(..., *, obs_version="v1")` and `make_native_env(..., *, obs_version="v1")`. Under
  v1 the `bn.NativeEnv` call is the old positional call with no new kwarg, so the old module still works with it. The
  golden ran these scripts on the old module.
- `scripts/native_vec_env.py`: `NativeVecEnv(..., *, obs_version="v1")` forwards to the Rust vector and to every
  `NativeEnvSlot`; `make_native_vec_env` forwards it; `_EnvRef.obs_version` reads env i.
- `scripts/train_ppo_baseline.py`:
  - `--obs-version {v1,v2}` uses `default=argparse.SUPPRESS` (:331-334). Without the flag, `vars(args)` has no new key,
    so **the v1 manifest content is unchanged**. Passing `--obs-version v1` explicitly adds `"obs_version": "v1"` to
    `args`; that is the only v1 difference.
  - `check_args` refuses v2 without `--native` (:357-358).
  - New helpers `obs_version(args)` and `native_vec_env(args, prefix)` (:426-441); the second replaces the inline
    construction (:525-527).
  - `native_provenance` adds `obs_version`, `obs_v2_version` and `s9_seed` only under v2 (:452-460), reading the
    constants with `getattr`.
- `tests/shop09_support.py:92-176`: `rng_state_py`, `rng_state_of_seed` and `NatRoute` (described below).
- `tests/test_shop09_native.py` (new, 104 tests).
- `notes/decisions/rust_port/shop09/build/golden_nat.py` (new): the H4 recorder.

`WrapperState`, `CardKey`, the `ObsError` variants and every v1 function body are unchanged. `describe` keeps its
signature and gains one delegation.

## How the tests bridge the routes

- **NatRoute** has PyRoute's interface. A companion PyRoute of the same version runs the setup ops (`force_boss`,
  `debug_add`, `debug_set`).
- Before each native step, if the state hashes differ, NatRoute injects the companion's snapshot into the native env
  and sets the native table generator to the companion's state. Each step then runs on both routes, each choosing from
  its own table by type, predicate and pick. NatRoute asserts that the state hash and the generator state are equal
  after every reset and step.
- The injection runs one `obs_compat.apply(None, None)` and one enumeration that Python never runs. No member differs,
  so this extra refresh leaves no trace in what is compared.
- **Extra members.** No H1 fixture runs the v2 discard draws with Stones on the trial boards: Vampire and Midas
  suppress them, and after SELECT alone the memo is unset. No H1 fixture opens a Standard pack either. So
  `test_shop09_native.py` adds four parity fixtures, each with members A and B:
  - Stones in the hand and in every third pile card, plus a perma_bonus and a seal in the pile. The menu draws: the test
    asserts `menu_discard` is nonzero.
  - An all-Stone hand with the menu drawing.
  - A Standard pack of Stones, which exercises pack_card column 13 and the CARD scrub on PICK rows.
  - A pack with one Stone.

  Their v2 pairs are identical on both routes, and their v1 pairs differ. On the v2 pack members the test also
  asserts that a Stone CARD row exists in `shop_actions` (enhancement column 0.75) with its rank, suit, chips and face
  flag zero, and that the all-Stone pack has exactly one column-13 marker, on row 0.

## Commands run on the Mac (`~/jru/shop09_work/nat/`)

All times SGT (UTC+8).

| When | Command | Result |
|---|---|---|
| 13:15 | `golden_base.sh`: `~/jru/shop08_work/module/venv/bin/python -I -B golden_nat.py wt <shop04c_s1 final.zip> golden_base.jsonl` | rc 0, 1,580 records |
| 13:15-13:16 | `build.sh`: fetch_jackdaw, `uv venv` (req_nojd + maturin 1.16.0 + pytest + the scoreapi jackdaw wheel), `maturin build --release`, install | rc 0, 0 warnings; module sha256 `5f685d8c7a0372b3896349cf1842a145811015b0f716e1a0a0870ed26c0179ed`; `OBS_V2_VERSION 1`, `S9_SEED 909309`, `JACKDAW_SHA cb107f4d...` |
| 13:17 | `venv/bin/python -I -B golden_nat.py ... golden_new.jsonl`; `cmp` | IDENTICAL (sha256 above) |
| 13:20-13:25 | `accept.sh`: E_fixtures | rc 0 (2 passed) |
| | `cargo test --release -p balatro_native -- --nocapture` | rc 101: one failure in my new `V2_public` (a step threshold of mine, 34 steps vs 100; random play loses early); fixed and rerun below |
| | `pytest tests/test_native_*.py tests/test_shop05_{bell_guard,search_layer,search_rule}.py` | 151 passed |
| | mask tests (`test_rs_run_wrapper`, `test_wrapper_terminals`, `test_rs_p1_replay`, `test_rs_cap_refusal`) | 32 passed, 1 skipped (shop08 `accept.out` has the same 32 passed, 1 skipped) |
| | `pytest tests/test_shop08_*.py test_shop01c_primary_suffix.py test_shop03_checks.py` (incl. `test_shop08_parity.py`) | 219 passed (shop08 recorded 219) |
| | `pytest tests/test_shop09_*.py` | 262 passed, 7 skipped (versioning: shop04c finals absent in the clone) |
| 13:27 | `cargo test --release -p balatro_native -- --nocapture` (NOBS env, `NOBS_REQUIRE=1`; output `cargo_final.out`) | rc 0: 18 binaries, 61 passed, 0 failed; data-backed counts above |
| 13:31 | `pytest tests/test_shop09_native.py` (final, with the pack assertions) | 104 passed |
| 13:29 | `tests/test_shop09_versioning.py` with the finals linked into `wt/runs/` (symlinks to `~/jru/wt_launch/runs`, read-only), on `~/jru/venvs/py-rust023` (the official wheel; read-only use) | 19 passed. The same file on my scoreapi venv fails 6 identity tests only because the recorded identities name the official wheel: an environment fact, not a code difference |

The F_vector tests are in the cargo run. The shop08 `test_shop08_parity.py` lockstep ran on my module and passed.

## Spec sha256 at the final run (identical on Linux and the Mac, unchanged since 647f07c)

| File | sha256 (first 16 hex) |
|---|---|
| public_view.py | adfa261b967b6138 |
| hand_features.py | b4ac3b7d374725c8 |
| honest_view.py | c901e96808041e4c |
| discard_menu.py | 0ac034ca8f741b65 |
| hand_combos.py | 636ddb0e01f227ba |
| compat_env.py | 1c67ff228756aeea |
| rust_shop_view.py | 6d5e00a3589c7d18 |

If any of these changes, rerun `tests/test_shop09_native.py` on the module.

## Spec reading: places that needed a decision (no Python behaviour changed)

1. **The fail-closed error** is carried as `ObsError::Unsupported("FaceDownOutsideGate: <Python's message>")` and raised
   as `_native.FaceDownOutsideGate`, a subclass of `UnsupportedError`, which is a `RuntimeError`, like Python's class.
   Through the vector it surfaces as the lowest index's error, as every native error does.
2. **`owns_stone` reads the play area.** Python reads `game._view("play")` inside a `try` that returns `[]` on any
   error, and native reads `areas.play()`. They agree because the installed engine has the `play` view.
3. **`public_key` bonus.** Python's `float(bonus) + float(perma_bonus)` reads snapshot numbers, which are integers
   when whole. Native normalises each term the same way, so `-0.0` reads as `0.0`, as Python sees it.
4. **The pieces Python computes even when they are off.** `score_bounds_v2` runs under gate J and under suppression,
   because Python runs it there and its errors would surface there. `_scored` is cleared unless scores are allowed. The
   discard menu is not computed at all under F or suppression.
5. **No Python discrepancy found.** Every comparison above passed on the first build of `public.rs`. The only failures
   were my own test thresholds and the wheel-name identity tests run on the wrong venv.

## Not done or not covered, and disclosures

- **Disclosure: one Python process on Linux.** I ran `python3 -` with an empty heredoc once on the Linux box, against
  the rule. It read no file and printed nothing.
- **Unexercised edges.** A Stone dealt face down outside F fails closed before any scatter. No natural game here held a
  Stone, so Stone coverage comes from the fixture members.
- **`--resume` on the trainer.** It takes `--obs-version` from the command line like any flag. A v2 run resumed without
  the flag would continue at v1, and no check refuses that mismatch.
- **Scratch-dir leftovers on the Mac:** `wt/runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s{1,2,3}` (symlinks),
  `target/`, `venv/`, `uvcache/`, the golden files.

## Read-only check and remaining gaps

- **Read-only paths.** After the runs, `find -L -newer golden_base.sh` found no file under:
  - `~/jru/wt_launch/runs/.../shop04c_s{1,2,3}` and `~/jru/wt_launch/runs/shop02_s1`;
  - `~/jru/shop08_work/module/venv`;
  - `~/jru/venvs/py-rust023`.

  The three `shop04c_s*` symlinks in `wt/runs/` were removed afterwards. The `shop02_s1` link that `accept.sh` makes
  (as in shop08) stays.
- **Not compared across routes: `info["score/*"]` after a suppressed observation.** No test steps a play after an
  observation where gate J or a Stone suppression emptied `_scored`. The emptied `_scored` itself is compared after
  every member and every lockstep step, but the score-check info of the following play is not. Cover it with one PLAY
  step on both routes after the `L2_acorn_order` or `L5_stone_vampire` member.
- **The golden covers only the shop03 flags.** It does not cover run07 (500 actions) or `shop_swaps` at v1. Those rest
  on the existing suites, which passed on this module (`test_native_*`, `test_shop08_*`, cargo `F_vector`).
